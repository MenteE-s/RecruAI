from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from .. import api_bp
from ...extensions import db
from ...models import Organization, User
from ...utils.org_permissions import has_org_permission, ORG_EDIT
import os
from werkzeug.utils import secure_filename

@api_bp.route("/organizations/<int:org_id>/upload-profile-image", methods=["POST"])
@jwt_required()
def upload_organization_profile_image(org_id):
    """Upload a profile image for an organization"""
    # Get current user
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    if not has_org_permission(user, org_id, ORG_EDIT):
        return jsonify({
            "error": "You do not have permission to edit this organization.",
            "code": "org_permission_denied",
            "permission": ORG_EDIT,
        }), 403

    org = db.get_or_404(Organization, org_id)

    if 'profile_image' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['profile_image']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    # Validate, re-encode (strips EXIF/GPS) and store under an opaque name.
    from ...utils.storage import get_storage
    from ...utils.uploads import store_upload
    try:
        relative_path = store_upload(file, "organization_images/profile_images", kind="image")
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    # Update organization profile image path (bucket URL when configured).
    profile_image_url = get_storage().public_url(relative_path)
    org.profile_image = profile_image_url
    db.session.commit()

    return jsonify({
        'message': 'Profile image uploaded successfully',
        'profile_image': profile_image_url
    }), 200

@api_bp.route("/organizations/<int:org_id>/upload-banner-image", methods=["POST"])
@jwt_required()
def upload_organization_banner_image(org_id):
    """Upload a banner image for an organization"""
    # Get current user
    user_id = get_jwt_identity()
    user = db.session.get(User, user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    if not has_org_permission(user, org_id, ORG_EDIT):
        return jsonify({
            "error": "You do not have permission to edit this organization.",
            "code": "org_permission_denied",
            "permission": ORG_EDIT,
        }), 403

    org = db.get_or_404(Organization, org_id)

    if 'banner_image' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['banner_image']

    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    # Validate, re-encode (strips EXIF/GPS) and store under an opaque name.
    from ...utils.storage import get_storage
    from ...utils.uploads import store_upload
    try:
        relative_path = store_upload(file, "organization_images/banner_images", kind="image")
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

    # Update organization banner image path (bucket URL when configured).
    banner_image_url = get_storage().public_url(relative_path)
    org.banner_image = banner_image_url
    db.session.commit()

    return jsonify({
        'message': 'Banner image uploaded successfully',
        'banner_image': banner_image_url
    }), 200