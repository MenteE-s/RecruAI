"""Company page AI agents: create, edit and delete a hiring AI agent."""

import re

from .common import goto, has_text, page_body, record, safe_print, wait_until

FEATURE = "company AI agents (create, edit, delete)"


def run(ctx):
    page = ctx.page

    goto(page, "/page/agents", wait=2000)
    record(has_text(page, r"AI agents", timeout=4000),
           "org agents: AI agents page renders")

    new_btn = page.get_by_role("button", name=re.compile(r"New AI agent", re.I)).first
    record(new_btn.count() > 0, "org agents: New AI agent button exists")
    if not new_btn.count():
        return
    new_btn.click()

    name_input = page.locator("input[placeholder^='e.g. Senior Software']").first
    opened = wait_until(lambda: name_input.count() > 0, 4000)
    record(bool(opened), "org agents: create agent form opens")
    if not opened:
        return

    name_input.fill(ctx.org_agent_name)
    select = page.locator("form select").first
    if select.count() and select.locator("option").count() > 1:
        select.select_option(index=1)
    desc = page.locator("textarea[placeholder^='Brief description']").first
    if desc.count():
        desc.fill("Automated e2e hiring agent.")
    prompt = page.locator("textarea[placeholder^='Optional instructions']").first
    if prompt.count():
        prompt.fill("Ask concise behavioural questions.")
    rules = page.locator("textarea[placeholder^='e.g. Focus on React']").first
    if rules.count():
        rules.fill("Keep it friendly.")

    submit = page.get_by_role("button", name=re.compile(r"^Create agent$", re.I)).first
    record(submit.count() > 0, "org agents: create agent submit button exists")
    if submit.count():
        submit.click()
        listed = wait_until(
            lambda: page.get_by_text(ctx.org_agent_name).count() > 0, 8000
        )
        record(bool(listed), "org agents: AI agent creates and appears in list",
               ctx.org_agent_name)
        if not listed:
            safe_print("    body: " + page_body(page)[:200].replace("\n", " "))
            return

        # ---- edit ----
        edit = page.get_by_role("button", name=re.compile(r"^Edit$")).first
        record(edit.count() > 0, "org agents: agent card has an Edit action")
        if edit.count():
            edit.click()
            prefilled = wait_until(
                lambda: page.locator(
                    "input[placeholder^='e.g. Senior Software']").count() > 0
                and page.locator(
                    "input[placeholder^='e.g. Senior Software']").first.input_value()
                == ctx.org_agent_name,
                4000,
            )
            record(bool(prefilled), "org agents: edit form opens prefilled")
            if prefilled:
                updated_desc = f"Updated e2e hiring agent {ctx.run_tag}."
                desc = page.locator("textarea[placeholder^='Brief description']").first
                if desc.count():
                    desc.fill(updated_desc)
                page.get_by_role(
                    "button", name=re.compile(r"^Update agent$", re.I)).first.click()
                updated = wait_until(
                    lambda: has_text(page, r"AI agent updated successfully", timeout=250),
                    8000,
                )
                record(bool(updated), "org agents: AI agent edits save")

        # ---- delete ----
        page.once("dialog", lambda d: d.accept())
        delete = page.get_by_role("button", name=re.compile(r"^Delete$")).first
        record(delete.count() > 0, "org agents: agent card has a Delete action")
        if delete.count():
            delete.click()
            removed = wait_until(
                lambda: not has_text(page, re.escape(ctx.org_agent_name), timeout=200),
                8000,
            )
            record(bool(removed), "org agents: AI agent deletes")
