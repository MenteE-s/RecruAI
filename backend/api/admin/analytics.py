"""Platform analytics endpoints (superadmin only)."""

from flask import jsonify, request

from .. import api_bp
from ..decorators import superadmin_required
from ...utils.application_metrics import stage_funnel, stuck_applications


@api_bp.route("/admin/analytics/applications", methods=["GET"])
@superadmin_required
def admin_application_analytics():
    """Pipeline funnel and stuck applications across all organizations."""
    stuck_days = request.args.get("stuck_days", default=14, type=int) or 14
    stuck_days = max(1, min(stuck_days, 365))
    return jsonify({
        **stage_funnel(),
        "stuck": stuck_applications(days=stuck_days),
        "stuck_days": stuck_days,
    }), 200
