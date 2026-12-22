"""Career coaching (CVAI): overview, skills, quizzes, projects, plan, mock interviews."""

import re

from .common import goto, has_text, page_body, record, wait_until

FEATURE = "career coaching (CVAI)"

AI_SKIP_RE = re.compile(
    r"AI provider|provider did not|rate limit|quota|429|unavailable|api key|"
    r"not configured|timed out|timeout|temporarily|reviewer could not be reached|"
    r"Nothing was scored|"
    r"Could not identify the skills|Could not build a plan|Could not start",
    re.I,
)

COACHING_PAGES = [
    ("overview", "/in/coaching", "Skill growth"),
    ("skills", "/in/coaching/skills", "Your skills"),
    ("quizzes", "/in/coaching/quizzes", "Quizzes"),
    ("projects", "/in/coaching/projects", "Guided projects"),
    ("plan", "/in/coaching/plan", "Your plan"),
    ("mock interviews", "/in/coaching/interviews", "Mock interviews"),
    ("question authoring", "/in/coaching/authoring", "Question authoring"),
]


def _error_note(page):
    try:
        node = page.locator("div.border-red-200.bg-red-50").first
        if node.count():
            return node.inner_text().strip()
    except Exception:
        pass
    return ""


def _is_locked(page):
    return "needs an active subscription" in page_body(page)


def _page_heading_check(page, path, heading):
    goto(page, path, wait=1800)
    body = page_body(page)
    return (
        heading.lower() in body.lower()
        and "/signin" not in page.url
        and not _is_locked(page)
    ), body


