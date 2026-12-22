"""Team management: invite by email, accept as a new user, revoke an invite."""

import re

from .common import fetch_outbox_field, goto, has_text, page_body, record, wait_until

FEATURE = "team management (invite, accept, revoke)"


def _invite(page, email):
    goto(page, "/page/team", wait=2200)
    invite = page.get_by_role("button", name=re.compile(r"^Invite$")).first
    if not invite.count():
        return False, "Invite button missing"
    invite.click()
    dialog = page.get_by_role("dialog").first
    opened = wait_until(
        lambda: dialog.locator("input[name='email']").count() > 0, 4000)
    if not opened:
        return False, "invite dialog did not open"
    dialog.locator("input[name='email']").fill(email)
    dialog.locator("select[name='role']").select_option("Interviewer")
    detail = ""
    try:
        with page.expect_response(
            lambda r: "/invite" in r.url and r.request.method == "POST",
            timeout=15000,
        ) as resp_info:
            dialog.get_by_role("button", name=re.compile(r"^Invite$")).first.click()
        response = resp_info.value
        detail = f"status={response.status}"
        if not response.ok:
            detail += f" body={response.text()[:100]}"
    except Exception as err:
        detail = f"{type(err).__name__}: {str(err).splitlines()[0][:100]}"
    sent = wait_until(lambda: has_text(page, re.escape(email), timeout=300), 10000)
    if not sent:
        error_note = page.locator(".text-red-700").first
        if error_note.count():
            detail += f" ui={error_note.inner_text()[:100]}"
    return bool(sent), detail


def run(ctx):
    page = ctx.page

    # ---- invite a new teammate ----
    invited, detail = _invite(page, ctx.teammate_email)
    record(invited, "team invite: invitation sends and is listed as pending",
           detail or ctx.teammate_email)

    token = fetch_outbox_field(ctx.teammate_email, kind="invitation", field="token")
    if token:
        record(True, "team invite: invitation token is readable from the outbox", token)
    else:
        record(None, "team invite: invitation token is readable from the outbox",
               "no invitation was sent")

    # ---- a fresh, signed-out browser checks the links ----
    context = ctx.browser.new_context(viewport={"width": 1440, "height": 900})
    guest = context.new_page()
    try:
        goto(guest, "/accept-invite?token=not-a-real-token", wait=1800)
        record(has_text(guest, r"Invitation unavailable", timeout=4000),
               "team invite: an invalid invitation link is rejected")

        if token:
            goto(guest, f"/accept-invite?token={token}", wait=2200)
            form_open = wait_until(
                lambda: guest.locator("#invite-name").count() > 0, 8000)
            heading = ctx.org_name in page_body(guest)
            record(bool(form_open and heading),
                   "team invite: accepting page shows the organisation and a setup form",
                   f"heading={heading}")
            if form_open:
                guest.fill("#invite-name", ctx.teammate_name)
                guest.fill("#invite-password", ctx.teammate_password)
                guest.fill("#invite-confirm", ctx.teammate_password)
                guest.get_by_role(
                    "button", name=re.compile(r"Accept invitation", re.I)).first.click()
                joined = wait_until(
                    lambda: "/org/" in guest.url and ctx.org_name in page_body(guest),
                    15000,
                )
                ctx.teammate_joined = bool(joined)
                record(ctx.teammate_joined,
                       "team invite: invited user accepts and lands on the company page",
                       guest.url)
    finally:
        context.close()

    # ---- the accepted teammate appears in the team list ----
    if ctx.teammate_joined:
        goto(page, "/page/team", wait=2400)
        listed = wait_until(
            lambda: has_text(page, re.escape(ctx.teammate_name), timeout=300), 8000)
        record(bool(listed), "team invite: accepted teammate appears in the team list",
               ctx.teammate_name)
    else:
        record(None, "team invite: accepted teammate appears in the team list",
               "invitation was not accepted")

    # ---- a second invitation can be revoked ----
    if invited and ctx.teammate_joined:
        second, second_detail = _invite(page, ctx.invitee2_email)
        record(second, "team invite: a second invitation is listed for the same team",
               second_detail)
        if second:
            page.once("dialog", lambda d: d.accept())
            revoke = page.get_by_role("button", name=re.compile(r"^Revoke$")).first
            if revoke.count():
                revoke.click()
                removed = wait_until(
                    lambda: not has_text(
                        page, re.escape(ctx.invitee2_email), timeout=200),
                    8000,
                )
                record(bool(removed), "team invite: pending invitation can be revoked")
