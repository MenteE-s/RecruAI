"""Shared upload pipeline: validate, store opaquely, sign access.

Public assets (avatars, banners, org logos) stay under ``backend/uploads`` and
are served by ``/uploads/<path>``. Sensitive files (recordings, resumes,
exports) live in directories listed in ``PRIVATE_DIRS``: the public route
refuses them and they are reachable only through short-lived signed URLs
served by ``/api/files/<token>``.
"""

import io
import uuid
from pathlib import Path

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from .security import check_file_security

UPLOAD_ROOT = Path(__file__).resolve().parents[1] / "uploads"

# First path segment of anything the public /uploads route must never serve.
PRIVATE_DIRS = {"recordings", "resumes", "exports"}

_TOKEN_SALT = "recruai-signed-file"
DEFAULT_MAX_AGE_SECONDS = 3600


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=_TOKEN_SALT)


def _normalize(relative_path):
    relative_path = str(relative_path or "").replace("\\", "/").lstrip("/")
    if relative_path.startswith("uploads/"):
        relative_path = relative_path[len("uploads/"):]
    return relative_path


def is_private(relative_path):
    first = _normalize(relative_path).split("/", 1)[0]
    return first in PRIVATE_DIRS


def signed_file_url(relative_path, max_age=DEFAULT_MAX_AGE_SECONDS):
    """Short-lived URL for a private upload (relative to backend/uploads)."""
    token = _serializer().dumps(_normalize(relative_path))
    return f"/api/files/{token}"


def verify_file_token(token, max_age=DEFAULT_MAX_AGE_SECONDS):
    """Return the relative path for a signed token or raise ``ValueError``."""
    try:
        relative_path = _serializer().loads(token, max_age=max_age)
    except (BadSignature, SignatureExpired) as exc:
        raise ValueError("invalid or expired file link") from exc

    # Defense in depth: a valid signature must still not address anything
    # outside the uploads root.
    resolved = (UPLOAD_ROOT / relative_path).resolve()
    if UPLOAD_ROOT.resolve() not in resolved.parents:
        raise ValueError("invalid file path")
    return relative_path


def _strip_image_metadata(data, ext):
    """Re-encode an image, dropping EXIF/GPS and normalizing the format."""
    from PIL import Image

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as exc:
        raise ValueError("Invalid image file") from exc

    if img.mode not in ("RGB", "RGBA", "L"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

    out = io.BytesIO()
    if img.mode in ("RGBA", "L"):
        # PNG keeps alpha; Pillow writes no metadata unless asked.
        img.save(out, format="PNG", optimize=True)
        return out.getvalue(), "png"
    img.save(out, format="WEBP", quality=85, method=4)
    return out.getvalue(), "webp"


def store_upload(file_storage, subdir, kind="image", max_bytes=5 * 1024 * 1024):
    """Validate and save an upload under an opaque name.

    ``kind``: ``"image"`` re-encodes and strips metadata; ``"document"`` keeps
    the bytes after the shared extension/size checks.

    Returns the path relative to ``backend/uploads`` (e.g. ``"banners/ab12.webp"``).
    Raises ``ValueError`` with a user-safe message on rejection.
    """
    filename = file_storage.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    data = file_storage.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("File is too large")
    if not data:
        raise ValueError("Empty file")

    ok, error = check_file_security(filename, len(data))
    if not ok:
        raise ValueError(error or "Unsupported file")

    if kind == "image":
        data, ext = _strip_image_metadata(data, ext)

    target_dir = UPLOAD_ROOT / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    (target_dir / name).write_bytes(data)
    return f"{subdir}/{name}"
