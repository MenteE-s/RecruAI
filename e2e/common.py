"""Shared config, helpers and run context for the e2e modules."""

import base64
import os
import re
import subprocess
import sys
import tempfile
import time

LIVE = os.environ.get("LIVE", "0") == "1"
BASE_URL = os.environ.get(
    "BASE_URL",
    "https://recruai.menteeai.org" if LIVE else "http://localhost:3000",
).rstrip("/")
HEADLESS = os.environ.get("HEADLESS", "0") == "1"
SLOW_MO = int(os.environ.get("SLOW_MO", "0"))

# A 64x64 PNG (blue field, white circle, ink base) used for upload flows.
TINY_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAABF0lEQVR4nOWYwQ3CMBAEl1Gq4MuDWuKCkKgAiYJMNTyhDgoAHvGdQxbPM042e7cnS/Zurg85g8xB5iBzkDnIHGQOMgeZg8xB5iBzpk66dd6/Pyy359YLqJ98v68mVjKtY/3jyyllsL774FfJCQRN1HAUoQRSWqiYjv02ys/bH1RjC+4jmkOOUO3Q/mblIRPwLqB2m582/fES2BrIHGQOMgeNVkDpcK6N6I+XwD8UULpNUVmuPGQC6hNCadJsTyC3htKqNuoI5YZQAjpTyr+bDwkl3IKcEWrzkRJg2uXuoijWu52+X06L5I4X9eBwvn5bGnsX2gLIHGQOMgeZg8xB5iBzkDnIHGQOMgeZg8xB5iBzkDn82kCUF6e/Qzm6ZARGAAAAAElFTkSuQmCC"
)

results = []  # list of (ok, name, detail); ok None means skipped


# --------------------------------------------------------------------------
# reporting / page helpers
# --------------------------------------------------------------------------
def safe_print(text):
    """Print without crashing on Windows consoles when page text has emoji."""
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        print(text.encode(encoding, errors="replace").decode(encoding, errors="replace"),
              flush=True)


def record(ok, name, detail=""):
    detail = " ".join(str(detail).split()) if detail else ""
    results.append((ok, name, detail))
    if ok is None:
        safe_print(f"[SKIP] {name}" + (f" - {detail}" if detail else ""))
    else:
        mark = "PASS" if ok else "FAIL"
        safe_print(f"[{mark}] {name}" + (f" - {detail}" if detail and not ok else ""))


def goto(page, path, wait=900):
    """Navigate, return (response, body text)."""
    response = page.goto(f"{BASE_URL}{path}", wait_until="domcontentloaded")
    page.wait_for_timeout(wait)  # let React paint
    return response, page.locator("body").inner_text()


def visible(page, selector, timeout=2500):
    try:
        page.locator(selector).first.wait_for(state="visible", timeout=timeout)
        return True
    except Exception:
        return False


def has_text(page, pattern, timeout=2500):
    try:
        page.get_by_text(re.compile(pattern, re.I)).first.wait_for(
            state="visible", timeout=timeout
        )
        return True
    except Exception:
        return False


def page_body(page):
    return page.locator("body").inner_text()


def wait_until(predicate, timeout=8000, interval=200):
    """Poll predicate() until truthy or timeout (seconds). Returns its last value."""
    deadline = time.time() + timeout / 1000
    while True:
        try:
            value = predicate()
        except Exception:
            value = None
        if value:
            return value
        if time.time() >= deadline:
            return value
        time.sleep(interval / 1000)


# --------------------------------------------------------------------------
# local-only helpers (OTP outbox, throwaway PNG, sign-in)
# --------------------------------------------------------------------------
def fetch_outbox_field(email, kind=None, field="code"):
    """Newest value of one outbox context field for an address.

    The outbox worker doesn't run in this local setup, so queued email rows
    still carry their payload. ``kind`` narrows to one email template (for
    example password_reset or invitation).
    """
    def quote(value):
        return str(value or "").replace("'", "''")

    where = f"payload->>'to_email' = '{quote(email)}'"
    if kind:
        where += f" AND payload->>'kind' = '{quote(kind)}'"
    sql = (
        f"SELECT payload->'context'->>'{quote(field)}' FROM outbox_events "
        f"WHERE {where} ORDER BY id DESC LIMIT 1"
    )
    try:
        out = subprocess.check_output(
            ["docker", "exec", "recruai_db_test", "psql", "-U", "recruai",
             "-d", "recruai_test", "-tAc", sql],
            text=True, timeout=20, stderr=subprocess.DEVNULL,
        ).strip()
        return out or None
    except Exception as err:
        print(f"  (could not read {field} from the outbox: {err})")
        return None


def fetch_latest_otp(email):
    """Newest OTP for this address from the outbox payload."""
    return fetch_outbox_field(email, field="code")


