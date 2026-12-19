"""Upload storage: local default, S3-compatible backend, and the write path."""

import io

import pytest

from backend.utils.storage import LocalStorage, S3Storage, get_storage


@pytest.fixture(autouse=True)
def _clear_storage_cache(app):
    app.extensions.pop("upload_storage", None)
    yield
    app.extensions.pop("upload_storage", None)


def test_local_storage_roundtrip(tmp_path):
    storage = LocalStorage(tmp_path)

    assert storage.save("banners/a.webp", b"data") == "banners/a.webp"
    assert storage.exists("banners/a.webp")
    assert storage.read("banners/a.webp") == b"data"
    assert storage.public_url("banners/a.webp") == "/uploads/banners/a.webp"
    assert storage.delete("banners/a.webp") is True
    assert not storage.exists("banners/a.webp")


def test_local_storage_refuses_traversal(tmp_path):
    storage = LocalStorage(tmp_path / "root")

    with pytest.raises(ValueError):
        storage.save("../escape.txt", b"x")
    assert storage.exists("../escape.txt") is False
    assert storage.delete("../escape.txt") is False


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.deleted = []

    def put_object(self, Bucket, Key, Body):
        self.objects[Key] = Body

    def get_object(self, Bucket, Key):
        class Body:
            def __init__(self, data):
                self.data = data

            def read(self):
                return self.data

        return {"Body": Body(self.objects[Key])}

    def head_object(self, Bucket, Key):
        if Key not in self.objects:
            raise KeyError(Key)
        return {}

    def delete_object(self, Bucket, Key):
        self.deleted.append(Key)
        self.objects.pop(Key, None)

    def generate_presigned_url(self, operation, Params, ExpiresIn):
        return f"https://signed.example/{Params['Key']}?op={operation}"


def test_s3_storage_uses_the_configured_bucket():
    storage = S3Storage(
        bucket="recruai-uploads", public_base_url="https://cdn.example/uploads/"
    )
    fake = FakeS3()
    storage._client = fake

    storage.save("banners/a.webp", b"data")

    assert fake.objects == {"banners/a.webp": b"data"}
    assert storage.exists("banners/a.webp") is True
    assert storage.read("banners/a.webp") == b"data"
    assert (
        storage.public_url("banners/a.webp")
        == "https://cdn.example/uploads/banners/a.webp"
    )
    assert storage.delete("banners/a.webp") is True
    assert fake.deleted == ["banners/a.webp"]


def test_s3_storage_falls_back_to_presigned_urls():
    storage = S3Storage(bucket="bucket")
    storage._client = FakeS3()

    assert storage.public_url("x.webp").startswith("https://signed.example/x.webp")


def test_s3_requires_a_bucket():
    with pytest.raises(ValueError):
        S3Storage(bucket="")


def test_get_storage_defaults_to_local(app):
    assert get_storage().name == "local"


def test_get_storage_selects_s3(app, monkeypatch):
    monkeypatch.setitem(app.config, "UPLOAD_STORAGE", "s3")
    monkeypatch.setitem(app.config, "UPLOAD_S3_BUCKET", "bucket")

    assert get_storage().name == "s3"


def test_store_upload_writes_through_storage(app, monkeypatch):
    from PIL import Image
    from werkzeug.datastructures import FileStorage

    from backend.utils import uploads as uploads_module

    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color="red").save(buffer, format="PNG")
    buffer.seek(0)
    file = FileStorage(stream=buffer, filename="pic.png")

    class Recording:
        def __init__(self):
            self.saved = {}

        def save(self, relative_path, data):
            self.saved[relative_path] = data
            return relative_path

    recorder = Recording()
    monkeypatch.setattr(uploads_module, "get_storage", lambda: recorder)

    relative = uploads_module.store_upload(file, "profile_pictures")

    assert relative.startswith("profile_pictures/")
    assert recorder.saved[relative]
