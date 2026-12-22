"""Shareable profiles: create a public profile link, analytics modal, public view."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "shareable profiles"


def run(ctx):
    page = ctx.page

    goto(page, "/in/shareable-profiles", wait=2000)
    record(has_text(page, r"Shareable profiles", timeout=4000),
           "shareable: shareable profiles page renders")

    # ---- open the create modal ----
    new_btn = page.get_by_role("button", name=re.compile(r"^New$")).first
    if not new_btn.count():
        new_btn = page.get_by_role(
            "button", name=re.compile(r"create.*shareable profile", re.I)
        ).first
    record(new_btn.count() > 0, "shareable: new profile button exists")
    if new_btn.count():
        new_btn.click()
        modal_open = wait_until(
            lambda: page.locator("input[placeholder='your-name']").count() > 0, 4000
        )
        record(bool(modal_open), "shareable: create profile modal opens")
        if modal_open:
            page.fill("input[placeholder='your-name']", ctx.shareable_slug)
            # the slug availability check is debounced by 500ms
            page.wait_for_timeout(1500)
            # The empty-state button on the page has a similar label, so scope
            # the submit to the open dialog.
            dialog = page.get_by_role("dialog").first
            submit = dialog.get_by_role(
                "button", name=re.compile(r"^Create profile$", re.I)
            ).first
            record(submit.count() > 0 and not submit.is_disabled(),
                   "shareable: unique slug is accepted by the availability check")
            if submit.count() and not submit.is_disabled():
                submit.click()
                listed = wait_until(
                    lambda: page.get_by_text(f"/{ctx.shareable_slug}").count() > 0, 8000
                )
                record(bool(listed), "shareable: profile is created and listed",
                       ctx.shareable_slug)

    # ---- analytics (Stats) modal ----
    stats = page.get_by_role("button", name=re.compile(r"^Stats$")).first
    if stats.count():
        stats.click()
        opened = has_text(page, r"Profile analytics", timeout=4000)
        record(opened, "shareable: profile analytics modal opens")
        if opened:
            record(has_text(page, r"Total views", timeout=2000),
                   "shareable: analytics modal shows view summary")
            close = page.get_by_role("button", name=re.compile(r"Close modal", re.I)).first
            if close.count():
                close.click()
                page.wait_for_timeout(500)
    else:
        record(False, "shareable: Stats button exists for the created profile")

    # ---- public shareable profile link ----
    goto(page, f"/{ctx.shareable_slug}", wait=2200)
    body = page_body(page)
    ok = ctx.name in body and "Profile Not Found" not in body
    record(ok, "shareable: public profile link renders the profile",
           f"url={page.url} body={body[:110]!r}")

    def profile_card():
        return page.get_by_role("heading", name=f"/{ctx.shareable_slug}").first.locator(
            "xpath=ancestor::div[contains(@class,'flex-col')][1]")

    # ---- duplicate slug is rejected ----
    goto(page, "/in/shareable-profiles", wait=1800)
    new_btn = page.get_by_role("button", name=re.compile(r"^New$")).first
    if new_btn.count():
        new_btn.click()
        slug_input = page.locator("input[placeholder='your-name']").first
        if wait_until(lambda: slug_input.count() > 0, 4000):
            slug_input.fill(ctx.shareable_slug)
            page.wait_for_timeout(1800)  # availability check is debounced
            dialog = page.get_by_role("dialog").first
            taken = dialog.get_by_text("This slug is already taken").count() > 0
            submit = dialog.get_by_role(
                "button", name=re.compile(r"^Create profile$", re.I)).first
            record(taken and submit.count() > 0 and submit.is_disabled(),
                   "shareable: duplicate slug is rejected")
            cancel = dialog.get_by_role("button", name=re.compile(r"^Cancel$")).first
            if cancel.count():
                cancel.click()
                page.wait_for_timeout(500)

    # ---- edit visibility settings ----
    card = profile_card()
    record(card.count() > 0, "shareable: created profile card is listed")
    if card.count():
        card.get_by_role("button", name=re.compile(r"^Edit$")).first.click()
        dialog = page.get_by_role("dialog").first
        projects_box = dialog.locator("label").filter(
            has_text="Projects").locator("input[type='checkbox']")
        opened = wait_until(lambda: projects_box.count() > 0, 4000)
        record(bool(opened), "shareable: edit modal opens")
        if opened:
            projects_box.first.uncheck()
            unchecked = not projects_box.first.is_checked()
            with page.expect_response(
                lambda r: f"/api/profiles/{ctx.shareable_slug}" in r.url
                and r.request.method == "PUT"
            ) as resp_info:
                dialog.get_by_role("button", name=re.compile(r"^Update$")).first.click()
            response = resp_info.value
            payload = response.json() if response.ok else {}
            updated = wait_until(
                lambda: has_text(page, r"Profile updated successfully", timeout=300), 8000)
            goto(page, "/in/shareable-profiles", wait=1800)
            no_projects = profile_card().get_by_text("Projects", exact=True).count() == 0
            record(bool(unchecked and response.status == 200 and no_projects),
                   "shareable: edited visibility settings persist",
                   f"unchecked={unchecked} status={response.status} "
                   f"api_projects={payload.get('data', {}).get('show_projects')} "
                   f"badge_gone={no_projects} card={profile_card().inner_text()[:90]!r}")

    # ---- deactivate / reactivate ----
    card = profile_card()
    off = card.get_by_role("button", name=re.compile(r"^Off$")).first
    if off.count():
        with page.expect_response(
            lambda r: f"/api/profiles/{ctx.shareable_slug}" in r.url
            and r.request.method == "PUT"
        ) as resp_info:
            off.click()
        response = resp_info.value
        deactivated = wait_until(
            lambda: has_text(page, r"Profile deactivated", timeout=300), 6000)
        goto(page, f"/{ctx.shareable_slug}", wait=1800)
        hidden = has_text(page, r"Profile Not Found", timeout=3000)
        record(bool(response.status == 200 and hidden),
               "shareable: deactivated profile is hidden from its public link",
               f"status={response.status} hidden={hidden} "
               f"body={page_body(page)[:80]!r}")
        goto(page, "/in/shareable-profiles", wait=1800)
        on = profile_card().get_by_role("button", name=re.compile(r"^On$")).first
        if on.count():
            with page.expect_response(
                lambda r: f"/api/profiles/{ctx.shareable_slug}" in r.url
                and r.request.method == "PUT"
            ) as resp_info:
                on.click()
            response = resp_info.value
            reactivated = wait_until(
                lambda: has_text(page, r"Profile activated", timeout=300), 6000)
            goto(page, f"/{ctx.shareable_slug}", wait=1800)
            shown = ctx.name in page_body(page)
            record(bool(response.status == 200 and shown),
                   "shareable: reactivated profile is public again",
                   f"status={response.status} shown={shown}")
    else:
        record(None, "shareable: deactivated profile is hidden from its public link",
               "Off action was not available")

    # ---- delete ----
    goto(page, "/in/shareable-profiles", wait=1800)
    card = profile_card()
    delete = card.get_by_role("button", name=re.compile(r"^Delete$")).first
    if delete.count():
        page.once("dialog", lambda d: d.accept())
        delete.click()
        deleted = wait_until(
            lambda: profile_card().count() == 0 or has_text(
                page, r"Profile deleted", timeout=200), 8000)
        goto(page, f"/{ctx.shareable_slug}", wait=1800)
        gone = has_text(page, r"Profile Not Found", timeout=3000)
        record(bool(deleted and gone), "shareable: profile can be deleted")
