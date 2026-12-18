"""Seeding is a developer/operator action, never a production one.

The compose profile already makes seeding opt-in, but a script run by hand
inside a production container must refuse too: seeded rows are the paid content
bank, and a bad seed is hard to tell apart from authored content.
"""

import os
import sys


def refuse_in_production() -> None:
    production = (
        os.getenv("PRODUCTION") == "1"
        or os.getenv("FLASK_ENV", "").strip().lower() == "production"
    )
    if production:
        sys.exit(
            "refusing to seed in production "
            "(PRODUCTION=1 / FLASK_ENV=production)"
        )
