"""Company page job posting: create, review & publish, appears in the list."""

import re

from .common import BASE_URL, goto, has_text, page_body, record, visible, wait_until

FEATURE = "company job posts (create + publish)"


def _publish(page, title, description):
    result = {"form": False, "confirm": False, "listed": False}
    goto(page, "/page/posts?new=1", wait=1800)
    if not visible(page, "#job-title", 1500):
        new_btn = page.get_by_role("button", name=re.compile(r"new job post", re.I)).first
        if new_btn.count():
            new_btn.click()
            page.wait_for_timeout(800)
    if not visible(page, "#job-title", 4000):
        return result
    result["form"] = True
    page.fill("#job-title", title)
    page.fill("#job-description", description)
    category = page.locator("#job-category")
    if category.count() and category.locator("option").count() > 1:
        category.select_option(index=1)
    page.get_by_role("button", name=re.compile(r"review & publish", re.I)).first.click()
    page.wait_for_timeout(600)
    confirm = page.get_by_role("button", name=re.compile(r"^publish post$", re.I)).first
    if not confirm.count():
        return result
    result["confirm"] = True
    confirm.click()
    page.wait_for_timeout(4000)
    result["listed"] = page.get_by_text(title).count() > 0
    return result


def run(ctx):
    page = ctx.page

    # ---- create and publish the main post ----
    first = _publish(page, ctx.job_title, "Automated e2e role: build and test things.")
    record(first["form"], "job post: create form opens")
    record(first["confirm"], "job post: publish confirmation appears")
    record(first["listed"], "job post: published post appears in the list", ctx.job_title)
    if not first["listed"]:
        return

    goto(page, "/page/posts", wait=1800)
    record(page.get_by_text(ctx.job_title).count() > 0,
           "job post: published post persists after reload")

    # ---- detail page + edit ----
    page.get_by_text(ctx.job_title).first.click()
    page.wait_for_timeout(2000)
    on_detail = "/org/jobs/" in page.url
    record(on_detail, "job post: list row opens the post detail page", page.url)
    if on_detail:
        record(has_text(page, r"View applicants", timeout=3000),
               "job post: detail page shows the applicant action")
        edit = page.get_by_role("button", name=re.compile(r"^Edit$")).first
        record(edit.count() > 0, "job post: detail page has an Edit action")
        if edit.count():
            edit.click()
            opened = wait_until(
                lambda: has_text(page, r"Edit job post", timeout=200), 3000)
            record(bool(opened), "job post: edit form opens")
            if opened:
                updated_desc = f"Automated e2e role updated {ctx.run_tag}."
                page.locator("form textarea").first.fill(updated_desc)
                page.get_by_role(
                    "button", name=re.compile(r"^Save changes$")).first.click()
                saved = wait_until(
                    lambda: has_text(page, r"Job post updated", timeout=250), 8000)
                goto(page, page.url.replace(BASE_URL, ""), wait=1800)
                shown = has_text(page, re.escape(updated_desc), timeout=3000)
                record(bool(saved and shown), "job post: edits save and persist",
                       f"saved={bool(saved)} shown={shown}")

    # ---- candidate applies, application reaches the pipeline ----
    goto(page, "/feed", wait=2600)
    job_title = page.get_by_text(ctx.job_title).first
    found = wait_until(lambda: job_title.count() > 0, 10000)
    record(bool(found), "job post: published post is visible to candidates")
    if found:
        job_title.click()
        page.wait_for_timeout(2200)
        page.wait_for_timeout(2200)
        on_job = has_text(page, re.escape(ctx.job_title), timeout=3000)
        record(on_job, "job post: candidate job page shows the post", page.url)
        apply = page.get_by_role("button", name=re.compile(r"^MenteE Apply$")).first
        record(apply.count() > 0, "job post: candidate can apply from the job page")
        if apply.count():
            apply.click()
            submit = page.get_by_role(
                "button", name=re.compile(r"^Submit application$", re.I)).first
            if submit.count():
                submit.click()
            applied = wait_until(
                lambda: page.get_by_text("Applied", exact=True).count() > 0, 10000)
            record(bool(applied), "job post: candidate application completes")

            goto(page, "/page/pipeline", wait=2400)
            move = page.get_by_role(
                "button", name=f"Move {ctx.name} to Screening").first
            appeared = wait_until(lambda: move.count() > 0, 10000)
            record(bool(appeared), "pipeline: candidate appears in the Applied stage",
                   "" if appeared else page_body(page)[-180:].replace("\n", " "))
            if appeared:
                move.click()
                moved = wait_until(
                    lambda: has_text(page, r"Candidate moved to Screening", timeout=250)
                    or page.get_by_role(
                        "button", name=f"Move {ctx.name} to Interview").count() > 0,
                    8000,
                )
                record(bool(moved), "pipeline: candidate moves to Screening")
                goto(page, "/page/pipeline", wait=2400)
                persisted = page.get_by_role(
                    "button", name=f"Move {ctx.name} to Interview").count() > 0
                record(persisted, "pipeline: stage change persists after reload")

    # ---- deleting a post ----
    second = _publish(page, ctx.temp_job_title, "Temporary e2e post to delete.")
    record(second["listed"], "job post: a second post can be published")
    if second["listed"]:
        page.get_by_text(ctx.temp_job_title).first.click()
        page.wait_for_timeout(1800)
        dialog_seen = []

        def _accept(dialog):
            dialog_seen.append(dialog.message)
            dialog.accept()

        page.once("dialog", _accept)
        delete = page.get_by_role("button", name=re.compile(r"^Delete$")).first
        if delete.count():
            detail = ""
            try:
                with page.expect_response(
                    lambda r: re.search(r"/api/posts/\d+$", r.url)
                    and r.request.method == "DELETE",
                    timeout=15000,
                ) as resp_info:
                    delete.click()
                response = resp_info.value
                detail = (f"status={response.status} dialog={dialog_seen[:1]}")
            except Exception as err:
                detail = (f"dialog={dialog_seen[:1]} {type(err).__name__}: "
                          f"{str(err).splitlines()[0][:90]}")
            try:
                page.wait_for_url(re.compile(r"/org/jobs$"), timeout=10000)
                gone = wait_until(
                    lambda: page.get_by_text(ctx.temp_job_title).count() == 0, 8000)
            except Exception:
                gone = False
            record(bool(gone), "job post: post can be deleted",
                   f"{detail} url={page.url}")
