"""On-demand image variants for public uploads (?w=).

The original is stored once; a width-capped WebP copy is generated on first
request, cached beside it, and reused. Anything we cannot variant falls back
to the original, and private directories stay unreachable.
"""

import io
import uuid

import pytest
from PIL import Image

from backend.utils.image_variants import (
    ALLOWED_WIDTHS,
    InvalidVariant,
    variant_key,
)
from backend.utils.uploads import UPLOAD_ROOT


def _write_image(width=2000, height=1000, mode="RGB"):
    name = f"test-{uuid.uuid4().hex}.webp"
    path = UPLOAD_ROOT / "profile_pictures" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    color = (0, 0, 255, 128) if mode == "RGBA" else "blue"
    Image.new(mode, (width, height), color).save(path, format="WEBP")
    return path


def _cleanup(path):
    path.unlink(missing_ok=True)
    for width in ALLOWED_WIDTHS:
        path.with_name(f"{path.stem}_w{width}.webp").unlink(missing_ok=True)


def _variant_file(path, width):
    return path.with_name(f"{path.stem}_w{width}.webp")


def _relative(path):
    return path.relative_to(UPLOAD_ROOT).as_posix()


def test_variant_is_downscaled_generated_once_and_cached(client):
    original = _write_image(width=2000, height=1000)
    try:
        with client.get(f"/uploads/{_relative(original)}?w=128") as first:
            assert first.status_code == 200
            assert first.headers["Content-Type"].startswith("image/webp")
            assert "immutable" in first.headers["Cache-Control"]
            data = first.data
        with Image.open(io.BytesIO(data)) as img:
            assert img.width == 128
            assert img.height == 64  # aspect ratio kept

        cached = _variant_file(original, 128)
        assert cached.exists()
        mtime = cached.stat().st_mtime_ns

        with client.get(f"/uploads/{_relative(original)}?w=128") as second:
            assert second.data == data
        assert cached.stat().st_mtime_ns == mtime  # served, not regenerated
    finally:
        _cleanup(original)


def test_variant_never_upscales_and_keeps_alpha(client):
    original = _write_image(width=64, height=64, mode="RGBA")
    try:
        with client.get(f"/uploads/{_relative(original)}?w=128") as resp:
            assert resp.status_code == 200
            data = resp.data
        with Image.open(io.BytesIO(data)) as img:
            assert img.width == 64
            assert "A" in img.getbands()
    finally:
        _cleanup(original)


def test_unknown_width_serves_the_original(client):
    original = _write_image(width=2000)
    try:
        with client.get(f"/uploads/{_relative(original)}?w=999") as resp:
            assert resp.status_code == 200
            data = resp.data
        with Image.open(io.BytesIO(data)) as img:
            assert img.width == 2000
        assert not _variant_file(original, 128).exists()
    finally:
        _cleanup(original)


def test_original_is_cacheable_and_nosniff(client):
    original = _write_image(width=300)
    try:
        with client.get(f"/uploads/{_relative(original)}") as resp:
            assert resp.status_code == 200
            assert resp.headers["X-Content-Type-Options"] == "nosniff"
            assert "immutable" in resp.headers["Cache-Control"]
    finally:
        _cleanup(original)


def test_private_directories_stay_hidden_even_with_a_variant(client):
    with client.get("/uploads/resumes/secret.pdf?w=128") as resp:
        assert resp.status_code == 404


def test_variant_key_is_allowlisted():
    assert variant_key("profile_pictures/a.webp", 128).endswith("_w128.webp")
    with pytest.raises(InvalidVariant):
        variant_key("profile_pictures/a.webp", 64)
    with pytest.raises(InvalidVariant):
        variant_key("", 128)
