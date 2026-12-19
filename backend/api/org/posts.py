from flask import request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from .. import api_bp
from ...utils.timezone_utils import utc_now_iso, utc_iso
from ...extensions import db
from ...models import Post, Organization, User, CompanyFollow, Notification
from ...utils.org_permissions import HIRING_MANAGE, HIRING_VIEW, has_org_permission
import json


def _can_view_org(user, org_id):
    """Caller may see this org's draft/closed posts."""
    return has_org_permission(user, org_id, HIRING_VIEW)


def _can_manage_org(user, org_id):
    """Caller may create, edit, or delete this org's posts."""
    return has_org_permission(user, org_id, HIRING_MANAGE)
from datetime import datetime
from ...utils.pagination import Pagination, get_pagination_params, paginated_response, apply_filters_and_sorting, get_request_filters, get_sorting_params
from ...utils.kafka_service import kafka_service as kafka
from ...utils.cache import cached, invalidate_job_cache
from ...utils.security import sanitize_input
from ...models.post import application_counts

# Query-string filter/sort allowlist for the public job list. Filters must stay
# useful for job discovery without exposing every column as a query oracle.
POST_FILTER_FIELDS = frozenset({
    "organization_id", "title", "category", "location", "employment_type",
    "salary_min", "salary_max",
})
POST_SORT_FIELDS = frozenset({
    "created_at", "updated_at", "title", "salary_min", "salary_max", "view_count",
})


