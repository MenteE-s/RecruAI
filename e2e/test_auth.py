"""Authentication: sign up, OTP verification, signed-in tour, sign out, sign in."""

import re

from .common import (BASE_URL, fetch_latest_otp, fetch_outbox_field, goto, has_text,
                     record, sign_in, wait_until)

FEATURE = "auth (sign up / OTP / sign out / sign in)"

# Every main signed-in entry point. Legacy paths are included on purpose:
# they should redirect to the current /in/* route without bouncing to sign-in.
SIGNED_IN_PAGES = [
    ("feed", "/feed"),
    ("profile", "/profile"),
    ("job discovery", "/in/jobs"),
    ("saved jobs", "/in/jobs/saved"),
    ("applied jobs", "/in/jobs/applied"),
    ("resume builder", "/resume"),
    ("coaching", "/coaching"),
    ("network", "/network"),
    ("analytics", "/analytics"),
    ("ai agents", "/ai-agents"),
    ("shareable profiles", "/shareable-profiles"),
    ("interviews", "/interviews"),
    ("cvai", "/cvai"),
    ("practice", "/practice"),
    ("jobs", "/jobs"),
]


def run(ctx):
    page = ctx.page

    # ---- sign up ----
    goto(page, "/register")
    page.fill("#register-name", ctx.name)
    page.fill("#register-email", ctx.email)
    page.fill("#register-password", ctx.password)
    page.get_by_role("button", name=re.compile(r"create account", re.I)).first.click()

    otp_group = page.get_by_role("group", name="Verification code")
    try:
        otp_group.wait_for(state="visible", timeout=25000)  # breach check can be slow
        otp_screen = True
    except Exception:
        otp_screen = False
    record(otp_screen, "sign-up: OTP step appears",
           page.locator("body").inner_text()[:120].replace("\n", " "))

    otp = fetch_latest_otp(ctx.email) if otp_screen else None
    record(bool(otp), "sign-up: OTP readable from the outbox", otp or "not found")

    if otp_screen and otp:
        boxes = page.get_by_label(re.compile(r"^Digit \d$"))
        for i, digit in enumerate(otp):
            boxes.nth(i).fill(digit)  # the form auto-submits once all six are filled
        page.wait_for_timeout(3000)
        record("/feed" in page.url, "sign-up: OTP verifies and lands on /feed", page.url)

    # ---- signed-in tour ----
    for name, path in SIGNED_IN_PAGES:
        _, body = goto(page, path, wait=1200)
        ok = "/signin" not in page.url and len(body.strip()) > 40
        record(ok, f"signed-in page opens: {name} ({path})", f"ended at {page.url}")

    # ---- sign out ----
    signed_out = False
    for path in ("/feed", "/profile"):
        goto(page, path, wait=1000)
        target = page.get_by_role("button", name=re.compile(r"sign out", re.I)).first
        if not target.count():
            # Header layouts hide it behind the account dropdown.
            trigger = page.locator("button[aria-haspopup='menu']").first
            if trigger.count():
                trigger.click()
                page.wait_for_timeout(600)
                target = page.get_by_role("button", name=re.compile(r"sign out", re.I)).first
        if target.count():
            target.click()
            page.wait_for_timeout(600)
            confirm = page.get_by_role("button", name=re.compile(r"yes, sign out", re.I)).first
            if confirm.count():
                confirm.click()
            page.wait_for_timeout(1500)
            signed_out = True
            break
    record(signed_out, "sign-out: button found and used")
    if signed_out:
        record(
            "/signin" in page.url or page.url.rstrip("/") == BASE_URL,
            "sign-out: lands on sign-in (or home)",
            page.url,
        )

    # ---- sign back in ----
    sign_in(page, ctx.email, ctx.password)
    record("/feed" in page.url, "sign-in: real account reaches /feed", page.url)

    # ---- forgot / reset password ----
    goto(page, "/forgot-password")
    page.fill("#forgot-email", ctx.email)
    page.get_by_role("button", name=re.compile(r"^Send reset code$", re.I)).first.click()
    sent = has_text(page, r"Check your inbox", timeout=8000)
    record(sent, "forgot password: request confirms the inbox step")

    reset_code = fetch_outbox_field(ctx.email, kind="password_reset", field="code") if sent else None
    record(bool(reset_code), "forgot password: reset code is readable from the outbox",
           reset_code or "not found")

    if sent:
        page.get_by_role("button", name=re.compile(r"Enter reset code", re.I)).first.click()
        page.wait_for_timeout(1300)
        on_form = "/reset-password" in page.url and page.locator("#reset-code").count() > 0
        record(on_form, "reset password: form opens with the email carried over", page.url)
        prefilled = on_form and page.input_value("#reset-email") == ctx.email
        record(prefilled, "reset password: email is prefilled from the request")

        if on_form and reset_code:
            new_password = "E2e-New-Pass-456!"
            page.fill("#reset-code", reset_code)
            page.fill("#reset-password", new_password)
            page.fill("#reset-confirm-password", "Different-Pass-999!")
            page.get_by_role("button", name=re.compile(r"^Reset password$", re.I)).first.click()
            mismatch = has_text(page, r"do not match", timeout=4000)
            record(mismatch, "reset password: mismatched confirmation is rejected client-side")
            record("/reset-password" in page.url,
                   "reset password: stays on the form after a validation error")

            page.fill("#reset-confirm-password", new_password)
            page.get_by_role("button", name=re.compile(r"^Reset password$", re.I)).first.click()
            done = wait_until(
                lambda: has_text(page, r"password has been updated", timeout=250), 10000)
            record(bool(done), "reset password: valid code sets the new password")
            if done:
                ctx.password = new_password
                goto(page, "/feed", wait=1400)
                record("/signin" in page.url,
                       "reset password: older sessions are signed out", page.url)
                sign_in(page, ctx.email, ctx.password)
                record("/feed" in page.url,
                       "reset password: sign-in works with the new password", page.url)
