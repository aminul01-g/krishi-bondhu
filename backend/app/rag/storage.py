"""Local document storage under UPLOAD_DIR/workspaces/<ws>/<doc_id>/…

Filenames are sanitized (basename only), writes are contained inside the
workspace directory, and sizes are capped by the caller before writing.
"""

from __future__ import annotations

import os
import re

from app.core.config import settings


def upload_root() -> str:
    return os.path.abspath(settings.upload_dir or "/tmp/uploads")


def sanitize_filename(filename: str | None) -> str:
    base = os.path.basename((filename or "document").strip()) or "document"
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base)
    return base[:180] or "document"


def document_dir(workspace_id: str, document_id: str) -> str:
    root = os.path.join(upload_root(), "workspaces", re.sub(r"[^A-Za-z0-9_-]", "_", workspace_id), document_id)
    os.makedirs(root, exist_ok=True)
    return root


def store_bytes(workspace_id: str, document_id: str, filename: str | None, data: bytes) -> str:
    directory = document_dir(workspace_id, document_id)
    path = os.path.join(directory, sanitize_filename(filename))
    root_real = os.path.realpath(upload_root())
    if os.path.commonpath([root_real, os.path.realpath(path)]) != root_real:
        raise ValueError("Invalid storage path")
    with open(path, "wb") as fh:
        fh.write(data)
    return path


def read_bytes(path: str | None) -> bytes | None:
    if not path:
        return None
    root_real = os.path.realpath(upload_root())
    candidate = os.path.realpath(path)
    if os.path.commonpath([root_real, candidate]) != root_real:
        return None
    if not os.path.isfile(candidate):
        return None
    with open(candidate, "rb") as fh:
        return fh.read()
