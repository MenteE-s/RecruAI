"""
RecruAI - end-to-end walkthrough (Playwright for Python).

The suite lives in the `e2e/` folder, one module per feature:

    e2e/common.py                shared config, helpers, run context
    e2e/test_public.py           public pages, redirects, auth forms, landing, mobile
    e2e/test_auth.py             sign up -> OTP -> signed-in tour -> sign out -> sign in
    e2e/test_profile.py          avatar/banner upload, personal info, about, experience, skills
    e2e/test_settings.py         settings tabs, contact details, public profile slug
    e2e/test_feed.py             latest jobs, save a job, apply to a job
    e2e/test_jobs.py             saved/applied tabs, filter, job detail, job alerts
    e2e/test_resume.py           CV score, save version, PDF export
    e2e/test_network.py          network, analytics, interviews, notifications, practice
    e2e/test_coaching.py         CVAI: overview, skills, quizzes, projects, plan, mock interviews
    e2e/test_agents.py           practice AI agents: create + start a session
    e2e/test_shareable.py        shareable profiles: create, analytics, public link
    e2e/test_org.py              company page: create wizard, tour, profile, visibility, public page
    e2e/test_org_jobs.py         company job posts: create + publish
    e2e/test_org_interviews.py   company interviews: schedule with candidate search
    e2e/test_org_agents.py       company AI agents: create
    e2e/runner.py                runs everything in order and prints the summary

Runs HEADED by default so you can watch the browser.

Setup (once):
    pip install playwright
    playwright install chromium

Local run (uses your local DB):
    # backend on :8000, frontend dev server on http://localhost:3000
    python e2e_local.py            # or: python -m e2e

    HEADLESS=1 python e2e_local.py              # no browser window
    SLOW_MO=300 python e2e_local.py             # slow motion, easier to watch

Live (read-only) run:
    LIVE=1 python e2e_local.py
    # defaults to https://recruai.menteeai.org; skips every flow that creates
    # accounts, uploads, pages, jobs or interviews (local-DB only).
    # Override the target with BASE_URL=https://... if needed.

Exit code: 0 when nothing failed, 1 otherwise.
"""

from e2e.runner import main

if __name__ == "__main__":
    main()
