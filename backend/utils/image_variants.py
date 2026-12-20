"""On-demand width-capped variants for public uploads.

Uploads are stored once at their full size. When a page asks for a smaller
rendering (``/uploads/.../abc.webp?w=128``) this module generates the variant
once, stores it next to the original (``abc_w128.webp``) and reuses it after
that. Upload names are opaque UUIDs and never change content, so originals and
variants can both be cached forever.

Variants are always WebP: the original may be PNG (alpha) or WebP, and the
stored name has to be knowable before the file is decoded. WebP keeps alpha and
compresses photographs far better than PNG at these sizes.
"""

import io

from .storage import get_storage

# The widths the UI actually renders: list rows, cards, detail view.
ALLOWED_WIDTHS = (128, 384, 1024)

_QUALITY = 85


class InvalidVariant(ValueError):
    """Not a variant we can serve; the caller falls back to the original."""


def variant_key(relative_path, width):
    """Storage key for the ``width``-pixel variant of ``relative_path``."""
    if width not in ALLOWED_WIDTHS:
        raise InvalidVariant(f"unsupported width: {width}")
    relative_path = str(relative_path or "").replace("\\", "/").lstrip("/")
    if not relative_path:
        raise InvalidVariant("empty path")
    stem = relative_path.rsplit(".", 1)[0]
    return f"{stem}_w{width}.webp"


def ensure_variant(relative_path, width):
    """Return the storage key of the variant, generating it on first use.

    Never upscales: a 64px image asked for at 128px is stored as-is. Raises
    ``InvalidVariant`` for an unsupported width or unreadable image; storage
    errors propagate to the caller, which then serves the original.
    """
    key = variant_key(relative_path, width)
    storage = get_storage()
    if storage.exists(key):
        return key

    from PIL import Image

    data = storage.read(relative_path)
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:  # noqa: BLE001 - any decode failure means "no variant"
        raise InvalidVariant("not a readable image") from exc

    if image.width > width:
        height = max(1, round(image.height * width / image.width))
        image = image.resize((width, height), Image.LANCZOS)

    out = io.BytesIO()
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    image.save(out, format="WEBP", quality=_QUALITY, method=4)
    storage.save(key, out.getvalue())
    return key
