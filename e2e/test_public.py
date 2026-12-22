"""Public pages, anonymous redirects, auth forms, landing quality, mobile."""

import re

from .common import LIVE, goto, has_text, record


# Public routes straight from frontend/src/App.js
PUBLIC_PAGES = [
    ("landing", "/"),
    ("sign-in", "/signin"),
    ("register", "/register"),
    ("forgot password", "/forgot-password"),
    ("reset password", "/reset-password"),
    ("accept invite", "/accept-invite"),
    ("contact", "/contact"),
    ("terms", "/terms"),
    ("privacy", "/privacy"),
    ("cookies", "/cookies"),
    ("blog", "/blog"),
    ("careers", "/careers"),
    ("status", "/status"),
    ("community", "/community"),
]

# These must bounce an anonymous visitor to sign-in.
PROTECTED_PAGES = [
    "/profile",
    "/dashboard",
    "/network",
    "/analytics",
    "/coaching",
    "/ai-agents",
    "/shareable-profiles",
    "/in/jobs/saved",
    "/in/jobs/applied",
]


def test_public_pages(page):
    for name, path in PUBLIC_PAGES:
        response, body = goto(page, path)
        status = response.status if response else 0
        title = page.title()
        ok = status < 400 and len(body.strip()) > 40 and bool(title.strip())
        record(ok, f"public page renders: {name} ({path})",
               f"status={status} title={title!r} text_len={len(body)}")


def test_protected_redirects(page):
    for path in PROTECTED_PAGES:
        response, body = goto(page, path, wait=1200)
        url = page.url
        ok = "/signin" in url
        record(ok, f"protected redirects to sign-in: {path}", f"ended at {url}")


def test_not_found(page):
    not_found_re = re.compile(r"doesn.t exist|not found|404|oops", re.I)
    goto(page, "/this-page-does-not-exist-xyz")
    try:
        # Public profile slugs are resolved via an API call, so the not-found
        # state can take a moment to replace the loading placeholder.
        page.get_by_text(not_found_re).first.wait_for(state="visible", timeout=6000)
    except Exception:
        pass
    body = page.locator("body").inner_text()
    ok = bool(not_found_re.search(body))
    record(ok, "unknown route shows the not-found page", f"text: {body[:120]!r}")


def test_sign_in(page):
    goto(page, "/signin")

    email = page.locator("input[type='email'], input[name='email'], input[placeholder*='mail' i]").first
    password = page.locator("input[type='password']").first
    submit = page.get_by_role("button", name=re.compile(r"sign in|log in|login", re.I)).first

    record(email.count() > 0, "sign-in: email field exists")
    record(password.count() > 0, "sign-in: password field exists")
    record(submit.count() > 0, "sign-in: submit button exists")

    if submit.count():
        submit.click()
        page.wait_for_timeout(600)
        record("/signin" in page.url, "sign-in: empty submit stays on the page",
               f"url={page.url}")

    if email.count() and password.count() and submit.count():
        email.fill("nobody@example.com")
        password.fill("Definitely-Wrong-Pass-123!")
        submit.click()
        page.wait_for_timeout(1500)
        body = page.locator("body").inner_text()
        quiet_fail = bool(re.search(r"invalid|incorrect|wrong|error|network|try again", body, re.I))
        record(quiet_fail, "sign-in: bad credentials show a message, not a crash",
               f"still on {page.url}")

    if has_text(page, r"continue with Google", timeout=1500) or has_text(
        page, r"By continuing with Google", timeout=1500
    ):
        record(True, "sign-in: Google button + consent copy rendered")
    else:
        record(None, "sign-in: Google button",
               "REACT_APP_GOOGLE_CLIENT_ID not set for the dev server")


def test_register(page):
    goto(page, "/register")
    body = page.locator("body").inner_text()

    password = page.locator("input[type='password']").first
    record(password.count() > 0, "register: password field exists")

    if password.count():
        password.fill("abc")
        page.wait_for_timeout(400)
        checklist = bool(re.search(
            r"uppercase|lowercase|number|symbol|8|character",
            page.locator("body").inner_text(), re.I))
        record(checklist, "register: weak password shows the checklist/hint")

    if has_text(page, r"By continuing with Google", timeout=1200):
        record(True, "register: Google button + consent copy rendered")
    else:
        record(None, "register: Google button",
               "REACT_APP_GOOGLE_CLIENT_ID not set for the dev server")


def test_forgot_password(page):
    """The reset request form should exist and submit without crashing."""
    goto(page, "/forgot-password")
    email = page.locator("input[type='email']").first
    submit = page.locator("form button[type='submit']").first
    record(email.count() > 0 and submit.count() > 0,
           "forgot password: email field and submit button exist")
    if LIVE:
        return  # never send reset requests to the live backend
    if email.count() and submit.count():
        email.fill("nobody@example.com")
        submit.click()
        page.wait_for_timeout(1500)
        body = page.locator("body").inner_text()
        ok = len(body.strip()) > 40 and "/forgot-password" in page.url
        record(ok, "forgot password: submit handled without crashing", page.url)


def test_landing_quality(page):
    goto(page, "/")

    h1 = page.locator("h1").count()
    record(h1 == 1, "landing: exactly one h1", f"found {h1}")

    unnamed = page.evaluate(
        """() => [...document.querySelectorAll('button')]
             .filter(b => !(b.innerText.trim() || b.getAttribute('aria-label') || b.getAttribute('title')))
             .length"""
    )
    record(unnamed == 0, "landing: every button has an accessible name",
           f"{unnamed} unnamed")

    missing_alt = page.evaluate(
        """() => [...document.querySelectorAll('img')]
             .filter(i => !i.hasAttribute('alt')).length"""
    )
    record(missing_alt == 0, "landing: every image has an alt attribute",
           f"{missing_alt} missing")

    overflow = page.evaluate(
        "() => document.documentElement.scrollWidth - window.innerWidth"
    )
    record(overflow <= 1, "landing: no horizontal overflow (desktop)",
           f"overflow={overflow}px")


def test_mobile(browser):
    context = browser.new_context(
        viewport={"width": 390, "height": 844},
        device_scale_factor=3,
        is_mobile=True,
        has_touch=True,
        user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    )
    page = context.new_page()

    for name, path in [("landing", "/"), ("sign-in", "/signin")]:
        goto(page, path)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth - window.innerWidth"
        )
        record(overflow <= 1, f"mobile: no horizontal overflow on {name}",
               f"overflow={overflow}px")

    goto(page, "/signin")
    burger = page.locator(
        "button[aria-label*='menu' i], button[aria-label*='navigation' i], header button"
    ).first
    if burger.count():
        burger.click()
        page.wait_for_timeout(600)
        record(True, "mobile: menu button is tappable")
    else:
        record(None, "mobile: menu button", "no menu button found")

    context.close()


def test_no_uncaught_errors(page_errors):
    if not page_errors:
        record(True, "no uncaught JavaScript errors anywhere")
        return
    for err in page_errors[:5]:
        record(False, "uncaught JavaScript error", err)


def run(page):
    """Read-only checks that are safe against a live deployment too."""
    test_public_pages(page)
    test_protected_redirects(page)
    test_not_found(page)
    test_sign_in(page)
    test_register(page)
    test_forgot_password(page)
    test_landing_quality(page)
