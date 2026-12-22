"""Company page interviews: schedule an interview with a searched candidate."""

import re
from datetime import datetime, timedelta

from .common import (goto, has_text, page_body, record, safe_print, visible,
                     wait_until)

FEATURE = "company interviews (schedule, candidate view, cancel)"


def run(ctx):
    page = ctx.page

    goto(page, "/page/interviews", wait=2000)
    sched_btn = page.get_by_role("button", name=re.compile(r"schedule interview", re.I)).first
    record(sched_btn.count() > 0, "interviews: schedule button exists")
    if not sched_btn.count():
        return

    sched_btn.click()
    page.wait_for_timeout(800)
    modal_open = visible(page, "#interview-title", 3000)
    record(modal_open, "interviews: schedule modal opens")
    if not modal_open:
        return

    page.fill("#interview-title", ctx.interview_title)
    page.fill("#interview-description", "Automated e2e interview")
    # Search by the full unique name so the result is this run's account and
    # not another E2E user left over from an earlier run.
    search_name = ctx.name
    page.fill("#interview-candidate", search_name)
    page.wait_for_timeout(1800)
    pick = page.locator("div.absolute button").filter(
        has_text=re.compile(re.escape(search_name), re.I)
    ).first
    picked = pick.count() > 0
    record(picked, "interviews: candidate search returns our account")
    if picked:
        pick.click()
        page.wait_for_timeout(500)
        record(page.get_by_text(ctx.name).count() > 0,
               "interviews: searched candidate is selected")

    when = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT10:00")
    page.fill("#interview-scheduled", when)
    page.locator("form button[type='submit']").last.click()
    page.wait_for_timeout(4000)
    modal_closed = page.locator("#interview-title").count() == 0
    row_visible = page.get_by_text(ctx.interview_title).count() > 0
    record(modal_closed and row_visible, "interviews: interview is scheduled",
           f"modal_closed={modal_closed} row_visible={row_visible}")
    if not row_visible:
        safe_print("    body: " + page_body(page)[:200].replace("\n", " "))
        return

    # ---- candidate side: Upcoming list ----
    goto(page, "/in/interviews/upcoming", wait=2200)
    record(has_text(page, re.escape(ctx.interview_title), timeout=5000),
           "interviews: candidate sees the scheduled interview under Upcoming")
    filter_input = page.locator("input[placeholder^='Filter by title']").first
    if filter_input.count():
        filter_input.fill(ctx.interview_title)
        page.wait_for_timeout(600)
        record(has_text(page, re.escape(ctx.interview_title), timeout=2000),
               "interviews: Upcoming filter finds the interview")

    # ---- notification for the candidate ----
    goto(page, "/notifications", wait=2200)
    notified = has_text(page, re.escape(ctx.interview_title), timeout=5000)
    record(notified, "notifications: scheduling creates a candidate notification")
    mark_all = page.get_by_role(
        "button", name=re.compile(r"mark all read", re.I)).first
    if mark_all.count():
        mark_all.click()
        cleared = wait_until(
            lambda: page.get_by_role(
                "button", name=re.compile(r"mark all read", re.I)).count() == 0,
            6000,
        )
        record(bool(cleared), "notifications: mark all read clears the unread actions")
    else:
        record(None, "notifications: mark all read clears the unread actions",
               "no unread notifications")

    # ---- org cancels the interview ----
    goto(page, "/page/interviews", wait=2400)
    cancel = page.get_by_role("button", name=re.compile(r"^Cancel$", re.I)).first
    record(cancel.count() > 0, "interviews: scheduled interview offers a Cancel action")
    if cancel.count():
        cancel.click()
        page.wait_for_timeout(700)
        confirm = page.get_by_role(
            "button", name=re.compile(r"Yes, Cancel Interview", re.I)).first
        record(confirm.count() > 0, "interviews: cancellation asks for confirmation")
        if confirm.count():
            try:
                with page.expect_response(
                    lambda r: "/api/interviews/" in r.url and r.request.method == "PUT",
                    timeout=15000,
                ) as resp_info:
                    confirm.click()
                response = resp_info.value
                status = response.status
            except Exception as err:
                status = f"{type(err).__name__}"
            page.wait_for_timeout(1200)
            record(status == 200, "interviews: org can cancel the interview",
                   f"status={status}")
            goto(page, "/in/interviews/upcoming", wait=2000)
            gone = not has_text(page, re.escape(ctx.interview_title), timeout=1500)
            record(gone, "interviews: cancelled interview leaves the candidate Upcoming list")
