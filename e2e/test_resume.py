"""Resume builder: CV score, save version, export PDF."""

import os
import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "resume builder (score, versions, PDF export)"


def run(ctx):
    page = ctx.page

    goto(page, "/in/resume/builder", wait=2000)
    record(has_text(page, r"Resume builder", timeout=4000),
           "resume: resume builder page opens")

    # ---- deterministic CV score ----
    score_btn = page.get_by_role("button", name=re.compile(r"Score my resume", re.I)).first
    record(score_btn.count() > 0, "resume: CV score button exists")
    if score_btn.count():
        score_btn.click()
        scored = has_text(page, r"/ 100", timeout=10000)
        record(scored, "resume: CV score computes and renders a score")

    # ---- upload a CV PDF and analyze it ----
    cv_input = page.locator("#cv-score-file")
    record(cv_input.count() > 0, "resume: CV upload input exists")
    if cv_input.count():
        cv_input.set_input_files(ctx.pdf_path())
        analyze = page.get_by_role("button", name=re.compile(r"^Analyze$", re.I)).first
        record(analyze.count() > 0 and analyze.is_enabled(),
               "resume: Analyze is enabled once a PDF is chosen")
        if analyze.count() and analyze.is_enabled():
            try:
                with page.expect_response(
                    lambda r: "/api/cv/analyze" in r.url and r.request.method == "POST",
                    timeout=20000,
                ) as resp_info:
                    analyze.click()
                response = resp_info.value
                data = response.json() if response.ok else {}
                ok = (response.status == 200
                      and data.get("extracted_chars", 0) > 0
                      and "overall_score" in data)
                record(ok, "resume: uploaded CV is parsed and scored",
                       f"status={response.status} chars={data.get('extracted_chars')} "
                       f"score={data.get('overall_score')}")
            except Exception as err:
                record(False, "resume: uploaded CV is parsed and scored",
                       str(err).split("\n")[0][:120])

    # ---- preview PDF (builds the same document without downloading) ----
    preview = page.get_by_role("button", name=re.compile(r"^Preview$", re.I)).first
    record(preview.count() > 0, "resume: preview PDF button exists")
    if preview.count():
        try:
            with page.expect_response(
                lambda r: "/api/resume/export" in r.url and r.request.method == "POST",
                timeout=20000,
            ) as resp_info:
                preview.click()
            response = resp_info.value
            record(response.status == 200,
                   "resume: preview PDF request succeeds",
                   f"status={response.status}")
        except Exception as err:
            record(False, "resume: preview PDF request succeeds",
                   str(err).split("\n")[0][:120])

    # ---- save version (snapshot) ----
    save_btn = page.get_by_role("button", name=re.compile(r"Save version", re.I)).first
    record(save_btn.count() > 0, "resume: save version button exists")
    if save_btn.count():
        save_btn.click()
        saved = wait_until(
            lambda: has_text(page, r"Version saved", timeout=250) or
            not has_text(page, r"No saved versions yet", timeout=250),
            8000,
        )
        record(bool(saved), "resume: version snapshot saves and lists")

    # ---- export and delete one saved version ----
    export_version = page.locator("button[aria-label^='Export ']").first
    record(export_version.count() > 0, "resume: saved version has an export action")
    if export_version.count():
        label = export_version.get_attribute("aria-label") or ""
        try:
            with page.expect_download(timeout=20000) as dl_info:
                export_version.click()
            download = dl_info.value
            path = download.path()
            size = os.path.getsize(path) if path else 0
            record(download.suggested_filename.endswith(".pdf") and size > 100,
                   "resume: saved version exports a PDF",
                   f"{label}: {download.suggested_filename} ({size} bytes)")
        except Exception as err:
            record(False, "resume: saved version exports a PDF",
                   str(err).split("\n")[0][:120])

    delete_version = page.locator("button[aria-label^='Delete ']").first
    if delete_version.count():
        before = page.locator("button[aria-label^='Delete ']").count()
        delete_version.click()
        removed = wait_until(
            lambda: page.locator("button[aria-label^='Delete ']").count() < before, 8000)
        record(bool(removed), "resume: saved version can be deleted")

    # ---- export PDF (download) ----
    export_btn = page.get_by_role("button", name=re.compile(r"Export PDF", re.I)).first
    record(export_btn.count() > 0, "resume: export PDF button exists")
    if export_btn.count():
        try:
            with page.expect_download(timeout=20000) as dl_info:
                export_btn.click()
            download = dl_info.value
            name = download.suggested_filename
            path = download.path()
            size = os.path.getsize(path) if path else 0
            record(name.endswith(".pdf") and size > 1000,
                   "resume: PDF export downloads a non-empty file",
                   f"{name} ({size} bytes)")
        except Exception as err:
            record(False, "resume: PDF export downloads a non-empty file",
                   str(err).split("\n")[0][:120])
