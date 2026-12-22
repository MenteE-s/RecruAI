"""Job discovery: saved/applied tabs, filtering, job detail page, job alerts."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "jobs (discovery, saved/applied, detail, alerts)"


def run(ctx):
    page = ctx.page

    goto(page, "/in/jobs", wait=2200)
    body = page_body(page)
    record(bool(re.search(r"Saved\s*\(\d+\)", body)) and bool(re.search(r"Applied\s*\(\d+\)", body)),
           "jobs: Saved and Applied tabs render with counts")

    # ---- filter box ----
    filter_input = page.locator("input[placeholder^='Filter by title']").first
    record(filter_input.count() > 0, "jobs: filter input exists")
    if filter_input.count():
        filter_input.fill("zzzz-no-such-job-123")
        page.wait_for_timeout(700)
        no_match = has_text(page, r"No matches", timeout=1500)
        filter_input.fill("")
        page.wait_for_timeout(700)
        record(no_match, "jobs: filtering by an unknown term shows No matches")
        record(page.locator("a[href^='/in/jobs/']").count() > 0,
               "jobs: clearing the filter restores the list")

    # ---- switch to Applied tab ----
    applied_tab = page.get_by_role("button", name=re.compile(r"Applied\s*\(\d+\)")).first
    if applied_tab.count():
        applied_tab.click()
        page.wait_for_timeout(1200)
        record("tab=applied" in page.url, "jobs: Applied tab switches the view",
               page.url)
        record(not has_text(page, r"No applications yet", timeout=800),
               "jobs: applied list is populated after applying")
    else:
        record(False, "jobs: Applied tab button found")

    # ---- switch back to Saved, open a job detail ----
    saved_tab = page.get_by_role("button", name=re.compile(r"Saved\s*\(\d+\)")).first
    if saved_tab.count():
        saved_tab.click()
        page.wait_for_timeout(1200)
    link = page.locator("a[href^='/in/jobs/']").first
    record(link.count() > 0, "jobs: saved job links to its detail page")
    if link.count():
        href = link.get_attribute("href") or ""
        link.click()
        page.wait_for_timeout(2000)
        detail_body = page_body(page)
        ok = href in page.url and len(detail_body.strip()) > 100 and "Job not found" not in detail_body
        record(ok, "jobs: job detail page opens", page.url)
        record(has_text(page, r"About the job", timeout=3000),
               "jobs: detail page shows the job description")

        toggle = page.get_by_role("button", name=re.compile(r"^(Saved|Save)$")).first
        record(toggle.count() > 0, "jobs: detail page has a save toggle")
        if toggle.count() and re.match(r"^Saved$", toggle.inner_text().strip(), re.I):
            toggle.click()
            unsaved = wait_until(
                lambda: page.get_by_role(
                    "button", name=re.compile(r"^Save$")).count() > 0, 8000)
            record(bool(unsaved), "jobs: unsaving from the detail page works")
            if unsaved:
                goto(page, "/in/jobs", wait=2200)
                saved_tab = page.get_by_role(
                    "button", name=re.compile(r"Saved\s*\(\d+\)")).first
                if saved_tab.count():
                    saved_tab.click()
                    page.wait_for_timeout(1000)
                gone = page.locator(f"a[href='{href}']").count() == 0
                record(gone, "jobs: unsaved job disappears from the Saved tab")

    # ---- job alerts ----
    goto(page, "/in/jobs/alerts", wait=1800)
    alerts_body = page_body(page)
    record("Job alert settings" in alerts_body and "Active alerts" in alerts_body,
           "jobs: job alerts page renders")