def _parse_salary(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (ValueError, TypeError):
        raise ValueError("Invalid salary value")

@api_bp.route("/organizations/<int:org_id>/posts", methods=["GET"])
@jwt_required(optional=True)
def list_posts_for_org(org_id):
    org = db.get_or_404(Organization, org_id)
    # Eager-load the org once: to_dict() touches it per post, and the identity
    # map alone would still cost one query per distinct org.
    posts = (
        Post.query.filter_by(organization_id=org_id)
        .options(selectinload(Post.organization))
        .all()
    )
    # Security: inactive/closed postings are visible only to the org's own
    # managers (the JobPosts management page needs them). Public and
    # unrelated callers see the same active-only surface as GET /api/posts.
    try:
        uid = get_jwt_identity()
        caller = db.session.get(User, int(uid)) if uid is not None else None
        if not _can_view_org(caller, org_id):
            posts = [p for p in posts if p.status == "active"]
    except (TypeError, ValueError):
        posts = [p for p in posts if p.status == "active"]
    counts = application_counts([p.id for p in posts])
    return jsonify([p.to_dict(application_count=counts.get(p.id, 0)) for p in posts])

@api_bp.route("/posts", methods=["POST"])
@jwt_required()
def create_post():
    try:
        payload = request.get_json()
    except Exception:
        return jsonify({"error": "Invalid JSON in request body"}), 400

    org_id = payload.get("organization_id")
    title = payload.get("title")

    if not org_id or not title:
        return jsonify({"error": "organization_id and title required"}), 400

    try:
        caller = db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        caller = None
    if not _can_manage_org(caller, org_id):
        return jsonify({"error": "Forbidden for this organization"}), 403

    if len(title.strip()) < 3:
        return jsonify({"error": "title must be at least 3 characters"}), 400

    try:
        salary_min_value = _parse_salary(payload.get("salary_min"))
        salary_max_value = _parse_salary(payload.get("salary_max"))
    except ValueError as err:
        return jsonify({"error": str(err)}), 400

    if (
        salary_min_value is not None
        and salary_max_value is not None
        and salary_min_value > salary_max_value
    ):
        return jsonify({"error": "salary_min cannot be greater than salary_max"}), 400

    org = db.session.get(Organization, org_id)
    if not org:
        return jsonify({"error": "organization not found"}), 404

    # Parse application deadline if provided
    application_deadline = None
    if payload.get("application_deadline"):
        try:
            # Handle ISO format strings from frontend
            deadline_str = payload["application_deadline"]
            if deadline_str.endswith('Z'):
                deadline_str = deadline_str[:-1] + '+00:00'
            application_deadline = datetime.fromisoformat(deadline_str).date()
        except (ValueError, TypeError):
            return jsonify({"error": "Invalid application_deadline format"}), 400

    # Validate and serialize requirements
    requirements = payload.get("requirements")
    if requirements is not None:
        try:
            requirements_json = json.dumps(requirements)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid requirements format - must be JSON serializable"}), 400
    else:
        requirements_json = None

    try:
        post = Post(
            organization_id=org_id,
            title=title,
            description=payload.get("description"),
            location=payload.get("location"),
            employment_type=payload.get("employment_type"),
            category=payload.get("category"),
            salary_min=salary_min_value,
            salary_max=salary_max_value,
            salary_currency=payload.get("salary_currency", "USD"),
            requirements=requirements_json,
            application_deadline=application_deadline,
            status=payload.get("status", "active"),
        )
        db.session.add(post)
        db.session.flush()  # post.id, before assigning the slug

        # Public job URL (/in/jobs/<slug>). Title-derived and fixed from here
        # on, so a later title edit can't break a link already shared.
        from ...utils.slug import unique_post_slug
        from ...utils.embedding_refresh import enqueue_refresh
        post.slug = unique_post_slug(post.title, Post)

        # J5: new posts get their id during the flush above, so queue the
        # embedding refresh explicitly in the same transaction.
        enqueue_refresh(
            db.session,
            "job",
            post.id,
            reason="job_created",
            organization_id=str(post.organization_id) if post.organization_id is not None else None,
        )

        db.session.commit()
        
        # Invalidate job caches
        invalidate_job_cache()
        
        # Emit Kafka event for post creation
        kafka.emit_event('job_post_created', {
            'post_id': post.id,
            'organization_id': post.organization_id,
            'title': post.title,
            'status': post.status,
            'timestamp': utc_now_iso()
        })

        # Notify followers so their notification cards link straight to this job
        try:
            follower_ids = [
                row[0]
                for row in db.session.query(CompanyFollow.user_id)
                .filter_by(organization_id=post.organization_id)
                .all()
            ]
            for follower_id in follower_ids:
                db.session.add(Notification(
                    user_id=follower_id,
                    type="new_job_post",
                    title=f"{org.name} posted a new job",
                    message=f"{post.title} — tap to view and apply.",
                    related_organization_id=post.organization_id,
                    related_post_id=post.id,
                ))
            if follower_ids:
                db.session.commit()
        except Exception as notify_error:
            db.session.rollback()
            print(f"Failed to create follower notifications for post {post.id}: {notify_error}")

        return jsonify(post.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Failed to save job: {str(e)}"}), 500

@api_bp.route("/posts/<int:post_id>", methods=["PUT"])
@jwt_required()
def update_post(post_id):
    post = db.get_or_404(Post, post_id)

    try:
        caller = db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        caller = None
    if not _can_manage_org(caller, post.organization_id):
        return jsonify({"error": "Forbidden for this organization"}), 403

    payload = request.get_json(silent=True) or {}

    # Update fields
    if "title" in payload:
        post.title = payload["title"]
    if "description" in payload:
        post.description = payload["description"]
    if "location" in payload:
        post.location = payload["location"]
    if "employment_type" in payload:
        post.employment_type = payload["employment_type"]
    if "category" in payload:
        post.category = payload["category"]
    if "salary_min" in payload:
        try:
            post.salary_min = _parse_salary(payload["salary_min"])
        except ValueError as err:
            return jsonify({"error": str(err)}), 400
    if "salary_max" in payload:
        try:
            post.salary_max = _parse_salary(payload["salary_max"])
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

    if (
        post.salary_min is not None
        and post.salary_max is not None
        and post.salary_min > post.salary_max
    ):
        return jsonify({"error": "salary_min cannot be greater than salary_max"}), 400
    if "salary_currency" in payload:
        post.salary_currency = payload["salary_currency"]
    if "requirements" in payload:
        if payload["requirements"] is not None:
            try:
                post.requirements = json.dumps(payload["requirements"])
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid requirements format - must be JSON serializable"}), 400
        else:
            post.requirements = None
    if "application_deadline" in payload:
        if payload["application_deadline"]:
            try:
                # Handle ISO format strings from frontend
                deadline_str = payload["application_deadline"]
                if deadline_str.endswith('Z'):
                    deadline_str = deadline_str[:-1] + '+00:00'
                post.application_deadline = datetime.fromisoformat(deadline_str).date()
            except (ValueError, TypeError):
                return jsonify({"error": "Invalid application_deadline format"}), 400
        else:
            post.application_deadline = None
    if "status" in payload:
        post.status = payload["status"]

    try:
        db.session.commit()

        # Invalidate job caches
        invalidate_job_cache(post.id)
        
        # Emit Kafka event for post update
        kafka.emit_event('job_post_updated', {
            'post_id': post.id,
            'organization_id': post.organization_id,
            'title': post.title,
            'status': post.status,
            'updated_at': utc_now_iso()
        })
        
        return jsonify(post.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Failed to update job: {str(e)}"}), 500

@api_bp.route("/posts/<int:post_id>", methods=["DELETE"])
@jwt_required()
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    try:
        caller = db.session.get(User, int(get_jwt_identity()))
    except (TypeError, ValueError):
        caller = None
    if not _can_manage_org(caller, post.organization_id):
        return jsonify({"error": "Forbidden for this organization"}), 403
    try:
        post_id_val = post.id
        org_id_val = post.organization_id
        db.session.delete(post)
        db.session.commit()

        # Invalidate job caches
        invalidate_job_cache(post_id_val)
        
        # Emit Kafka event for post deletion
        kafka.emit_event('job_post_deleted', {
            'post_id': post_id_val,
            'organization_id': org_id_val,
            'timestamp': utc_now_iso()
        })
        
        return jsonify({"message": "post deleted"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"Failed to delete job: {str(e)}"}), 500

@api_bp.route("/posts", methods=["GET"])
@cached("job_listings", ttl=600)
def list_posts():
    """List posts with pagination, filtering, and sorting support"""
    # Get pagination parameters
    page, per_page = get_pagination_params()

    # Get filters from request (allowlisted)
    filters = get_request_filters(Post, allowed_fields=POST_FILTER_FIELDS)

    # Get sorting parameters
    sort_by, sort_order = get_sorting_params(
        default_sort='created_at', allowed_sort_fields=POST_SORT_FIELDS
    )

    # Build base query - only show active posts by default.
    # Eager-load the org: to_dict() touches it per post.
    query = Post.query.filter(Post.status == 'active').options(
        selectinload(Post.organization)
    )

    # Full-text search over title / requirements / description / category.
    # (The generic column filters below can't express `search`, so handle it here.)
    search_text = (request.args.get('search') or '').strip()
    if search_text:
        # Stored generated column + GIN index (see Post.SEARCH_VECTOR_EXPRESSION).
        tsq = func.plainto_tsquery('english', search_text[:500])
        query = query.filter(
            func.ts_rank(Post.search_vector, tsq) > 1e-6
        ).order_by(func.ts_rank(Post.search_vector, tsq).desc())

    # Apply filters and sorting
    query = apply_filters_and_sorting(query, Post, filters, sort_by, sort_order)

    # Apply pagination
    pagination_result = Pagination(query, page=page, per_page=per_page).paginate()

    # Batch application counts: one GROUP BY instead of one COUNT per post.
    items = pagination_result['items']
    counts = application_counts([p.id for p in items])
    data = [p.to_dict(application_count=counts.get(p.id, 0)) for p in items]
    return jsonify({"data": data, "pagination": pagination_result['pagination']}), 200

@api_bp.route("/posts/by-slug/<slug>", methods=["GET"])
@jwt_required(optional=True)
def get_post_by_slug(slug):
    """Resolve /in/jobs/<slug> to a post.

    Falls back to treating the segment as a numeric id, so a link that still
    carries an id keeps working without a separate redirect hop.
    """
    clean = sanitize_input(slug or "", max_length=140).strip().lower()
    if not clean:
        return jsonify({"error": "Not found"}), 404

    post = Post.query.filter(func.lower(Post.slug) == clean).first()
    if not post:
        if clean.isdigit():
            post = db.session.get(Post, int(clean))
    if not post:
        return jsonify({"error": "Not found"}), 404
    return get_post(post.id)


@api_bp.route("/posts/<int:post_id>", methods=["GET"])
@jwt_required(optional=True)
# Security: inactive/closed drafts visible only to managers, so requester
# must be part of cache key to avoid serving private cached response.
@cached("job_details", ttl=300, key_func=lambda post_id: f"{get_jwt_identity() or 'anon'}:post_{post_id}")
def get_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.status != "active":
        try:
            uid = get_jwt_identity()
            caller = db.session.get(User, int(uid)) if uid is not None else None
        except (TypeError, ValueError):
            caller = None
        if not _can_view_org(caller, post.organization_id):
            # 404 (not 403) to avoid confirming existence of drafts.
            return jsonify({"error": "Not Found"}), 404
    return jsonify(post.to_dict())


@api_bp.route("/posts/<int:post_id>/view", methods=["POST"])
@jwt_required(optional=True)
def record_post_view(post_id):
    """Record one detail view for a post (called by the job details page).

    Kept separate from GET /posts/<id> so cached detail responses don't
    swallow view increments.
    """
    post = db.get_or_404(Post, post_id)
    # Security: do not allow public enumeration/increment of drafts.
    if post.status != "active":
        try:
            uid = get_jwt_identity()
            caller = db.session.get(User, int(uid)) if uid is not None else None
        except (TypeError, ValueError):
            caller = None
        if not _can_view_org(caller, post.organization_id):
            return jsonify({"error": "Not Found"}), 404
    try:
        Post.query.filter_by(id=post.id).update(
            {Post.view_count: Post.view_count + 1},
            synchronize_session=False,
        )
        db.session.commit()
        # Refresh cached detail + listings so counts update promptly
        invalidate_job_cache(post.id)
    except Exception:
        db.session.rollback()
    return jsonify({"post_id": post.id}), 200