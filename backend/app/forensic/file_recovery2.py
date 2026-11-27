"""
File Recovery Service
Performs conservative signature-based candidate carving on evidence files.

Important:
- A signature match is only a candidate, not proof of successful recovery.
- Candidate files remain UNKNOWN / NOT_VALIDATED until format-aware validation
  is implemented and passes.
- Original evidence is opened read-only; carved output is written separately.
"""

import hashlib
import logging
import os
import subprocess
from datetime import datetime

logger = logging.getLogger(__name__)

# Known file signatures. ZIP is classified as ZIP here; DOCX is a ZIP-based
# format and must be identified by validating its internal structure.
FILE_SIGNATURES = {
    "PDF": (b"%PDF", ".pdf"),
    "JPG": (b"\xff\xd8\xff", ".jpg"),
    "PNG": (b"\x89PNG\r\n\x1a\n", ".png"),
    "ZIP": (b"PK\x03\x04", ".zip"),
}

# Prevent a single signature hit from copying an unbounded amount of data.
# This is a candidate extraction limit, NOT a format-aware file boundary.
MAX_CANDIDATE_BYTES = 10 * 1024 * 1024
READ_CHUNK_SIZE = 1024 * 1024


def _calculate_sha256(path: str) -> str:
    """Return the SHA-256 digest. Raise an error if the file cannot be read."""
    digest = hashlib.sha256()
    with open(path, "rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(READ_CHUNK_SIZE), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _scan_signatures(file_path: str, recovered_dir: str) -> list:
    """
    Find known signatures and save bounded candidate slices.

    The output is deliberately marked UNKNOWN because this simple scanner
    does not identify reliable end-of-file boundaries or validate file format.
    """
    found = []
    os.makedirs(recovered_dir, exist_ok=True)

    try:
        file_size = os.path.getsize(file_path)
        with open(file_path, "rb") as source:
            for file_type, (signature, extension) in FILE_SIGNATURES.items():
                offset = 0
                candidate_index = 0

                while True:
                    source.seek(offset)
                    data = source.read()
                    position_in_buffer = data.find(signature)

                    if position_in_buffer < 0:
                        break

                    absolute_offset = offset + position_in_buffer
                    candidate_size = min(
                        MAX_CANDIDATE_BYTES,
                        file_size - absolute_offset,
                    )

                    source.seek(absolute_offset)
                    candidate_data = source.read(candidate_size)

                    if not candidate_data:
                        break

                    file_name = (
                        f"candidate_{file_type}_{absolute_offset:012X}_"
                        f"{candidate_index}{extension}"
                    )
                    output_path = os.path.join(recovered_dir, file_name)

                    try:
                        with open(output_path, "wb") as output:
                            output.write(candidate_data)

                        found.append(
                            {
                                "file_type": file_type,
                                "file_name": file_name,
                                "file_path": output_path,
                                "offset": absolute_offset,
                                "size": len(candidate_data),
                                "sha256": _calculate_sha256(output_path),
                                "recovery_method": "signature_candidate_scan",
                                "recovery_status": "UNKNOWN",
                                "validation_status": "NOT_VALIDATED",
                            }
                        )
                        candidate_index += 1
                    except OSError as error:
                        logger.warning(
                            "Could not write candidate at offset %s: %s",
                            absolute_offset,
                            error,
                        )

                    # Continue searching after the signature itself, allowing
                    # additional occurrences of the same signature to be found.
                    offset = absolute_offset + len(signature)

    except OSError as error:
        logger.error("Cannot scan evidence file %s: %s", file_path, error)
        raise

    return found


def _collect_tool_output(output_dir: str, method: str) -> list:
    """Collect files produced by an external carving tool."""
    results = []

    for root, _, file_names in os.walk(output_dir):
        for file_name in file_names:
            if file_name.lower() in {"audit.txt", "README.txt"}:
                continue

            file_path = os.path.join(root, file_name)
            if not os.path.isfile(file_path):
                continue

            try:
                results.append(
                    {
                        "file_type": (
                            os.path.splitext(file_name)[1].lstrip(".").upper()
                            or "UNKNOWN"
                        ),
                        "file_name": file_name,
                        "file_path": file_path,
                        # Tool output is not assumed to expose a verified offset.
                        "offset": None,
                        "size": os.path.getsize(file_path),
                        "sha256": _calculate_sha256(file_path),
                        "recovery_method": method,
                        "recovery_status": "UNKNOWN",
                        "validation_status": "NOT_VALIDATED",
                    }
                )
            except OSError as error:
                logger.warning("Could not inspect tool output %s: %s", file_path, error)

    return results


def _run_foremost(file_path: str, output_dir: str) -> list:
    """Run Foremost if installed and collect its output."""
    os.makedirs(output_dir, exist_ok=True)

    try:
        subprocess.run(
            ["foremost", "-i", file_path, "-o", output_dir, "-T"],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return _collect_tool_output(output_dir, "foremost")
    except FileNotFoundError:
        logger.info("Foremost is not installed or not available on PATH; skipping.")
    except subprocess.TimeoutExpired:
        logger.warning("Foremost timed out while processing evidence.")
    except Exception as error:
        logger.warning("Foremost error: %s", error)

    return []


def _run_binwalk(file_path: str, output_dir: str) -> list:
    """Run Binwalk if installed and collect its output."""
    os.makedirs(output_dir, exist_ok=True)

    try:
        subprocess.run(
            ["binwalk", "--extract", "--directory", output_dir, file_path],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        return _collect_tool_output(output_dir, "binwalk")
    except FileNotFoundError:
        logger.info("Binwalk is not installed or not available on PATH; skipping.")
    except subprocess.TimeoutExpired:
        logger.warning("Binwalk timed out while processing evidence.")
    except Exception as error:
        logger.warning("Binwalk error: %s", error)

    return []


class FileRecoveryService:
    """Signature-based file candidate carving service."""

    def recover_files(self, evidence_id: str, db_session) -> list:
        """
        Scan one evidence file and persist candidate artifact metadata.

        Candidate detection is not equivalent to validated file recovery.
        """
        from app.models.models import (
            Evidence,
            RecoveredArtifact,
            TimelineEvent,
            AuditLog,
        )
        from config import Config

        evidence = db_session.get(Evidence, evidence_id)
        if evidence is None:
            raise ValueError(f"Evidence {evidence_id} not found")

        file_path = evidence.file_path
        if not file_path or not os.path.isfile(file_path):
            raise FileNotFoundError(
                f"Evidence file not found on disk: {file_path}"
            )

        recovered_dir = os.path.join(Config.RECOVERED_FOLDER, evidence_id)
        os.makedirs(recovered_dir, exist_ok=True)

        logger.info("Starting file candidate scan for evidence %s", evidence_id)

        # Primary signature scan.
        carved_files = _scan_signatures(file_path, recovered_dir)

        # Try Foremost. If it produces no files, try Binwalk.
        foremost_dir = os.path.join(recovered_dir, "foremost_out")
        foremost_files = _run_foremost(file_path, foremost_dir)

        binwalk_files = []
        if not foremost_files:
            binwalk_dir = os.path.join(recovered_dir, "binwalk_out")
            binwalk_files = _run_binwalk(file_path, binwalk_dir)

        all_files = carved_files + foremost_files + binwalk_files
        result_dicts = []

        try:
            for recovered in all_files:
                artifact = RecoveredArtifact(
                    evidence_id=evidence_id,
                    artifact_type=recovered.get("file_type", "UNKNOWN"),
                    artifact_path=recovered.get("file_path"),
                    file_name=recovered.get("file_name"),
                    file_size=recovered.get("size"),
                    sha256=recovered.get("sha256"),
                    recovery_method=recovered.get("recovery_method"),
                    file_offset=recovered.get("offset"),
                    recovery_status="UNKNOWN",
                    validation_status="NOT_VALIDATED",
                    confidence_score=None,
                    description=(
                        f"Candidate {recovered.get('file_type', 'UNKNOWN')} "
                        f"detected using "
                        f"{recovered.get('recovery_method', 'unknown method')}. "
                        "File boundaries and structure have not been validated."
                    ),
                    recovered_at=datetime.utcnow(),
                )
                db_session.add(artifact)

                timeline_event = TimelineEvent(
                    investigation_id=evidence.investigation_id,
                    event_type="file_recovery",
                    event_description=(
                        f"Candidate {recovered.get('file_type', 'UNKNOWN')} "
                        f"detected in evidence '{evidence.filename}'. "
                        "Validation is pending."
                    ),
                    actor="system",
                    target=recovered.get("file_name"),
                    platform=evidence.source_platform or "unknown",
                    source_evidence_id=evidence_id,
                    timestamp=datetime.utcnow(),
                )
                db_session.add(timeline_event)

                result_dicts.append(artifact.to_dict())

            audit = AuditLog(
                investigation_id=evidence.investigation_id,
                action="file_recovery_completed",
                actor="system",
                target_type="evidence",
                target_id=evidence_id,
                details=(
                    f'{{"candidate_count": {len(all_files)}, '
                    '"methods": ["signature_candidate_scan", "foremost", "binwalk"]}'
                    "}"
                ),
                timestamp=datetime.utcnow(),
            )
            db_session.add(audit)

            # This means the scan operation was processed, not that every
            # candidate was successfully recovered or validated.
            evidence.status = "processed"
            evidence.processed_at = datetime.utcnow()

            db_session.commit()

        except Exception as error:
            db_session.rollback()
            logger.exception("Database commit failed during file candidate scan.")
            raise error

        logger.info(
            "File candidate scan completed for evidence %s: %s candidate(s)",
            evidence_id,
            len(result_dicts),
        )
        return result_dicts
