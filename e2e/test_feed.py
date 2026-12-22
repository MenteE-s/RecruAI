"""Feed: latest jobs, applying to a job, saving a job, and jobs page reflection."""

import re

from .common import goto, has_text, record, wait_until

FEATURE = "feed (job list, save, apply)"


def run(ctx):
    page = ctx.page

    goto(page, "/feed", wait=2500)
    record(has_text(page, r"Latest Jobs", timeout=5000),
           "feed: Latest Jobs section renders")

    # ---- filters: location + time, then clear ----
    location = page.locator("select").filter(
        has=page.locator("option", has_text="All locations")).first
    record(location.count() > 0, "feed: location filter exists")
    applied = 0
    if location.count() and location.locator("option").count() > 1:
        value = location.locator("option").nth(1).get_attribute("value")
        location.select_option(value=value)
        page.wait_for_timeout(400)
        applied += 1
    else:
        record(None, "feed: location filter applies and offers Clear filters",
               "no job locations in the database")
    time_filter = page.locator("select").filter(
        has=page.locator("option", has_text="Any time")).first
    if time_filter.count():
        time_filter.select_option("24h")
        page.wait_for_timeout(400)
        applied += 1
    clear = page.get_by_role(
        "button", name=re.compile(rf"Clear filters \({applied}\)")).first
    record(applied > 0 and clear.count() > 0,
           "feed: active filters are counted and can be cleared",
           f"applied={applied} clear={clear.count() > 0}")
    if clear.count():
        clear.click()
        page.wait_for_timeout(500)
        cleared = (location.input_value() == "" and time_filter.input_value() == ""
                   and page.get_by_role(
                       "button", name=re.compile(r"Clear filters \(\d+\)")).count() == 0)
        record(cleared, "feed: Clear filters resets every filter")

    apply_btn = page.get_by_role("button", name=re.compile(r"^Apply$")).first
    record(apply_btn.count() > 0, "feed: job cards show an Apply button")

    # ---- apply flow ----
    if apply_btn.count():
        apply_btn.click()
        confirm_heading = page.get_by_text("Apply for this role?", exact=False).first
        try:
            confirm_heading.wait_for(state="visible", timeout=4000)
            modal_open = True
        except Exception:
            modal_open = False
        record(modal_open, "feed: apply confirmation appears")
        if modal_open:
            yes = page.get_by_role("button", name=re.compile(r"Yes, apply", re.I)).first
            yes.click()
            applied = wait_until(
                lambda: page.get_by_role("button", name=re.compile(r"^Applied$")).count() > 0,
                8000,
            )
            record(bool(applied), "feed: apply completes and job shows as Applied")

        goto(page, "/in/jobs?tab=applied", wait=2200)
        record(not has_text(page, r"No applications yet", timeout=800) and
               has_text(page, r"Applied", timeout=1500),
               "feed: applied job appears in the Applied tab")

    # ---- save flow ----
    goto(page, "/feed", wait=2500)
    save_btn = page.get_by_role("button", name=re.compile(r"^Save$")).first
    record(save_btn.count() > 0, "feed: job cards show a Save button")
    if save_btn.count():
        save_btn.click()
        saved = wait_until(
            lambda: page.get_by_role("button", name=re.compile(r"^Saved$")).count() > 0,
            8000,
        )
        record(bool(saved), "feed: save completes and job shows as Saved")

        goto(page, "/in/jobs", wait=2200)
        record(not has_text(page, r"No saved jobs yet", timeout=800) and
               has_text(page, r"Saved", timeout=1500),
               "feed: saved job appears in the Saved tab")

    # ---- applying from the job details page ----
    detail_checked = False
    for index in range(4):
        goto(page, "/feed", wait=2200)
        details = page.get_by_role("button", name=re.compile(r"^Details"))
        if details.count() <= index:
            break
        details.nth(index).click()
        page.wait_for_timeout(1500)
        if "/in/jobs/" not in page.url:
            continue
        about = has_text(page, r"About the job", timeout=3000)
        if not detail_checked:
            record(about, "feed: Details opens the job page with its description")
            detail_checked = True
        apply = page.get_by_role("button", name=re.compile(r"^MenteE Apply$")).first
        if not apply.count():
            continue  # already applied to this one; try the next card
        apply.click()
        submit = page.get_by_role(
            "button", name=re.compile(r"^Submit application$", re.I)).first
        if submit.count():
            submit.click()
            done = wait_until(
                lambda: page.get_by_text("Applied", exact=True).count() > 0, 10000)
            record(bool(done), "feed: applying from the job page completes", page.url)
        break
    if not detail_checked:
        record(False, "feed: Details opens the job page with its description")
