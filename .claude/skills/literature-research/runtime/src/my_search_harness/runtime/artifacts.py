"""Local filesystem mechanics for derived delivery artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from my_search_harness.domain.model import ArtifactKind, DeliveryBasis
from my_search_harness.domain.validation import DomainValidationError, validate_ref

from .codec import delivery_basis_from_dict, delivery_basis_to_dict


class ArtifactValidationError(RuntimeError):
    """A derived artifact is missing, corrupt, or stale for the current run."""


@dataclass(slots=True, frozen=True, kw_only=True)
class ReportArtifactMetadata:
    artifact_kind: ArtifactKind
    delivery_basis: DeliveryBasis
    publication_state_revision: int
    content_sha256: str
    brief_digest: str
    manuscript_digest: str
    reader_certification_sha256: str
    integrity_certification_sha256: str
    html_content_sha256: str | None = None


@dataclass(slots=True, frozen=True, kw_only=True)
class ReportArtifact:
    artifact_kind: ArtifactKind
    path: Path
    delivery_basis: DeliveryBasis
    publication_state_revision: int
    content_sha256: str
    brief_digest: str
    manuscript_digest: str
    reader_certification_sha256: str
    integrity_certification_sha256: str
    html_path: Path | None = None
    html_content_sha256: str | None = None


class LocalArtifactStore:
    """Thin local store for the report artifact."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)
        self._root.mkdir(parents=True, exist_ok=True)

    def write_report(
        self,
        run_id: str,
        content: str,
        delivery_basis: DeliveryBasis,
        publication_state_revision: int,
        brief_digest: str,
        manuscript_digest: str,
        html_content: str | None = None,
    ) -> ReportArtifact:
        content_bytes = content.encode("utf-8")
        content_sha256 = hashlib.sha256(content_bytes).hexdigest()
        artifact_directory = self._artifact_directory(run_id)
        artifact_directory.mkdir(parents=True, exist_ok=True)
        report_path = artifact_directory / "report.md"
        html_path = artifact_directory / "report.html"
        metadata_path = artifact_directory / "report.meta.json"

        basis_data = delivery_basis_to_dict(delivery_basis)
        if basis_data is None:
            raise ArtifactValidationError("report delivery basis must not be null")
        _require_state_revision(publication_state_revision)
        _require_sha256(brief_digest, "brief_digest")
        _require_sha256(manuscript_digest, "manuscript_digest")
        if html_content is not None and (
            not isinstance(html_content, str) or not html_content.strip()
        ):
            raise ArtifactValidationError("report HTML must be a non-empty string")
        html_bytes = html_content.encode("utf-8") if html_content is not None else None
        html_sha256 = (
            hashlib.sha256(html_bytes).hexdigest() if html_bytes is not None else None
        )
        reader_certification = _certification_digest(
            "reader", None, brief_digest, manuscript_digest
        )
        integrity_certification = _certification_digest(
            "integrity", basis_data, brief_digest, manuscript_digest
        )
        metadata = {
            "artifact_kind": ArtifactKind.REPORT.value,
            "delivery_basis": basis_data,
            "publication_state_revision": publication_state_revision,
            "content_sha256": content_sha256,
            "brief_digest": brief_digest,
            "manuscript_digest": manuscript_digest,
            "reader_certification_sha256": reader_certification,
            "integrity_certification_sha256": integrity_certification,
        }
        if html_sha256 is not None:
            metadata["html_content_sha256"] = html_sha256
        metadata_bytes = (json.dumps(metadata, indent=2, sort_keys=True) + "\n").encode(
            "utf-8"
        )
        # A failed multi-file publication must not retain a valid receipt for
        # any partially replaced files, even when the Markdown did not change.
        metadata_path.unlink(missing_ok=True)
        self._write_atomic(report_path, content_bytes)
        if html_bytes is not None:
            self._write_atomic(html_path, html_bytes)
        else:
            html_path.unlink(missing_ok=True)
        self._write_atomic(metadata_path, metadata_bytes)

        return ReportArtifact(
            artifact_kind=ArtifactKind.REPORT,
            path=report_path,
            delivery_basis=delivery_basis,
            publication_state_revision=publication_state_revision,
            content_sha256=content_sha256,
            brief_digest=brief_digest,
            manuscript_digest=manuscript_digest,
            reader_certification_sha256=reader_certification,
            integrity_certification_sha256=integrity_certification,
            html_path=html_path if html_sha256 is not None else None,
            html_content_sha256=html_sha256,
        )

    def read_report_metadata(self, run_id: str) -> ReportArtifactMetadata:
        metadata_path = self._artifact_directory(run_id) / "report.meta.json"
        try:
            payload = metadata_path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise ArtifactValidationError("report metadata is missing") from exc
        except (OSError, UnicodeError) as exc:
            raise ArtifactValidationError("report metadata cannot be read") from exc

        try:
            value = json.loads(payload)
            required_fields = {
                "artifact_kind",
                "delivery_basis",
                "publication_state_revision",
                "content_sha256",
                "brief_digest",
                "manuscript_digest",
                "reader_certification_sha256",
                "integrity_certification_sha256",
            }
            if not isinstance(value, dict) or set(value) not in (
                required_fields, required_fields | {"html_content_sha256"}
            ):
                raise ArtifactValidationError(
                    "report metadata must contain exactly the certified snapshot fields"
                )
            artifact_kind = ArtifactKind(value["artifact_kind"])
            delivery_basis = delivery_basis_from_dict(value["delivery_basis"])
            publication_state_revision = value["publication_state_revision"]
            content_sha256 = value["content_sha256"]
            brief_digest = value["brief_digest"]
            manuscript_digest = value["manuscript_digest"]
            reader_certification = value["reader_certification_sha256"]
            integrity_certification = value["integrity_certification_sha256"]
            html_sha256 = value.get("html_content_sha256")
            if delivery_basis is None:
                raise ArtifactValidationError(
                    "report metadata delivery basis must not be null"
                )
            _require_state_revision(publication_state_revision)
            _require_sha256(content_sha256, "content_sha256")
            _require_sha256(brief_digest, "brief_digest")
            _require_sha256(manuscript_digest, "manuscript_digest")
            _require_sha256(
                reader_certification, "reader_certification_sha256"
            )
            _require_sha256(
                integrity_certification, "integrity_certification_sha256"
            )
            if "html_content_sha256" in value:
                _require_sha256(html_sha256, "html_content_sha256")
            basis_data = delivery_basis_to_dict(delivery_basis)
            if reader_certification != _certification_digest(
                "reader", None, brief_digest, manuscript_digest
            ):
                raise ArtifactValidationError(
                    "report Reader certification does not match snapshot versions"
                )
            if integrity_certification != _certification_digest(
                "integrity", basis_data, brief_digest, manuscript_digest
            ):
                raise ArtifactValidationError(
                    "report Integrity certification does not match snapshot provenance"
                )
        except ArtifactValidationError:
            raise
        except (DomainValidationError, KeyError, TypeError, ValueError) as exc:
            raise ArtifactValidationError("report metadata is invalid") from exc

        return ReportArtifactMetadata(
            artifact_kind=artifact_kind,
            delivery_basis=delivery_basis,
            publication_state_revision=publication_state_revision,
            content_sha256=content_sha256,
            brief_digest=brief_digest,
            manuscript_digest=manuscript_digest,
            reader_certification_sha256=reader_certification,
            integrity_certification_sha256=integrity_certification,
            html_content_sha256=html_sha256,
        )

    def validate_report(
        self,
        run_id: str,
        expected_basis: DeliveryBasis | None,
        expected_publication_state_revision: int,
    ) -> ReportArtifact:
        report_path = self._artifact_directory(run_id) / "report.md"
        try:
            content = report_path.read_bytes()
        except FileNotFoundError as exc:
            raise ArtifactValidationError("report content is missing") from exc
        except OSError as exc:
            raise ArtifactValidationError("report content cannot be read") from exc

        metadata = self.read_report_metadata(run_id)
        if metadata.artifact_kind is not ArtifactKind.REPORT:
            raise ArtifactValidationError("report metadata has the wrong artifact kind")
        actual_sha256 = hashlib.sha256(content).hexdigest()
        if actual_sha256 != metadata.content_sha256:
            raise ArtifactValidationError(
                "report content digest does not match metadata"
            )
        if metadata.delivery_basis != expected_basis:
            raise ArtifactValidationError(
                "report delivery basis does not match the current run"
            )
        if (
            metadata.publication_state_revision
            != expected_publication_state_revision
        ):
            raise ArtifactValidationError(
                "report artifact belongs to a prior Delivery pass"
            )

        html_path = None
        if metadata.html_content_sha256 is not None:
            html_path = report_path.with_suffix(".html")
            try:
                html_content = html_path.read_bytes()
            except FileNotFoundError as exc:
                raise ArtifactValidationError("report HTML is missing") from exc
            except OSError as exc:
                raise ArtifactValidationError("report HTML cannot be read") from exc
            if hashlib.sha256(html_content).hexdigest() != metadata.html_content_sha256:
                raise ArtifactValidationError(
                    "report HTML digest does not match metadata"
                )

        return ReportArtifact(
            artifact_kind=ArtifactKind.REPORT,
            path=report_path,
            delivery_basis=metadata.delivery_basis,
            publication_state_revision=metadata.publication_state_revision,
            content_sha256=metadata.content_sha256,
            brief_digest=metadata.brief_digest,
            manuscript_digest=metadata.manuscript_digest,
            reader_certification_sha256=metadata.reader_certification_sha256,
            integrity_certification_sha256=metadata.integrity_certification_sha256,
            html_path=html_path,
            html_content_sha256=metadata.html_content_sha256,
        )

    def _artifact_directory(self, run_id: str) -> Path:
        validate_ref(run_id, "run", "run_id")
        return self._root / run_id / "artifacts"

    @staticmethod
    def _write_atomic(path: Path, payload: bytes) -> None:
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False,
            ) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        except BaseException:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
            raise


def _require_sha256(value: object, name: str) -> None:
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdef" for character in value)
    ):
        raise ArtifactValidationError(
            f"report metadata {name} must be a lowercase SHA-256 digest"
        )


def _require_state_revision(value: object) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ArtifactValidationError(
            "report metadata publication_state_revision must be a positive integer"
        )


def _certification_digest(
    role: str,
    delivery_basis: dict[str, object] | None,
    brief_digest: str,
    manuscript_digest: str,
) -> str:
    payload = json.dumps(
        {
            "role": role,
            "delivery_basis": delivery_basis,
            "brief_digest": brief_digest,
            "manuscript_digest": manuscript_digest,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
