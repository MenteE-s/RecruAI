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


def test_s3_storage_signs_private_urls():
    """The signed-file route calls storage.signed_url for private uploads."""
    storage = S3Storage(bucket="bucket")
    storage._client = FakeS3()

    url = storage.signed_url("recordings/call.mp4", 300)

    assert url.startswith("https://signed.example/recordings/call.mp4")
    assert "op=get_object" in url


def test_s3_requires_a_bucket():
    with pytest.raises(ValueError):
        S3Storage(bucket="")


class FakeObjectStorage:
    """S3-shaped storage without boto3, for route/purge tests."""

    name = "s3"

    def __init__(self):
        self.deleted = []

    def public_url(self, relative_path):
        return f"https://cdn.example/uploads/{relative_path}"

    def signed_url(self, relative_path, max_age):
        return f"https://cdn.example/signed/{relative_path}?ttl={max_age}"

    def delete(self, relative_path):
        self.deleted.append(relative_path)
        return True


def test_public_upload_route_redirects_to_object_storage(client, monkeypatch):
    from backend.utils import storage as storage_module

    fake = FakeObjectStorage()
    monkeypatch.setattr(storage_module, "get_storage", lambda: fake)

    response = client.get("/uploads/banners/x.webp")

    assert response.status_code == 302
    assert response.headers["Location"] == "https://cdn.example/uploads/banners/x.webp"


def test_private_upload_route_still_refuses_public_access(client, monkeypatch):
    from backend.utils import storage as storage_module

    monkeypatch.setattr(storage_module, "get_storage", lambda: FakeObjectStorage())

    assert client.get("/uploads/recordings/x.mp4").status_code == 404


def test_signed_file_route_redirects_to_a_presigned_url(client, monkeypatch):
    from backend.utils import storage as storage_module
    from backend.utils.uploads import signed_file_url

    monkeypatch.setattr(storage_module, "get_storage", lambda: FakeObjectStorage())
    token = signed_file_url("recordings/x.mp4").rsplit("/", 1)[-1]

    response = client.get(f"/api/files/{token}")

    assert response.status_code == 302
    assert response.headers["Location"].startswith(
        "https://cdn.example/signed/recordings/x.mp4"
    )


def test_account_purge_deletes_from_object_storage(app, monkeypatch):
    from backend.utils import storage as storage_module
    from backend.utils.account_deletion import _remove_uploads

    fake = FakeObjectStorage()
    monkeypatch.setattr(storage_module, "get_storage", lambda: fake)

    _remove_uploads(["uploads/profile_pictures/user_1_profile.png"], user_id=1)

    assert "profile_pictures/user_1_profile.png" in fake.deleted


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
