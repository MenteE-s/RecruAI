"""Global search: people, companies, job posts, tabs and filters."""

import re
from urllib.parse import quote

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "global search (people, companies, jobs, filters)"


def _search(page, term):
    goto(page, f"/search?q={quote(term)}", wait=2200)


def _links(page, text):
    return page.get_by_role("link").filter(has_text=re.compile(re.escape(text), re.I))


def run(ctx):
    page = ctx.page

    # ---- people: the teammate created by the team module is discoverable ----
    if ctx.teammate_joined:
        _search(page, ctx.teammate_name)
        person = _links(page, ctx.teammate_name).first
        found_person = wait_until(lambda: person.count() > 0, 5000)
        record(bool(found_person), "search: a person is found by name", ctx.teammate_name)
    else:
        record(None, "search: a person is found by name",
               "no teammate was created (team invitation flow failed)")

    # ---- companies ----
    _search(page, ctx.org_name)
    company = _links(page, ctx.org_name).first
    found_company = wait_until(lambda: company.count() > 0, 5000)
    record(bool(found_company), "search: a company is found by name", ctx.org_name)
    tabs = [page.get_by_role("button", name=re.compile(rf"^{label}\b")).count() > 0
            for label in ("All", "People", "Companies", "Job posts")]
    record(all(tabs), "search: result-type tabs render")

    # ---- job posts + tab filtering ----
    _search(page, ctx.job_title)
    job = _links(page, ctx.job_title).first
    found_job = wait_until(lambda: job.count() > 0, 5000)
    record(bool(found_job), "search: a job post is found by title", ctx.job_title)
    if found_job:
        people_tab = page.get_by_role("button", name=re.compile(r"^People\b")).first
        if people_tab.count():
            people_tab.click()
            page.wait_for_timeout(500)
            hidden = _links(page, ctx.job_title).count() == 0
            record(hidden, "search: the People tab hides job results")
        jobs_tab = page.get_by_role("button", name=re.compile(r"^Job posts\b")).first
        if jobs_tab.count():
            jobs_tab.click()
            page.wait_for_timeout(500)
            record(_links(page, ctx.job_title).count() > 0,
                   "search: the Job posts tab shows job results")

        # ---- location filter lives in the URL and can be cleared ----
        location = page.get_by_label("Filter by location").first
        record(location.count() > 0, "search: location filter exists")
        if location.count():
            location.fill("zzzz-no-such-place")
            try:
                # wait_for_url pumps events; page.url polled from a sleep loop
                # would stay stale during client-side navigation.
                page.wait_for_url(re.compile(r"location="), timeout=6000)
                narrowed = True
            except Exception:
                narrowed = False
            record(bool(narrowed), "search: location filter updates the URL", page.url)
            empty = has_text(
                page, r"No people, companies, or job posts matched", timeout=4000)
            record(empty, "search: an impossible location returns no results")
            clear = page.get_by_role("button", name=re.compile(r"Clear all", re.I)).first
            if clear.count():
                clear.click()
                restored = wait_until(
                    lambda: _links(page, ctx.job_title).count() > 0, 5000)
                record(bool(restored), "search: Clear all restores the results")

        # ---- a job result links to the real job page ----
        job = _links(page, ctx.job_title).first
        if job.count():
            job.click()
            page.wait_for_timeout(1800)
            record("/in/jobs/" in page.url and "Job not found" not in page_body(page),
                   "search: a job result opens the job page", page.url)
