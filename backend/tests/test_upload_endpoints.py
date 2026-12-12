"""Upload endpoints: authz, metadata stripping and rejection."""

import io

from PIL import Image

from backend.utils.uploads import UPLOAD_ROOT


def _jpeg_with_exif():
    img = Image.new("RGB", (16, 16), "blue")
    exif = Image.Exif()
    exif[0x0112] = 6  # orientation
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    buf.seek(0)
    return buf


def _cleanup(url):
    if not url or not url.startswith("/uploads/"):
        return
    (UPLOAD_ROOT / url[len("/uploads/"):]).unlink(missing_ok=True)


def test_profile_picture_upload_strips_metadata(client, auth_headers, make_user):
    user = make_user()
    resp = client.post(
        "/api/profile/upload-profile-picture",
        data={"profile_picture": (_jpeg_with_exif(), "photo.jpg")},
        content_type="multipart/form-data",
        headers=auth_headers(user),
    )
    assert resp.status_code == 200
    url = resp.get_json()["profile_picture"]
    try:
        assert url.startswith("/uploads/profile_pictures/")
        stored = UPLOAD_ROOT / url[len("/uploads/"):]
        assert stored.exists()
        with Image.open(stored) as out:
            assert not dict(out.getexif())
    finally:
        _cleanup(url)


def test_upload_requires_auth(client):
    resp = client.post(
        "/api/profile/upload-profile-picture",
        data={"profile_picture": (_jpeg_with_exif(), "photo.jpg")},
        content_type="multipart/form-data",
    )
    assert resp.status_code in (401, 422)


def test_upload_rejects_bad_type(client, auth_headers, make_user):
    user = make_user()
    resp = client.post(
        "/api/profile/upload-profile-picture",
        data={"profile_picture": (io.BytesIO(b"MZ"), "malware.exe")},
        content_type="multipart/form-data",
        headers=auth_headers(user),
    )
    assert resp.status_code == 400


def test_org_upload_requires_edit_permission(
    client, auth_headers, make_org, make_user, make_member
):
    org = make_org()
    viewer = make_user()
    make_member(org, viewer, "Viewer")

    resp = client.post(
        f"/api/organizations/{org.id}/upload-profile-image",
        data={"profile_image": (_jpeg_with_exif(), "photo.jpg")},
        content_type="multipart/form-data",
        headers=auth_headers(viewer),
    )
    assert resp.status_code == 403


def test_org_upload_allowed_for_admin(
    client, auth_headers, make_org, make_user, make_member
):
    org = make_org()
    admin = make_user()
    make_member(org, admin, "Admin")

    resp = client.post(
        f"/api/organizations/{org.id}/upload-profile-image",
        data={"profile_image": (_jpeg_with_exif(), "photo.jpg")},
        content_type="multipart/form-data",
        headers=auth_headers(admin),
    )
    assert resp.status_code == 200
    _cleanup(resp.get_json()["profile_image"])
