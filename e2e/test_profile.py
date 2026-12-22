"""Individual profile: pictures, personal info, about, experience, skills."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "profile (pictures + data entry)"


def _submit_last_form(page):
    page.locator("form button[type='submit']").last.click()


def run(ctx):
    page = ctx.page

    # ---- A) pictures: avatar + banner ----
    goto(page, "/in/profile", wait=1800)

    upload = page.locator("#profile-picture-upload")
    has_input = upload.count() > 0
    record(has_input, "profile: picture upload input exists")
    if has_input:
        upload.set_input_files(ctx.png_path())
        page.wait_for_timeout(4000)
        avatar = page.locator("img[alt='Profile']").first
        src = (avatar.get_attribute("src") or "") if avatar.count() else ""
        record(bool(src), "profile: picture uploads and renders",
               src or "no avatar image rendered")

    banner = page.locator("#banner-upload")
    has_banner = banner.count() > 0
    record(has_banner, "profile: banner upload input exists")
    if has_banner:
        banner.set_input_files(ctx.png_path())
        rendered = wait_until(
            lambda: page.locator("img[alt='Profile Banner']").count() > 0, 8000
        )
        record(bool(rendered), "profile: banner uploads and renders")

    # ---- B) personal information modal ----
    edit_btn = page.get_by_role("button", name=re.compile(r"edit profile", re.I)).first
    record(edit_btn.count() > 0, "profile: Edit Profile button exists")
    if edit_btn.count():
        edit_btn.click()
        opened = wait_until(
            lambda: page.locator("#personal-headline").count() > 0, 4000
        )
        record(bool(opened), "profile: personal information modal opens")
        if opened:
            page.fill("#personal-headline", ctx.headline)
            page.fill("#personal-location", ctx.location)
            page.fill("#personal-phone", ctx.phone)
            _submit_last_form(page)
            closed = wait_until(
                lambda: page.locator("#personal-headline").count() == 0, 8000
            )
            record(bool(closed), "profile: personal information saves and closes")
            record(has_text(page, re.escape(ctx.headline)),
                   "profile: updated headline appears on the page",
                   ctx.headline)

    # ---- C) about section ----
    about_section = page.locator("#section-about")
    if not about_section.count():
        record(False, "profile: about section is visible")
    else:
        about_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first.click()
        opened = wait_until(lambda: page.locator("#about-summary").count() > 0, 4000)
        record(bool(opened), "profile: about editor opens")
        if opened:
            page.fill("#about-summary", ctx.about_text)
            _submit_last_form(page)
            saved = wait_until(
                lambda: page.locator("#about-summary").count() == 0, 8000
            )
            shown = has_text(page, re.escape(ctx.about_text))
            record(bool(saved and shown), "profile: about text saves and renders",
                   f"closed={bool(saved)} shown={shown}")

    # ---- D) experience section ----
    exp_section = page.locator("#section-experience")
    if not exp_section.count():
        record(False, "profile: experience section is visible")
    else:
        exp_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first.click()
        opened = wait_until(lambda: page.locator("#item-title").count() > 0, 4000)
        record(bool(opened), "profile: add experience modal opens")
        if opened:
            page.fill("#item-title", ctx.experience_title)
            page.fill("#item-company", ctx.experience_company)
            _submit_last_form(page)
            closed = wait_until(
                lambda: page.locator("#item-title").count() == 0, 8000
            )
            shown = has_text(exp_section, re.escape(ctx.experience_title))
            record(bool(closed and shown), "profile: experience saves and renders",
                   f"closed={bool(closed)} shown={shown}")

    # ---- E) skills section ----
    skill_section = page.locator("#section-skills")
    if not skill_section.count():
        record(False, "profile: skills section is visible")
    else:
        skill_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first.click()
        opened = wait_until(lambda: page.locator("#item-name").count() > 0, 4000)
        record(bool(opened), "profile: add skill modal opens")
        if opened:
            page.fill("#item-name", ctx.skill_name)
            _submit_last_form(page)
            closed = wait_until(
                lambda: page.locator("#item-name").count() == 0, 8000
            )
            shown = has_text(skill_section, re.escape(ctx.skill_name))
            record(bool(closed and shown), "profile: skill saves and renders",
                   f"closed={bool(closed)} shown={shown}")

    # ---- E2) education: add, edit, delete ----
    edu_section = page.locator("#section-education")
    if not edu_section.count():
        record(False, "profile: education section is visible")
    else:
        edu_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first.click()
        opened = wait_until(lambda: page.locator("#item-degree").count() > 0, 4000)
        record(bool(opened), "profile: add education modal opens")
        if opened:
            page.fill("#item-degree", ctx.education_degree)
            page.fill("#item-school", ctx.education_school)
            page.fill("#item-field", "Computer Science")
            _submit_last_form(page)
            closed = wait_until(lambda: page.locator("#item-degree").count() == 0, 8000)
            shown = has_text(edu_section, re.escape(ctx.education_degree))
            record(bool(closed and shown), "profile: education saves and renders",
                   f"closed={bool(closed)} shown={shown}")

            if shown:
                entry = edu_section.get_by_text(ctx.education_degree, exact=False).first.locator(
                    "xpath=ancestor::div[contains(@class,'justify-between')][1]")
                edit = entry.locator("button").nth(0)
                edit.click()
                edit_open = wait_until(
                    lambda: page.locator("#item-degree").count() > 0, 4000)
                record(bool(edit_open), "profile: education edit modal opens prefilled",
                       page.input_value("#item-degree") if edit_open else "no modal")
                if edit_open:
                    page.fill("#item-degree", ctx.education_degree_updated)
                    _submit_last_form(page)
                    updated = wait_until(
                        lambda: has_text(edu_section, re.escape(ctx.education_degree_updated),
                                         timeout=200),
                        8000,
                    )
                    record(bool(updated), "profile: education edit saves and re-renders")

            # delete a second, throwaway education entry
            temp_degree = f"Temp Degree {ctx.run_tag}"
            edu_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first.click()
            if wait_until(lambda: page.locator("#item-degree").count() > 0, 4000):
                page.fill("#item-degree", temp_degree)
                page.fill("#item-school", "Temp School")
                _submit_last_form(page)
                temp_shown = wait_until(
                    lambda: has_text(edu_section, re.escape(temp_degree), timeout=200), 8000)
                record(bool(temp_shown), "profile: second education entry added")
                if temp_shown:
                    entry = edu_section.get_by_text(temp_degree, exact=False).first.locator(
                        "xpath=ancestor::div[contains(@class,'justify-between')][1]")
                    entry.locator("button").nth(1).click()
                    dialog = page.get_by_role("dialog").first
                    confirm = wait_until(
                        lambda: dialog.get_by_role(
                            "button", name=re.compile(r"^Delete$", re.I)).count() > 0,
                        4000,
                    )
                    record(bool(confirm), "profile: delete confirmation opens")
                    if confirm:
                        dialog.get_by_role(
                            "button", name=re.compile(r"^Delete$", re.I)).first.click()
                        removed = wait_until(
                            lambda: not has_text(edu_section, re.escape(temp_degree),
                                                 timeout=150),
                            8000,
                        )
                        record(bool(removed), "profile: education entry deletes")

    # ---- E3) projects section (collapsed by default) ----
    project_toggle = page.locator("#section-projects button").first
    if project_toggle.count():
        project_toggle.click()
        page.wait_for_timeout(500)
    project_section = page.locator("#section-projects")
    add_project = project_section.get_by_role("button", name=re.compile(r"^Add$", re.I)).first
    record(add_project.count() > 0, "profile: projects section can be expanded")
    if add_project.count():
        add_project.click()
        opened = wait_until(lambda: page.locator("#item-name").count() > 0, 4000)
        record(bool(opened), "profile: add project modal opens")
        if opened:
            page.fill("#item-name", ctx.project_name)
            page.fill("#item-description", "An automated e2e project entry")
            page.fill("#item-url", "https://example.test/e2e-project")
            _submit_last_form(page)
            closed = wait_until(lambda: page.locator("#item-name").count() == 0, 8000)
            shown = has_text(project_section, re.escape(ctx.project_name))
            record(bool(closed and shown), "profile: project saves and renders",
                   f"closed={bool(closed)} shown={shown}")

    # ---- F) reload: everything persisted ----
    goto(page, "/in/profile", wait=2000)
    projects = page.locator("#section-projects")
    add_project = projects.get_by_role("button", name=re.compile(r"^Add$", re.I))
    if projects.count() and add_project.count() == 0:
        # Projects is collapsed by default on a fresh load; open it so its
        # content is actually in the DOM for the persistence check.
        projects.locator("button").first.click()
        page.wait_for_timeout(600)
    body = page_body(page)
    expected = {
        "headline": ctx.headline,
        "about": ctx.about_text,
        "experience": ctx.experience_title,
        "skill": ctx.skill_name,
        "education": ctx.education_degree_updated,
        "project": ctx.project_name,
    }
    missing = [key for key, needle in expected.items() if needle not in body]
    record(not missing, "profile: all profile data persists after reload",
           f"missing={missing}")
