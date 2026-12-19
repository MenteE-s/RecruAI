"""Pluggable blob storage for uploads.

Local disk is the default. S3-compatible object storage (AWS S3, OCI Object
Storage, MinIO, R2...) is opt-in with ``UPLOAD_STORAGE=s3`` so the API can run
as multiple replicas without a shared filesystem. Callers use one interface
and never branch on the backend.

Keys are the same relative paths the local backend uses
(``banners/ab12.webp``), so existing database rows keep working after a move.
"""

from pathlib import Path

from flask import current_app

UPLOAD_ROOT = Path(__file__).resolve().parents[1] / "uploads"


class LocalStorage:
    """Files under ``backend/uploads`` (the only backend tests need)."""

    name = "local"

    def __init__(self, root=None):
        self.root = Path(root or UPLOAD_ROOT)

    def _target(self, relative_path):
        target = (self.root / relative_path).resolve()
        root = self.root.resolve()
        if target != root and root not in target.parents:
            raise ValueError("path outside the upload root")
        return target

    def save(self, relative_path, data):
        target = self._target(relative_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return relative_path

    def read(self, relative_path):
        return self._target(relative_path).read_bytes()

    def exists(self, relative_path):
        try:
            return self._target(relative_path).is_file()
        except ValueError:
            return False

    def delete(self, relative_path):
        try:
            target = self._target(relative_path)
        except ValueError:
            return False
        if target.is_file():
            target.unlink()
            return True
        return False

    def public_url(self, relative_path):
        return f"/uploads/{relative_path}"


class S3Storage:
    """S3-compatible object storage; boto3 is imported only when used."""

    name = "s3"

    def __init__(self, bucket, region=None, endpoint_url=None, public_base_url=None):
        if not bucket:
            raise ValueError("UPLOAD_S3_BUCKET is required when UPLOAD_STORAGE=s3")
        self.bucket = bucket
        self.region = region
        self.endpoint_url = endpoint_url
        self.public_base_url = (public_base_url or "").rstrip("/")
        self._client = None

    def _s3(self):
        if self._client is None:
            try:
                import boto3
            except ImportError as exc:  # pragma: no cover - depends on install
                raise RuntimeError(
                    "UPLOAD_STORAGE=s3 requires the boto3 package"
                ) from exc
            self._client = boto3.client(
                "s3",
                region_name=self.region,
                endpoint_url=self.endpoint_url,
            )
        return self._client

    def save(self, relative_path, data):
        self._s3().put_object(Bucket=self.bucket, Key=relative_path, Body=data)
        return relative_path

    def read(self, relative_path):
        body = self._s3().get_object(
            Bucket=self.bucket, Key=relative_path
        )["Body"]
        return body.read()

    def exists(self, relative_path):
        try:
            self._s3().head_object(Bucket=self.bucket, Key=relative_path)
            return True
        except Exception:
            return False

    def delete(self, relative_path):
        self._s3().delete_object(Bucket=self.bucket, Key=relative_path)
        return True

    def signed_url(self, relative_path, expires_in=300):
        """Short-lived GET URL for a private object (recordings, resumes)."""
        return self._s3().generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": relative_path},
            ExpiresIn=int(expires_in),
        )

    def public_url(self, relative_path):
        if self.public_base_url:
            return f"{self.public_base_url}/{relative_path}"
        return self._s3().generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": relative_path},
            ExpiresIn=3600,
        )


def get_storage():
    """Storage backend for this app, built once and cached on the app."""
    cached = current_app.extensions.get("upload_storage")
    if cached is not None:
        return cached

    if (current_app.config.get("UPLOAD_STORAGE") or "local").lower() == "s3":
        storage = S3Storage(
            bucket=current_app.config.get("UPLOAD_S3_BUCKET"),
            region=current_app.config.get("UPLOAD_S3_REGION"),
            endpoint_url=current_app.config.get("UPLOAD_S3_ENDPOINT_URL"),
            public_base_url=current_app.config.get("UPLOAD_S3_PUBLIC_BASE_URL"),
        )
    else:
        storage = LocalStorage()

    current_app.extensions["upload_storage"] = storage
    return storage