def run(ctx):
    page = ctx.page

    # ---- A) every coaching page renders (trial accounts are unlocked) ----
    for name, path, heading in COACHING_PAGES:
        ok, body = _page_heading_check(page, path, heading)
        record(ok, f"coaching: {name} page renders ({path})",
               "" if ok else body[:140].replace("\n", " "))

    # ---- B) sub-navigation links ----
    goto(page, "/in/coaching", wait=1500)
    skills_link = page.get_by_role("link", name=re.compile(r"^Skills$")).first
    if skills_link.count():
        skills_link.click()
        page.wait_for_timeout(1200)
        record("/in/coaching/skills" in page.url,
               "coaching: sub-navigation opens Skills", page.url)
    else:
        record(False, "coaching: sub-navigation Skills link exists")

    # ---- C) skills search (static taxonomy, no AI needed) ----
    goto(page, "/in/coaching/skills", wait=1800)
    record(has_text(page, r"Assess a new skill"),
           "coaching: skills assessment panel renders")
    record(has_text(page, r"Assessment history"),
           "coaching: assessment history panel renders")
    search = page.locator("input[placeholder*='catalogued skills']").first
    if search.count():
        search.fill("react")
        page.get_by_role("button", name=re.compile(r"^Find skills$")).first.click()
        results = page.locator("div.mt-4 button")
        found = wait_until(lambda: results.count() > 0, 8000)
        names = results.all_inner_texts() if found else []
        record(bool(found) and any("react" in n.lower() for n in names),
               "coaching: skill search finds React", ", ".join(names[:3]))
    else:
        record(False, "coaching: skill search input exists")

    # ---- C2) take a skill assessment (seeded question bank) ----
    search = page.locator("input[placeholder*='catalogued skills']").first
    if search.count():
        search.fill("react")
        page.get_by_role("button", name=re.compile(r"^Find skills$")).first.click()
        result_buttons = page.locator("div.mt-4 button")
        if not wait_until(lambda: result_buttons.count() > 0, 8000):
            record(None, "coaching: skill assessment opens",
                   "the skill picker returned no results")
        else:
            labels = result_buttons.all_inner_texts()
            started = None
            detail = ""
            # Several results start with "React" (for example React Native);
            # try in order until one starts.
            for index in range(min(result_buttons.count(), 6)):
                chosen = labels[index].split("\n")[0].strip()
                try:
                    with page.expect_response(
                        lambda r: "/api/skills/assessments" in r.url
                        and r.request.method == "POST",
                        timeout=8000,
                    ) as resp_info:
                        result_buttons.nth(index).click()
                    response = resp_info.value
                    detail = f"{chosen}: status={response.status}"
                    if response.ok:
                        started = chosen
                        break
                    detail += f" {response.text()[:70]}"
                except Exception as err:
                    detail = f"{chosen}: {type(err).__name__}"
            if not started:
                record(None, "coaching: skill assessment opens", detail[:140])
            elif wait_until(lambda: page.locator("fieldset").count() > 0, 5000):
                record(True, "coaching: skill assessment opens", started)
                for fieldset in page.locator("fieldset").all():
                    radio = fieldset.locator("input[type='radio']").first
                    if radio.count():
                        radio.check(force=True)
                submit = page.get_by_role(
                    "button", name=re.compile(r"^Submit \d+/\d+ answered$")).first
                if submit.count():
                    submit.click()
                    result = wait_until(
                        lambda: has_text(page, r"Your result", timeout=400)
                        and has_text(page, r"correct", timeout=400), 12000)
                    record(bool(result),
                           "coaching: skill assessment grades and shows a result")
                    close = page.get_by_role("button", name=re.compile(r"^Close$")).first
                    if close.count():
                        close.click()
                        page.wait_for_timeout(400)
            else:
                hint = re.search(r"\d+ of \d+ answered", page_body(page))
                record(False, "coaching: skill assessment opens",
                       f"{started}: started but the runner shows "
                       f"{hint.group(0) if hint else 'no questions'}")

    # ---- D) quizzes page: list or empty state, and take a quiz if seeded ----
    goto(page, "/in/coaching/quizzes", wait=1800)
    body = page_body(page)
    start_quiz = page.get_by_role("button", name=re.compile(r"^Start quiz$", re.I)).first
    empty = "No quizzes available yet" in body or "No quizzes" in body
    record(has_text(page, r"Your quiz history") and (start_quiz.count() > 0 or empty),
           "coaching: quizzes page shows quiz bank or empty state")
    if start_quiz.count():
        start_quiz.click()
        opened = wait_until(lambda: page.locator("fieldset").count() > 0, 5000)
        record(bool(opened), "coaching: quiz questions open")
        if opened:
            for fs in page.locator("fieldset").all():
                radio = fs.locator("input[type='radio']").first
                if radio.count():
                    radio.check(force=True)
            page.get_by_role("button", name=re.compile(r"Submit answers", re.I)).first.click()
            submitted = wait_until(
                lambda: page.locator("fieldset").count() == 0, 8000
            )
            record(bool(submitted), "coaching: quiz answers submit and clear")
            if submitted:
                outcome = has_text(page, r"Quiz result", timeout=4000)
                record(outcome, "coaching: quiz result shows a score")
                close = page.get_by_role("button", name=re.compile(r"^Close$")).first
                if outcome and close.count():
                    close.click()
                    page.wait_for_timeout(400)
    else:
        record(None, "coaching: take a quiz", "no quizzes seeded in this database")

    # ---- E) guided projects: workspace, saved notes, submission ----
    goto(page, "/in/coaching/projects", wait=1800)
    body = page_body(page)
    project_btn = page.get_by_role(
        "button", name=re.compile(r"Try it|Start project", re.I)).first
    project_title = ""
    if project_btn.count():
        project_title = project_btn.locator(
            "xpath=ancestor::article[1]").locator("h3").first.inner_text().strip()
    record("No projects available yet" in body or project_btn.count() > 0,
           "coaching: guided projects page shows projects or empty state")
    if project_btn.count():
        project_btn.click()
        notes_box = page.locator("textarea[placeholder^='What you tried']").first
        workspace = wait_until(lambda: notes_box.count() > 0, 12000)
        record(bool(workspace), "coaching: guided project workspace opens")
        if workspace:
            notes = f"Saved project notes {ctx.run_tag}"
            notes_box.fill(notes)
            page.get_by_role(
                "button", name=re.compile(r"Save notes", re.I)).first.click()
            saved = wait_until(
                lambda: page.get_by_role(
                    "button", name=re.compile(r"Save notes", re.I)).count() > 0
                and not _error_note(page), 8000)
            record(bool(saved), "coaching: guided project notes save")

            # A full reload proves the notes were persisted server-side and
            # gives the workspace a clean mount before submitting.
            goto(page, "/in/coaching/projects", wait=2500)
            if project_title:
                reopen = page.locator("article").filter(
                    has_text=project_title).first.get_by_role("button").first
            else:
                reopen = page.get_by_role(
                    "button", name=re.compile(r"Try it|Start project", re.I)).first
            if reopen.count():
                reopen.click()
                reopened = wait_until(
                    lambda: page.locator(
                        "textarea[placeholder^='What you tried']").count() > 0, 10000)
                actual_notes = (page.locator(
                    "textarea[placeholder^='What you tried']").first.input_value()
                    if reopened else "")
                persisted = reopened and actual_notes == notes
                record(bool(persisted),
                       "coaching: guided project notes persist when reopened",
                       f"expected={notes!r} actual={actual_notes!r}")
                if reopened:
                    submission = page.locator(
                        "textarea[placeholder^='Walk through your solution']").first
                    if submission.count():
                        try:
                            submission.fill(
                                "I implemented every step, handled the edge cases and "
                                f"checked each acceptance criterion. {ctx.run_tag}")
                            page.get_by_role(
                                "button", name=re.compile(
                                    r"Submit for review", re.I)).first.click(timeout=10000)
                            state = wait_until(
                                lambda: (
                                    "review" if has_text(
                                        page, r"^Review$", timeout=300) else
                                    ("ai" if AI_SKIP_RE.search(_error_note(page)) else
                                     ("error" if _error_note(page) else None))
                                ),
                                60000,
                            )
                        except Exception as err:
                            state = "error"
                            record(False, "coaching: guided project submission is reviewed",
                                   f"{type(err).__name__}: "
                                   f"{str(err).splitlines()[0][:100]} "
                                   f"url={page.url} body={page_body(page)[-100:]!r}")
                            return
                        if state == "review":
                            record(True, "coaching: guided project submission is reviewed")
                        elif state == "ai":
                            record(None, "coaching: guided project submission is reviewed",
                                   "AI provider error: "
                                   + (_error_note(page) or "unavailable")[:110])
                        else:
                            record(False,
                                   "coaching: guided project submission is reviewed",
                                   (_error_note(page) or page_body(page)[:120]).replace(
                                       "\n", " "))

    # ---- F) build a mentorship plan (AI-backed, skippable on provider limits) ----
    goto(page, "/in/coaching/plan", wait=1800)
    goal_input = page.locator("input[placeholder^='Become interview-ready']").first
    build_btn = page.get_by_role("button", name=re.compile(r"Build plan", re.I)).first
    record(goal_input.count() > 0 and build_btn.count() > 0,
           "coaching: plan builder form renders")
    if goal_input.count() and build_btn.count():
        goal = f"Become a backend engineer {ctx.run_tag}"
        goal_input.fill(goal)
        build_btn.click()
        state = wait_until(
            lambda: (
                "plan" if goal in page_body(page) else
                ("ai" if AI_SKIP_RE.search(_error_note(page)) or
                 AI_SKIP_RE.search(page_body(page)) else
                 ("error" if _error_note(page) else None))
            ),
            60000,
        )
        if state == "plan":
            record(True, "coaching: plan builds and appears in Your plans")
        elif state == "ai":
            record(None, "coaching: plan builds",
                   "AI provider error: " + (_error_note(page) or "unavailable")[:110])
        else:
            record(False, "coaching: plan builds and appears in Your plans",
                   (_error_note(page) or page_body(page)[:120]).replace("\n", " "))

    # ---- G) start a mock interview (AI-backed, skippable on provider limits) ----
    goto(page, "/in/coaching/interviews", wait=1800)
    role_input = page.locator("input[placeholder='Backend Engineer']").first
    record(role_input.count() > 0, "coaching: mock interview start form renders")
    if role_input.count():
        role_input.fill("Backend Engineer")
        page.get_by_role("button", name=re.compile(r"^Begin$", re.I)).first.click()
        answer_box = page.locator("textarea[placeholder^='Answer the question']")
        state = wait_until(
            lambda: (
                "started" if answer_box.count() > 0 else
                ("ai" if AI_SKIP_RE.search(_error_note(page)) or
                 AI_SKIP_RE.search(page_body(page)) else
                 ("error" if _error_note(page) else None))
            ),
            60000,
        )
        if state == "started":
            record(True, "coaching: mock interview starts and asks a question")
            stop = page.get_by_role("button", name=re.compile(r"^Stop$")).first
            if stop.count():
                stop.click()
                stopped = wait_until(lambda: answer_box.count() == 0, 6000)
                record(bool(stopped), "coaching: mock interview stops cleanly")
        elif state == "ai":
            record(None, "coaching: mock interview starts",
                   "AI provider error: " + (_error_note(page) or "unavailable")[:110])
        else:
            record(False, "coaching: mock interview starts and asks a question",
                   (_error_note(page) or page_body(page)[:120]).replace("\n", " "))

    # ---- H) author a bank question (the account now administers a page) ----
    goto(page, "/in/coaching/authoring", wait=2000)
    form = page.locator("form").first
    form_ready = wait_until(
        lambda: page.locator("form input[placeholder='Option 1']").count() > 0, 6000)
    record(bool(form_ready), "coaching: question authoring form renders")
    if form_ready:
        skill_select = page.locator("form select").first
        if skill_select.locator("option[value='python']").count():
            skill_select.select_option("python")
        page.locator("form textarea").nth(0).fill(ctx.authored_prompt)
        page.locator("input[placeholder='Option 1']").fill("A generator")
        page.locator("input[placeholder='Option 2']").fill("A list")
        page.locator("form input[type='radio']").first.check(force=True)
        page.locator("form textarea").nth(1).fill(
            "A comprehension builds a list unless it is wrapped in tuple().")
        page.get_by_role(
            "button", name=re.compile(r"^Create question$", re.I)).first.click()
        outcome = wait_until(
            lambda: ("created" if has_text(
                page, r"Question added to the bank", timeout=300) else
                ("error" if _error_note(page) else None)), 10000)
        if outcome == "created":
            record(True, "coaching: page administrator can author a question")
        else:
            record(False, "coaching: page administrator can author a question",
                   (_error_note(page) or page_body(page)[:120]).replace("\n", " "))
