"""Atomic file repository for ResearchRun state."""

from __future__ import annotations

import os
from pathlib import Path
import tempfile

from filelock import FileLock

from my_search_harness.domain.model import ResearchRun
from my_search_harness.domain.validation import (
    DomainValidationError,
    validate_ref,
    validate_run,
    validate_transition,
)

from .codec import run_from_json, run_to_json


class RevisionConflictError(RuntimeError):
    """The caller attempted to save against a stale state revision."""


class RunAlreadyExistsError(RuntimeError):
    """A run with the requested ID already exists."""


class RunNotFoundError(RuntimeError):
    """No persisted run exists for the requested ID."""


class JsonResearchRunRepository:
    """One-file-per-run repository with optimistic revision checks."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    @property
    def root(self) -> Path:
        """Filesystem root for colocated non-authoritative runtime records."""

        return self._root

    def _run_directory(self, run_id: str) -> Path:
        validate_ref(run_id, "run", "run_id")
        return self._root / run_id

    def _state_path(self, run_id: str) -> Path:
        return self._run_directory(run_id) / "state.json"

    def _state_lock(self, run_id: str) -> FileLock:
        return FileLock(self._run_directory(run_id) / ".state.lock")

    def load(self, run_id: str) -> ResearchRun:
        path = self._state_path(run_id)
        try:
            payload = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise RunNotFoundError(f"research run {run_id!r} was not found") from exc
        return run_from_json(payload)

    def list_run_ids(self) -> tuple[str, ...]:
        """List authoritative Run snapshots without consulting audit/artifacts."""

        run_ids: list[str] = []
        for path in self._root.iterdir():
            if not path.is_dir() or not (path / "state.json").is_file():
                continue
            validate_ref(path.name, "run", "run directory name")
            run_ids.append(path.name)
        return tuple(sorted(run_ids))

    def create(self, run: ResearchRun) -> None:
        validate_run(run)
        if run.state_revision != 1:
            raise DomainValidationError("a newly created run must start at revision 1")
        run_directory = self._run_directory(run.id)
        state_path = run_directory / "state.json"
        # The directory must exist before the per-run lock can be opened. mkdir is
        # itself safe when concurrent creators request the same run identifier;
        # the state existence check is deliberately repeated inside the lock.
        run_directory.mkdir(exist_ok=True)
        with self._state_lock(run.id):
            if state_path.exists():
                raise RunAlreadyExistsError(
                    f"research run {run.id!r} already exists"
                )
            self._write_atomic(state_path, run_to_json(run))

    def save(self, run: ResearchRun, expected_revision: int) -> None:
        # Validation of the proposed snapshot can happen before acquiring the
        # lock. The comparison, transition validation against the latest state,
        # and atomic replacement form the actual cross-process CAS boundary.
        validate_run(run)
        with self._state_lock(run.id):
            current = self.load(run.id)
            if current.state_revision != expected_revision:
                raise RevisionConflictError(
                    f"expected revision {expected_revision}, found "
                    f"{current.state_revision}"
                )
            validate_transition(current, run)
            self._write_atomic(self._state_path(run.id), run_to_json(run))

    @staticmethod
    def _write_atomic(path: Path, payload: str) -> None:
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                prefix=f".{path.name}.",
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
