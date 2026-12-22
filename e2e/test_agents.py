"""Individual practice AI agents: create an agent and start a practice session."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "practice AI agents (create + start session)"


def run(ctx):
    page = ctx.page

    goto(page, "/in/ai-agents", wait=2000)
    record(has_text(page, r"My practice AI agents", timeout=4000),
           "agents: practice agents page renders")
    record(has_text(page, r"Create practice agent", timeout=3000),
           "agents: create agent form renders")

    name_input = page.locator("input[placeholder^='e.g. Frontend Mentor']").first
    industry_input = page.locator("input[placeholder^='e.g. Software']").first
    desc_input = page.locator("textarea[placeholder^='What kind of interviewer']").first
    rules_input = page.locator("textarea[placeholder^='e.g. Be encouraging']").first
    submit = page.get_by_role("button", name=re.compile(r"Create practice agent", re.I)).first

    record(name_input.count() > 0 and submit.count() > 0,
           "agents: create agent fields exist")
    if name_input.count() and submit.count():
        name_input.fill(ctx.practice_agent_name)
        if industry_input.count():
            industry_input.fill("Software")
        if desc_input.count():
            desc_input.fill("E2E practice interviewer for automated checks.")
        if rules_input.count():
            rules_input.fill("Keep questions short and clear.")
        submit.click()
        listed = wait_until(
            lambda: page.get_by_text(ctx.practice_agent_name).count() > 0, 8000
        )
        record(bool(listed), "agents: practice agent creates and appears in list",
               ctx.practice_agent_name)
        start = page.get_by_role("button", name=re.compile(r"Start practice", re.I)).first
        if listed and start.count():
            start.click()
            # Scheduling the practice session can take a few seconds (it
            # pre-generates questions), then the room loads behind a spinner.
            wait_until(
                lambda: "/in/interview/" in page.url
                and len(page_body(page).strip()) > 80
                and "Loading interview" not in page_body(page),
                30000,
            )
            body = page_body(page)
            broken = re.search(r"Access Denied|Failed to load|not found", body, re.I)
            ok = (
                "/in/interview/" in page.url
                and "/signin" not in page.url
                and len(body.strip()) > 80
                and "Loading interview" not in body
                and not broken
            )
            record(ok, "agents: starting a practice agent opens the interview room",
                   page.url if ok else body[:140].replace("\n", " "))
        else:
            record(False, "agents: Start practice button exists for the new agent")