def enter_otp(page, code):
    """Type a one-time code into the six digit boxes shared by OTP screens."""
    boxes = page.get_by_label(re.compile(r"^Digit \d$"))
    for index, digit in enumerate(code[:boxes.count()]):
        boxes.nth(index).fill(digit)


def sign_in(page, email, password):
    goto(page, "/signin")
    page.locator("input[type='email'], input[name='email']").first.fill(email)
    page.locator("input[type='password']").first.fill(password)
    page.get_by_role("button", name=re.compile(r"sign in|log in|login", re.I)).first.click()
    page.wait_for_timeout(2500)


def minimal_pdf(lines):
    """Build a tiny one-page PDF with extractable Helvetica text.

    The CV scorer parses PDFs server-side, so the bytes have to be a real
    document (valid xref offsets), not just something that starts with %PDF.
    """
    def esc(text):
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = "BT /F1 12 Tf 72 720 Td 16 TL\n"
    for line in lines:
        content += f"({esc(line)}) Tj T*\n"
    content += "ET\n"
    body = content.encode("latin-1", errors="replace")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(body)).encode() + b" >>\nstream\n" + body
        + b"endstream",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    return bytes(out)


# --------------------------------------------------------------------------
# shared run context (account + per-feature names created during the run)
# --------------------------------------------------------------------------
class Ctx:
    """State shared across the feature modules for one run."""

    def __init__(self, browser, page):
        self.browser = browser
        self.page = page
        stamp = int(time.time())
        self.run_tag = str(stamp)[-6:]
        self.email = f"e2e-{stamp}@example.test"
        self.new_email = f"e2e-{stamp}-changed@example.test"
        self.password = "E2e-Strong-Pass-123!"
        self.name = f"E2E Tester {self.run_tag}"

        # profile
        self.headline = f"E2E Quality Engineer {self.run_tag}"
        self.location = "Karachi, Pakistan"
        self.phone = "+92 300 1234567"
        self.about_text = f"Automated e2e about section {self.run_tag}"
        self.experience_title = f"E2E Engineer {self.run_tag}"
        self.experience_company = "E2E Labs"
        self.skill_name = "Playwright"
        self.education_degree = f"BSc Computer Science {self.run_tag}"
        self.education_school = "E2E University"
        self.education_degree_updated = f"{self.education_degree} (Hons)"
        self.project_name = f"E2E Project {self.run_tag}"
        self.profile_slug = None

        # organisation / page feature
        self.org_name = f"E2E Co {self.run_tag}"
        self.org_slug = None
        self.org_desc = f"Automated e2e organisation {self.run_tag}"
        self.job_title = f"E2E Engineer {self.run_tag}"
        self.temp_job_title = f"E2E Temp Job {self.run_tag}"
        self.interview_title = f"E2E Interview {self.run_tag}"
        self.org_agent_name = f"E2E Hiring Agent {self.run_tag}"

        # team invite / second account created by the run
        self.teammate_name = f"E2E Teammate {self.run_tag}"
        self.teammate_email = f"e2e-teammate-{stamp}@example.test"
        self.teammate_password = "E2e-Teammate-Pass-123!"
        self.invitee2_email = f"e2e-invitee-{stamp}@example.test"
        self.teammate_joined = False

        # individual features
        self.practice_agent_name = f"E2E Practice Agent {self.run_tag}"
        self.practice_title = f"E2E Practice {self.run_tag}"
        self.shareable_slug = f"e2e-profile-{self.run_tag}"
        self.authored_prompt = f"E2E authored question {self.run_tag}?"

        self._png_path = None
        self._pdf_path = None

    def png_path(self):
        """Write the tiny PNG once and return its path."""
        if not self._png_path:
            path = os.path.join(tempfile.gettempdir(), "e2e-avatar.png")
            with open(path, "wb") as fh:
                fh.write(base64.b64decode(TINY_PNG_B64))
            self._png_path = path
        return self._png_path

    def pdf_path(self):
        """Write a small CV PDF once and return its path."""
        if not self._pdf_path:
            path = os.path.join(tempfile.gettempdir(), "e2e-cv.pdf")
            lines = [
                self.name,
                self.headline,
                f"Email: {self.email} - Location: {self.location}",
                "",
                "Summary",
                "Quality engineer focused on reliable web applications and",
                "end-to-end test automation.",
                "",
                "Skills",
                "Python, JavaScript, React, SQL, PostgreSQL, Playwright,",
                "Docker, Git, REST APIs",
                "",
                "Experience",
                f"{self.experience_title} at {self.experience_company}",
                "Built and maintained automated test suites for web products.",
                "",
                "Education",
                f"{self.education_degree} - {self.education_school}",
            ]
            with open(path, "wb") as fh:
                fh.write(minimal_pdf(lines))
            self._pdf_path = path
        return self._pdf_path
