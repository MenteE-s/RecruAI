"""Individual settings: tabs, contact details, public profile link (slug)."""

import json
import re

from .common import (enter_otp, fetch_outbox_field, goto, has_text, page_body,
                     record, wait_until)

FEATURE = "settings"


def run(ctx):
    page = ctx.page

    goto(page, "/settings", wait=1800)
    record(has_text(page, r"Account") and "/settings" in page.url,
           "settings: account page opens")

    # Scope queries to the settings category nav: the top bar also has a
    # "Notifications" bell button that would otherwise win the match.
    settings_nav = page.locator("nav").filter(
        has=page.get_by_role("button", name=re.compile(r"^Company Page$"))
    ).first
    record(settings_nav.count() > 0, "settings: section navigation exists")

    # ---- every section tab opens without crashing ----
    tab_ok = settings_nav.count() > 0
    failed_tab = ""
    if tab_ok:
        for tab in ("Company Page", "Subscription", "Billing", "Notifications",
                    "Preferences", "Security", "Account"):
            # Subscription carries a TRIAL/PRO badge in its label, so match the prefix.
            btn = settings_nav.get_by_role(
                "button", name=re.compile(rf"^{re.escape(tab)}\b")
            ).first
            if not btn.count():
                tab_ok = False
                failed_tab = f"{tab}: button missing"
                break
            btn.click()
            page.wait_for_timeout(700)
            if "/settings" not in page.url or len(page_body(page).strip()) < 40:
                tab_ok = False
                failed_tab = f"{tab}: broken at {page.url}"
                break
    record(tab_ok, "settings: every section tab opens without crashing", failed_tab)

    # ---- contact details (back on Account tab) ----
    account_btn = settings_nav.get_by_role("button", name=re.compile(r"^Account$")).first
    if account_btn.count():
        account_btn.click()
        page.wait_for_timeout(700)

    contact_row = page.get_by_role("button", name=re.compile(r"Contact info", re.I)).first
    if contact_row.count():
        contact_row.click()
        page.wait_for_timeout(500)

    location = page.locator("input[placeholder='City, Country']").first
    phone = page.locator("input[placeholder='+92 300 1234567']").first
    record(location.count() > 0 and phone.count() > 0,
           "settings: contact detail fields exist")
    if location.count():
        location.fill(ctx.location)
        if phone.count():
            phone.fill(ctx.phone)
        save = page.get_by_role("button", name=re.compile(r"Save changes", re.I)).first
        record(save.count() > 0, "settings: contact details save button exists")
        if save.count():
            save.click()
            updated = wait_until(
                lambda: has_text(page, r"Contact details updated", timeout=300), 6000
            )
            record(bool(updated), "settings: contact details update succeeds")
            goto(page, "/settings", wait=1500)
            contact_row = page.get_by_role("button", name=re.compile(r"Contact info", re.I)).first
            if contact_row.count():
                contact_row.click()
                page.wait_for_timeout(500)
            loc = page.locator("input[placeholder='City, Country']").first
            val = loc.input_value() if loc.count() else ""
            record(val == ctx.location, "settings: contact details persist after reload",
                   f"value={val!r}")

    # ---- public profile link / slug ----
    slug_row = page.get_by_role("button", name=re.compile(r"Public profile link", re.I)).first
    record(slug_row.count() > 0, "settings: public profile link row exists")
    if slug_row.count():
        slug_row.click()
        opened = wait_until(
            lambda: page.locator("input[placeholder='yourname']").count() > 0, 4000
        )
        record(bool(opened), "settings: profile slug editor opens")
        if opened:
            slug = f"e2e-{ctx.run_tag}"
            slug_input = page.locator("input[placeholder='yourname']").first
            slug_input.fill(slug)
            page.get_by_role("button", name=re.compile(r"^Save$")).first.click()
            scope = slug_input.locator(
                "xpath=ancestor::div[contains(@class,'space-y-2.5')][1]")
            message = scope.locator("p.text-green-700, p.text-red-700").first
            outcome = wait_until(
                lambda: ("ok" if message.count() and "Saved." in message.inner_text()
                         else ("error" if message.count() else None)),
                6000,
            )
            record(outcome == "ok", "settings: public profile slug can be saved",
                   message.inner_text() if message.count() else "no message")
            if outcome == "ok":
                ctx.profile_slug = slug

    # ---- public profile renders at /in/<slug> ----
    if ctx.profile_slug:
        goto(page, f"/in/{ctx.profile_slug}", wait=2200)
        body = page_body(page)
        public_ok = (ctx.name in body and ctx.headline in body
                     and not re.search(r"Profile Not Found|page not found", body, re.I))
        record(public_ok, "settings: public profile link renders the profile",
               "" if public_ok else f"url={page.url} body={body[:120]!r}")
    else:
        record(None, "settings: public profile link renders the profile",
               "slug was not saved")

    # ---- email change: verify the new address before it takes effect ----
    goto(page, "/settings", wait=1600)
    account_btn = settings_nav.get_by_role("button", name=re.compile(r"^Account$")).first
    if account_btn.count():
        account_btn.click()
        page.wait_for_timeout(600)
    email_input = page.locator("form input[type='email']").first
    if not email_input.count():
        contact_row = page.get_by_role("button", name=re.compile(r"Contact info", re.I)).first
        if contact_row.count():
            contact_row.click()
            page.wait_for_timeout(500)
        email_input = page.locator("form input[type='email']").first
    record(email_input.count() > 0, "settings: email change field exists")
    if email_input.count():
        email_input.fill(ctx.new_email)
        page.get_by_role("button", name=re.compile(r"^Save changes$", re.I)).first.click()
        pending = has_text(page, r"Confirm your new email", timeout=8000)
        detail = ""
        if not pending:
            error_note = page.locator("form .text-red-700").first
            detail = (error_note.inner_text() if error_note.count()
                      else page_body(page)[:160].replace("\n", " "))
        record(pending, "settings: email change asks to verify the new address", detail)
        code = (fetch_outbox_field(ctx.new_email, kind="change_email_otp", field="code")
                if pending else None)
        if pending:
            record(bool(code), "settings: email change code is readable from the outbox",
                   code or "not found")
        else:
            record(None, "settings: email change code is readable from the outbox",
                   "no code was requested")
        if pending and code:
            enter_otp(page, code)
            verified = wait_until(
                lambda: has_text(page, r"Email address changed and verified", timeout=250),
                10000,
            )
            record(bool(verified), "settings: email change verifies and updates the account")
            if verified:
                ctx.email = ctx.new_email
                val = page.locator("form input[type='email']").first.input_value()
                record(val == ctx.email, "settings: contact form shows the new email", val)

    # ---- discoverability switch persists ----
    prefs_btn = settings_nav.get_by_role("button", name=re.compile(r"^Preferences$")).first
    if prefs_btn.count():
        prefs_btn.click()
        page.wait_for_timeout(900)
    switch = page.get_by_role("switch").first
    record(switch.count() > 0, "settings: findable-in-search switch exists")
    if switch.count():
        was_on = switch.get_attribute("aria-checked") == "true"
        switch.click()
        toggled = wait_until(
            lambda: switch.get_attribute("aria-checked") == ("false" if was_on else "true"),
            6000,
        )
        record(bool(toggled), "settings: findable-in-search switch toggles")
        goto(page, "/settings", wait=1500)
        prefs_btn = settings_nav.get_by_role("button", name=re.compile(r"^Preferences$")).first
        if prefs_btn.count():
            prefs_btn.click()
            page.wait_for_timeout(800)
        persisted = page.get_by_role("switch").first.get_attribute("aria-checked") == (
            "false" if was_on else "true")
        record(persisted, "settings: findable-in-search choice persists after reload")
        if persisted:
            page.get_by_role("switch").first.click()
            wait_until(
                lambda: page.get_by_role("switch").first.get_attribute("aria-checked")
                == ("true" if was_on else "false"),
                6000,
            )

    # ---- notification preferences are interactive and should persist ----
    notif_btn = settings_nav.get_by_role("button", name=re.compile(r"^Notifications$")).first
    if notif_btn.count():
        notif_btn.click()
        page.wait_for_timeout(800)
    boxes = page.locator("input[type='checkbox']")
    record(boxes.count() >= 3, "settings: notification preference toggles render",
           f"{boxes.count()} checkboxes")
    if boxes.count() >= 3:
        marketing = boxes.nth(2)
        was_checked = marketing.is_checked()
        marketing.locator("xpath=following-sibling::div[1]").click()
        page.wait_for_timeout(400)
        flipped = marketing.is_checked() != was_checked
        record(flipped, "settings: notification preference can be toggled")
        # Leave the section entirely, then come back: a remount must not reset it.
        settings_nav.get_by_role(
            "button", name=re.compile(r"^Preferences$")).first.click()
        page.wait_for_timeout(600)
        settings_nav.get_by_role(
            "button", name=re.compile(r"^Notifications$")).first.click()
        page.wait_for_timeout(700)
        after = page.locator("input[type='checkbox']").nth(2).is_checked()
        record(after == (not was_checked),
               "settings: notification preference persists after leaving the tab",
               "the checkbox resets to its default")

    # ---- privacy: export a JSON copy of the account ----
    security_btn = settings_nav.get_by_role("button", name=re.compile(r"^Security$")).first
    if security_btn.count():
        security_btn.click()
        page.wait_for_timeout(900)
    export_btn = page.get_by_role("button", name=re.compile(r"Export my data", re.I)).first
    record(export_btn.count() > 0, "settings: export-my-data control exists")
    if export_btn.count():
        export_btn.click()
        password = page.locator("input[placeholder='Current password']").first
        record(password.count() > 0, "settings: export asks for the current password")
        if password.count():
            password.fill(ctx.password)
            try:
                with page.expect_download(timeout=25000) as download_info:
                    page.get_by_role(
                        "button", name=re.compile(r"Download JSON", re.I)).first.click()
                download = download_info.value
                path = download.path()
                with open(path, "rb") as fh:
                    raw = fh.read().decode("utf-8", errors="replace")
                data = json.loads(raw)
                ok = (download.suggested_filename.endswith(".json")
                      and isinstance(data, dict) and ctx.email in raw)
                record(ok, "settings: data export downloads a JSON copy",
                       f"file={download.suggested_filename} bytes={len(raw)}")
            except Exception as err:
                msg = page_body(page)
                note = re.search(r"Could not export[^\n]*|wrong password[^\n]*", msg, re.I)
                record(False, "settings: data export downloads a JSON copy",
                       note.group(0) if note else f"{type(err).__name__}: {err}")
