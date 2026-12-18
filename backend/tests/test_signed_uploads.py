"""Signed access to private uploads + image metadata stripping."""

import io

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from backend.utils import uploads as uploads_util


@pytest.fixture
def private_file(app):
    path = uploads_util.UPLOAD_ROOT / "recordings" / "pytest-recording.mp4"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"fake-video-bytes")
    yield "recordings/pytest-recording.mp4"
    path.unlink(missing_ok=True)


@pytest.fixture
def public_file(app):
    path = uploads_util.UPLOAD_ROOT / "pytest-public" / "logo.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("public")
    yield "pytest-public/logo.txt"
    path.unlink(missing_ok=True)


def test_signed_url_serves_private_file(client, private_file):
    url = uploads_util.signed_file_url(private_file)
    resp = client.get(url)
    assert resp.status_code == 200
    assert resp.data == b"fake-video-bytes"


def test_public_uploads_route_refuses_private_dirs(client, private_file):
    assert client.get(f"/uploads/{private_file}").status_code == 404


def test_public_uploads_route_still_serves_public_files(client, public_file):
    resp = client.get(f"/uploads/{public_file}")
    assert resp.status_code == 200
    assert resp.data == b"public"


def test_tampered_token_is_rejected(client, private_file):
    url = uploads_util.signed_file_url(private_file)
    assert client.get(url + "tampered").status_code == 404


def test_token_cannot_address_outside_uploads(app):
    token = uploads_util._serializer().dumps("../../secret.txt")
    with pytest.raises(ValueError):
        uploads_util.verify_file_token(token)


def _image_upload():
    img = Image.new("RGB", (16, 16), "red")
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    buf.seek(0)
    return FileStorage(stream=buf, filename="photo.jpg")


def test_store_upload_strips_image_metadata(app):
    relative = uploads_util.store_upload(_image_upload(), "pytest-images")
    stored = uploads_util.UPLOAD_ROOT / relative
    try:
        assert relative.endswith(".webp")
        with Image.open(stored) as result:
            assert not dict(result.getexif())
    finally:
        stored.unlink(missing_ok=True)


def test_store_upload_rejects_bad_extension(app):
    fs = FileStorage(stream=io.BytesIO(b"MZ"), filename="malware.exe")
    with pytest.raises(ValueError):
        uploads_util.store_upload(fs, "pytest-images")


def test_store_upload_rejects_oversized(app):
    fs = FileStorage(stream=io.BytesIO(b"x" * 2048), filename="big.png")
    with pytest.raises(ValueError):
        uploads_util.store_upload(fs, "pytest-images", max_bytes=1024)
