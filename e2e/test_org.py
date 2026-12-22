"""Company page: creation wizard, page overview tour, profile editor, visibility, public page."""

import re

from .common import goto, has_text, page_body, record, wait_until, visible

FEATURE = "company page (create, profile, visibility, tour)"

ORG_PAGES = [
    ("overview", "/page"),
    ("page profile", "/page/profile"),
    ("visibility", "/page/visibility"),
    ("job posts", "/page/posts"),
    ("candidates", "/page/candidates"),
    ("interviews", "/page/interviews"),
    ("pipeline", "/page/pipeline"),
    ("analytics", "/page/analytics"),
    ("ai agents", "/page/agents"),
    ("team", "/page/team"),
    ("billing", "/page/billing"),
    ("settings", "/page/settings"),
]


def run(ctx):
    page = ctx.page

    # ---- A) creation wizard ----
    goto(page, "/page/create", wait=1500)
    wizard_open = page.locator("#page-name").count() > 0
    record(wizard_open, "page create: wizard opens")
    if wizard_open:
        page.fill("#page-name", ctx.org_name)
        industry = page.locator("#page-industry")
        if industry.count() and industry.locator("option").count() > 1:
            industry.select_option(index=1)
        page.fill("#page-website", "https://e2e.example.test")
        page.fill("#page-desc", ctx.org_desc)
        page.get_by_role("button", name=re.compile(r"^continue$", re.I)).first.click()
        page.wait_for_timeout(700)
        if page.locator("#page-contact-name").count():
            page.fill("#page-contact-name", ctx.name)
            page.fill("#page-contact-email", ctx.email)
        page.get_by_role("button", name=re.compile(r"^continue$", re.I)).first.click()
        page.wait_for_timeout(700)
        # Step 3 (employees / founded / location) is optional - next.
        page.get_by_role("button", name=re.compile(r"^continue$", re.I)).first.click()
        page.wait_for_timeout(700)
        page.get_by_role("button", name=re.compile(r"create page", re.I)).first.click()
        page.wait_for_timeout(5000)
        created = page.get_by_role(
            "button", name=re.compile(r"post your first job|view page", re.I)
        ).count() > 0
        record(created, "page create: organisation page created",
               page_body(page)[:150].replace("\n", " "))

    # ---- B) every company page opens ----
    for name, path in ORG_PAGES:
        _, body = goto(page, path, wait=1600)
        ok = "/signin" not in page.url and "/page/create" not in page.url and len(body.strip()) > 60
        record(ok, f"page tour: {name} opens ({path})", f"ended at {page.url}")

    # ---- C) edit the page profile ----
    goto(page, "/page/profile", wait=1800)
    name_input = page.locator("#pp-name").first
    record(name_input.count() > 0 and name_input.input_value() == ctx.org_name,
           "page profile: organisation name is loaded", ctx.org_name)
    slug_input = page.locator("#pp-slug").first
    if slug_input.count():
        ctx.org_slug = (slug_input.input_value() or "").strip()
    desc_input = page.locator("#pp-desc").first
    desc_value = f"{ctx.org_desc} updated"
    if desc_input.count():
        desc_input.fill(desc_value)
        location = page.locator("#pp-location").first
        if location.count():
            location.fill(ctx.location)
        page.get_by_role("button", name=re.compile(r"Save changes", re.I)).first.click()
        saved = wait_until(
            lambda: has_text(page, r"Page profile saved", timeout=300), 8000
        )
        record(bool(saved), "page profile: changes save with confirmation")
        goto(page, "/page/profile", wait=1800)
        reloaded = (page.locator("#pp-desc").first.input_value() or "") if page.locator("#pp-desc").count() else ""
        record(reloaded == desc_value, "page profile: changes persist after reload")
    else:
        record(False, "page profile: description field exists")

    # ---- C2) logo and cover image uploads ----
    file_inputs = page.locator("input[type='file']")
    record(file_inputs.count() >= 2, "page profile: logo and cover upload inputs exist",
           f"{file_inputs.count()} file inputs")
    if file_inputs.count() >= 2:
        file_inputs.nth(0).set_input_files(ctx.png_path())
        logo = wait_until(
            lambda: has_text(page, r"Logo updated", timeout=250) or
            page.get_by_role("button", name=re.compile(r"^Replace$", re.I)).count() > 0,
            12000,
        )
        record(bool(logo), "page profile: logo uploads")
        page.wait_for_timeout(500)
        page.locator("input[type='file']").nth(1).set_input_files(ctx.png_path())
        cover = wait_until(
            lambda: has_text(page, r"Cover updated", timeout=250) or
            page.get_by_role("button", name=re.compile(r"^Replace cover$", re.I)).count() > 0,
            12000,
        )
        record(bool(cover), "page profile: cover image uploads")
        goto(page, "/page/profile", wait=2000)
        persisted_logo = page.get_by_role(
            "button", name=re.compile(r"^Replace$", re.I)).count() > 0
        persisted_cover = page.get_by_role(
            "button", name=re.compile(r"^Replace cover$", re.I)).count() > 0
        record(persisted_logo and persisted_cover,
               "page profile: uploaded images persist after reload",
               f"logo={persisted_logo} cover={persisted_cover}")

    # ---- D) visibility toggles ----
    goto(page, "/page/visibility", wait=1800)
    switches = page.get_by_role("switch")
    record(switches.count() >= 3, "page visibility: visibility switches render",
           f"found {switches.count()}")
    if switches.count() >= 2:
        toggle = switches.nth(1)
        before = toggle.get_attribute("aria-checked")
        toggle.click()
        changed = wait_until(
            lambda: toggle.get_attribute("aria-checked") != before, 5000
        )
        record(bool(changed), "page visibility: toggle flips and saves",
               f"{before} -> {toggle.get_attribute('aria-checked')}")
        # restore the original value so the page keeps accepting applications
        toggle.click()
        wait_until(lambda: toggle.get_attribute("aria-checked") == before, 5000)

    # ---- E) public company page ----
    if ctx.org_slug:
        goto(page, f"/org/{ctx.org_slug}", wait=2200)
        body = page_body(page)
        ok = ctx.org_name in body and not re.search(r"not found|404", body[:300], re.I)
        record(ok, "page: public company page renders",
               f"url={page.url}")
    else:
        record(False, "page: slug was captured from the profile editor")
