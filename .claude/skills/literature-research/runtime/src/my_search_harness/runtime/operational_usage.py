"""Concurrency-safe operational resource accounting outside Research State."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile

from filelock import FileLock

from my_search_harness.domain.validation import validate_ref


class OperationalUsageError(RuntimeError):
    """An operational usage record is invalid or cannot be persisted."""


class OperationalUsageLimitError(OperationalUsageError):
    """A resource attempt cannot be reserved because its limit is exhausted."""


@dataclass(slots=True, frozen=True, kw_only=True)
class UsageSnapshot:
    """Live operational counters for one run."""

    usage: tuple[tuple[str, int], ...]

    def get(self, resource_key: str, default: int = 0) -> int:
        return dict(self.usage).get(resource_key, default)


class OperationalUsageStore:
    """Store attempt counters in ``usage.json`` under an independent lock.

    ``ResearchRun.resources.usage`` remains readable only as a migration seed.
    New attempts are owned by this store and never mutate semantic State.
    """

    _SCHEMA_VERSION = 1

    def __init__(self, runs_root: str | Path) -> None:
        self._root = Path(runs_root)
        self._root.mkdir(parents=True, exist_ok=True)

    def reserve(
        self,
        run_id: str,
        resource_key: str,
        limit: int | None,
        *,
        legacy_usage: Mapping[str, int] | None = None,
    ) -> int:
        """Atomically reserve one attempt and return its new counter value."""

        self._validate_identity(run_id, resource_key)
        self._validate_limit(limit)
        path = self._usage_path(run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(self._lock_path(run_id)):
            usage = self._load_or_seed(path, legacy_usage)
            current = usage.get(resource_key, 0)
            if limit is not None and current >= limit:
                raise OperationalUsageLimitError(
                    f"{resource_key.replace('_', ' ')} limit is exhausted"
                )
            usage[resource_key] = current + 1
            self._write(path, usage)
            return usage[resource_key]

    def view(
        self,
        run_id: str,
        *,
        legacy_usage: Mapping[str, int] | None = None,
    ) -> UsageSnapshot:
        """Return live counters, seeding once from legacy State when needed."""

        validate_ref(run_id, "run", "run_id")
        path = self._usage_path(run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(self._lock_path(run_id)):
            usage = self._load_or_seed(path, legacy_usage)
            if not path.exists():
                self._write(path, usage)
            return UsageSnapshot(usage=tuple(sorted(usage.items())))

    def _load_or_seed(
        self,
        path: Path,
        legacy_usage: Mapping[str, int] | None,
    ) -> dict[str, int]:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            usage = dict(legacy_usage or {})
            self._validate_usage(usage)
            return usage
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise OperationalUsageError("usage.json cannot be read") from exc
        if not isinstance(value, dict) or set(value) != {"schema_version", "usage"}:
            raise OperationalUsageError("usage.json has unexpected fields")
        if value["schema_version"] != self._SCHEMA_VERSION:
            raise OperationalUsageError("usage.json has an unsupported schema version")
        usage = value["usage"]
        self._validate_usage(usage)
        return dict(usage)

    @staticmethod
    def _validate_identity(run_id: str, resource_key: str) -> None:
        validate_ref(run_id, "run", "run_id")
        if not isinstance(resource_key, str) or not resource_key:
            raise OperationalUsageError("resource_key must be a non-empty string")

    @staticmethod
    def _validate_limit(limit: int | None) -> None:
        if limit is not None and (
            not isinstance(limit, int) or isinstance(limit, bool) or limit < 0
        ):
            raise OperationalUsageError("resource limit must be non-negative or None")

    @staticmethod
    def _validate_usage(value: object) -> None:
        if not isinstance(value, dict) or not all(
            isinstance(key, str)
            and bool(key)
            and isinstance(count, int)
            and not isinstance(count, bool)
            and count >= 0
            for key, count in value.items()
        ):
            raise OperationalUsageError(
                "usage.json usage must map resource names to non-negative integers"
            )

    def _usage_path(self, run_id: str) -> Path:
        return self._root / run_id / "usage.json"

    def _lock_path(self, run_id: str) -> Path:
        return self._root / run_id / ".usage.lock"

    def _write(self, path: Path, usage: Mapping[str, int]) -> None:
        payload = json.dumps(
            {
                "schema_version": self._SCHEMA_VERSION,
                "usage": dict(sorted(usage.items())),
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ) + "\n"
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                prefix=".usage.json.",
                suffix=".tmp",
                dir=path.parent,
                delete=False,
            ) as stream:
                temporary_path = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary_path, path)
        except BaseException:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
            raise
