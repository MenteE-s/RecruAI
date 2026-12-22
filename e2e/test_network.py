"""Individual supporting pages: network, analytics, interviews, notifications, practice."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "network / analytics / interviews / notifications / practice"


def _followed_count(page):
    match = re.search(r"(\d+)\s+compan", page_body(page))
    return int(match.group(1)) if match else 0


def run(ctx):
    page = ctx.page

    # ---- network ----
    goto(page, "/in/network", wait=2200)
    body = page_body(page)
    record("My Network" in body, "network: page heading renders")
    record(
        "Companies you follow" in body
        and ("No companies yet" in body or "New from your network" in body),
        "network: followed-companies section renders",
        body[:120].replace("\n", " "),
    )
    record("Discover companies" in body, "network: discover companies section renders")

    follow = page.get_by_role("button", name=re.compile(r"^Follow$")).first
    record(follow.count() > 0, "network: discover companies offers a Follow action")
    if follow.count():
        before = _followed_count(page)
        follow.click()
        followed = wait_until(lambda: _followed_count(page) > before, 6000)
        record(bool(followed), "network: following a company adds it to your network",
               f"{before} -> {_followed_count(page)} followed")
        goto(page, "/in/network", wait=2200)
        unfollow = page.get_by_role("button", name=re.compile(r"^Following$")).first
        record(unfollow.count() > 0, "network: followed company shows a Following button")
        if unfollow.count():
            unfollow.click()
            removed = wait_until(lambda: _followed_count(page) == before, 6000)
            record(bool(removed), "network: unfollowing a company removes it again")

    # ---- analytics ----
    goto(page, "/in/analytics", wait=1800)
    record(has_text(page, r"Interview performance analytics", timeout=3000),
           "analytics: interview analytics page renders")

    # ---- interviews ----
    goto(page, "/in/interviews", wait=1800)
    body = page_body(page)
    record("Interviews" in body and "/signin" not in page.url,
           "interviews: individual interviews page renders")

    # ---- notifications ----
    goto(page, "/notifications", wait=1800)
    body = page_body(page)
    record("/notifications" in page.url and len(body.strip()) > 60,
           "notifications: page renders")

    # ---- practice interview dashboard ----
    goto(page, "/in/practice", wait=1800)
    record(has_text(page, r"Practice interview", timeout=3000) and
           has_text(page, r"Session setup", timeout=3000),
           "practice: practice interview page renders")

    title = page.locator("input[placeholder^='e.g. Frontend interview']").first
    record(title.count() > 0, "practice: session title field exists")
    if title.count():
        title.fill(ctx.practice_title)
        start = page.get_by_role("button", name=re.compile(r"Start practice", re.I)).first
        record(start.count() > 0, "practice: start practice button exists")
        if start.count():
            start.click()
            try:
                # wait_for_url pumps Playwright events; polling page.url from a
                # plain Python loop would keep seeing the pre-navigation URL.
                page.wait_for_url(re.compile(r"/in/practice/\d+"), timeout=60000)
                opened = True
            except Exception:
                opened = False
            detail = ""
            if not opened:
                error_note = page.locator("span.text-red-700").first
                detail = (error_note.inner_text() if error_note.count()
                          else page_body(page)[-160:].replace("\n", " "))
            record(bool(opened), "practice: starting a session opens the practice room",
                   f"url={page.url} {detail}".strip())
            if opened:
                loaded = wait_until(
                    lambda: not has_text(page, r"Loading practice session", timeout=250)
                    and not has_text(page, r"Could not load", timeout=250)
                    and len(page_body(page).strip()) > 100, 60000)
                record(bool(loaded), "practice: practice room loads the session")
