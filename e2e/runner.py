"""Runner: executes the public checks, then one module per signed-in feature."""

import os
import sys

from playwright.sync_api import sync_playwright

from . import (
    test_agents,
    test_auth,
    test_coaching,
    test_feed,
    test_jobs,
    test_network,
    test_org,
    test_org_agents,
    test_org_interviews,
    test_org_jobs,
    test_org_team,
    test_profile,
    test_public,
    test_resume,
    test_search,
    test_settings,
    test_shareable,
)
from .common import BASE_URL, HEADLESS, LIVE, SLOW_MO, Ctx, record, results, safe_print

# Order matters: individual features run on the fresh account first, then the
# organisation flows (creating a company page changes the account's context).
# Coaching runs after the organisation because question authoring is gated to
# page administrators; search runs last because it looks up the team member,
# company and job post created by the earlier modules.
FEATURE_MODULES = [
    test_auth,
    test_profile,
    test_settings,
    test_feed,
    test_jobs,
    test_resume,
    test_network,
    test_agents,
    test_shareable,
    test_org,
    test_org_team,
    test_org_jobs,
    test_org_interviews,
    test_org_agents,
    test_coaching,
    test_search,
]


def _selected_modules():
    """Optional E2E_ONLY=settings,org filter for fast iteration."""
    only = [part.strip().lower() for part in os.environ.get("E2E_ONLY", "").split(",")
            if part.strip()]
    if not only:
        return FEATURE_MODULES

    def matches(module):
        short = module.__name__.rsplit(".", 1)[-1]
        return (short.removeprefix("test_").lower() in only
                or module.FEATURE.lower() in only)

    return [module for module in FEATURE_MODULES if matches(module)]


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS, slow_mo=SLOW_MO)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page_errors = []
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))

        try:
            page.goto(BASE_URL, timeout=15000)
        except Exception as err:
            print(f"\nCannot reach {BASE_URL} - is the dev server running?\n  {err}")
            browser.close()
            sys.exit(1)

        safe_print(
            f"\nRecruAI e2e - {BASE_URL} "
            f"({'headless' if HEADLESS else 'headed'})"
            f"{' [LIVE read-only]' if LIVE else ''}\n"
        )

        ctx = Ctx(browser, page)
        test_public.run(page)

        if LIVE:
            record(None, "signed-in feature modules",
                   "skipped in LIVE mode: they create data and read the local OTP")
        else:
            for module in _selected_modules():
                safe_print(f"\n-- {module.FEATURE} --")
                try:
                    module.run(ctx)
                except Exception as err:  # keep going: one broken flow must not hide the rest
                    record(False, f"{module.FEATURE}: module crashed",
                           f"{type(err).__name__}: {str(err).splitlines()[0][:140]}")

        test_public.test_mobile(browser)
        test_public.test_no_uncaught_errors(page_errors)

        browser.close()

    passed = sum(1 for ok, _, _ in results if ok is True)
    failed = [r for r in results if r[0] is False]
    skipped = sum(1 for ok, _, _ in results if ok is None)

    safe_print("\n" + "-" * 60)
    safe_print(f"{passed} passed, {len(failed)} failed, {skipped} skipped")
    if failed:
        safe_print("\nFailures:")
        for _, name, detail in failed:
            safe_print(f"  - {name}" + (f" ({detail})" if detail else ""))
    sys.exit(1 if failed else 0)
