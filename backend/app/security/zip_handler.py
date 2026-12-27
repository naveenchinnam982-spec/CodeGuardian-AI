import os
import re
import shutil
import stat
import tempfile
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict, List

from app.core.config import get_settings
from app.core.constants import EXTENSION_TO_LANGUAGE

IGNORED_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "dist",
    "build",
    ".next",
    ".mypy_cache",
    ".pytest_cache",
}


class ZipSecurityError(ValueError):
    """Raised when an uploaded ZIP violates security or size constraints."""


@dataclass
class ExtractedZipSession:
    upload_id: str
    archive_name: str
    extract_dir: str
    files: List[Dict]
    skipped_count: int
    total_extracted_bytes: int


# In-memory registry of extracted temporary archives (cleaned up on delete/shutdown)
_ZIP_SESSIONS: Dict[str, ExtractedZipSession] = {}


def _is_safe_member_path(name: str) -> bool:
    if not name or "\x00" in name:
        return False
    # Normalize backslashes to forward slashes for traversal check
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        return False
    pure = PurePosixPath(normalized)
    if ".." in pure.parts:
        return False
    return True


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    # Unix symlink mode bits stored in upper 16 bits of external_attr
    mode = info.external_attr >> 16
    return stat.S_ISLNK(mode)


def _detect_language(filename: str) -> str | None:
    dot_idx = filename.rfind(".")
    if dot_idx == -1:
        return None
    return EXTENSION_TO_LANGUAGE.get(filename[dot_idx:].lower())


def validate_and_extract_zip(zip_bytes: bytes, archive_name: str) -> ExtractedZipSession:
    """Safely validate and extract supported source files from an uploaded ZIP archive."""
    settings = get_settings()

    if len(zip_bytes) == 0:
        raise ZipSecurityError("Uploaded ZIP file is empty.")
    if len(zip_bytes) > settings.max_upload_size_bytes:
        raise ZipSecurityError(
            f"Archive exceeds maximum allowed size of {settings.max_upload_size_mb} MB."
        )

    temp_root = tempfile.mkdtemp(prefix="cg_zip_")
    archive_path = os.path.join(temp_root, "upload.zip")
    extract_dir = os.path.join(temp_root, "extracted")
    os.makedirs(extract_dir, exist_ok=True)

    try:
        with open(archive_path, "wb") as f:
            f.write(zip_bytes)

        if not zipfile.is_zipfile(archive_path):
            raise ZipSecurityError("Uploaded file is not a valid ZIP archive.")

        with zipfile.ZipFile(archive_path, "r") as zf:
            infos = zf.infolist()
            if len(infos) > settings.max_zip_files * 5:
                raise ZipSecurityError(
                    f"Archive contains too many entries ({len(infos)}). Maximum allowed is {settings.max_zip_files * 5}."
                )

            files_list: List[Dict] = []
            skipped_count = 0
            total_extracted = 0
            extracted_root_real = os.path.realpath(extract_dir)

            for info in infos:
                # Reject directories gracefully
                if info.is_dir():
                    continue

                if _is_symlink(info):
                    raise ZipSecurityError(
                        f"Archive rejected: symlink entry detected ('{info.filename}')."
                    )

                if not _is_safe_member_path(info.filename):
                    raise ZipSecurityError(
                        f"Archive rejected: unsafe path detected ('{info.filename}')."
                    )

                clean_rel = info.filename.replace("\\", "/").lstrip("./")
                parts = PurePosixPath(clean_rel).parts
                if any(part in IGNORED_DIRS for part in parts):
                    skipped_count += 1
                    continue

                lang = _detect_language(clean_rel)
                if not lang:
                    skipped_count += 1
                    continue

                if len(files_list) >= settings.max_zip_files:
                    raise ZipSecurityError(
                        f"Archive exceeds maximum supported source file count ({settings.max_zip_files})."
                    )

                # Reject encrypted entries
                if info.flag_bits & 0x1:
                    raise ZipSecurityError("Encrypted ZIP archives are not supported.")

                # Track declared uncompressed size before reading
                if info.file_size > settings.max_repo_file_bytes:
                    skipped_count += 1
                    continue

                target_path = os.path.realpath(os.path.join(extract_dir, *parts))
                if not target_path.startswith(extracted_root_real + os.sep):
                    raise ZipSecurityError(
                        f"Archive rejected: path traversal attempt detected ('{info.filename}')."
                    )

                os.makedirs(os.path.dirname(target_path), exist_ok=True)
                with zf.open(info, "r") as src, open(target_path, "wb") as dst:
                    bytes_written = 0
                    while True:
                        chunk = src.read(65536)
                        if not chunk:
                            break
                        bytes_written += len(chunk)
                        total_extracted += len(chunk)
                        if total_extracted > settings.max_zip_extracted_bytes:
                            raise ZipSecurityError(
                                f"Extracted archive size exceeds limit of {settings.max_zip_extracted_mb} MB (zip bomb protection)."
                            )
                        dst.write(chunk)

                files_list.append(
                    {
                        "path": clean_rel,
                        "size": bytes_written,
                        "language": lang,
                    }
                )

        # Remove the original archive file immediately to save space
        if os.path.exists(archive_path):
            os.unlink(archive_path)

        if not files_list:
            raise ZipSecurityError(
                "No supported source code files were found in the ZIP archive."
            )

        upload_id = str(uuid.uuid4())
        session = ExtractedZipSession(
            upload_id=upload_id,
            archive_name=os.path.basename(archive_name) or "upload.zip",
            extract_dir=extract_dir,
            files=sorted(files_list, key=lambda x: x["path"]),
            skipped_count=skipped_count,
            total_extracted_bytes=total_extracted,
        )
        _ZIP_SESSIONS[upload_id] = session
        return session

    except Exception:
        shutil.rmtree(temp_root, ignore_errors=True)
        raise


def read_extracted_file(upload_id: str, rel_path: str) -> tuple[str, str]:
    """Read a validated extracted source file from an active ZIP session."""
    session = _ZIP_SESSIONS.get(upload_id)
    if not session:
        raise KeyError("ZIP upload session not found or has expired.")

    if not _is_safe_member_path(rel_path):
        raise ZipSecurityError("Invalid file path requested.")

    allowed_map = {item["path"]: item["language"] for item in session.files}
    if rel_path not in allowed_map:
        raise KeyError(f"File '{rel_path}' is not in the uploaded archive selection.")

    root_real = os.path.realpath(session.extract_dir)
    full_path = os.path.realpath(os.path.join(session.extract_dir, *PurePosixPath(rel_path).parts))
    if not full_path.startswith(root_real + os.sep) or not os.path.isfile(full_path):
        raise ZipSecurityError("Requested file escapes archive root.")

    content = Path(full_path).read_text(encoding="utf-8", errors="replace")
    return content, allowed_map[rel_path]


def cleanup_zip_session(upload_id: str) -> None:
    session = _ZIP_SESSIONS.pop(upload_id, None)
    if session:
        parent = os.path.dirname(session.extract_dir)
        shutil.rmtree(parent, ignore_errors=True)


def cleanup_all_zip_sessions() -> None:
    for uid in list(_ZIP_SESSIONS.keys()):
        cleanup_zip_session(uid)
