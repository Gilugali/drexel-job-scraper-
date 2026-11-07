"""
FastAPI backend for the Drexel Jobs Bot dashboard.
Run with: uvicorn api:app --reload --port 8000
"""
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv, set_key, dotenv_values
from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from database import init_db, get_all_jobs, get_stats, mark_applied, VALID_CATEGORIES

load_dotenv()
init_db()

BASE_DIR = Path(__file__).parent
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
ENV_FILE = BASE_DIR / ".env"
BROWSER_PROFILE_DIR = BASE_DIR / "browser_profile"

app = FastAPI(title="Drexel Jobs Bot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Static frontend ────────────────────────────────────────────────────────────

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
# Vite's build references its bundles at /assets, not /static/assets.
app.mount("/assets", StaticFiles(directory=BASE_DIR / "static" / "assets"), name="assets")


@app.get("/")
def index():
    return FileResponse(BASE_DIR / "static" / "index.html")


# ── Stats ──────────────────────────────────────────────────────────────────────

@app.get("/api/stats")
def api_stats():
    return get_stats()


# ── Jobs ───────────────────────────────────────────────────────────────────────

@app.get("/api/jobs")
def api_jobs(status: str = "all", category: str = "", q: str = ""):
    if category not in VALID_CATEGORIES:
        category = ""
    jobs = get_all_jobs(status, category)
    if q:
        q_lower = q.lower()
        jobs = [j for j in jobs if q_lower in (j["title"] + j["employer"]).lower()]
    return jobs


@app.post("/api/jobs/{job_id}/apply")
def api_apply_job(job_id: str, background_tasks: BackgroundTasks):
    """Trigger auto-apply for a single job in the background."""
    from database import get_all_jobs as _all
    matches = [j for j in _all() if j["id"] == job_id]
    if not matches:
        raise HTTPException(404, "Job not found")
    job = matches[0]
    if job["applied"]:
        return {"status": "already_applied"}
    background_tasks.add_task(_apply_one, job)
    return {"status": "queued"}


def _apply_one(job: dict):
    from playwright.sync_api import sync_playwright
    from auth import login_handshake
    from apply import auto_apply_jobs
    use_profile = BROWSER_PROFILE_DIR.exists() and any(BROWSER_PROFILE_DIR.iterdir())
    with sync_playwright() as p:
        if use_profile:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(BROWSER_PROFILE_DIR), headless=True
            )
            page = context.new_page()
            page.goto("https://drexel.joinhandshake.com/jobs", wait_until="networkidle", timeout=20_000)
            if "login" in page.url:
                login_handshake(page)
        else:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context()
            page = context.new_page()
            login_handshake(page)
        auto_apply_jobs(page, [job])
        context.close()


# ── Bot scan ───────────────────────────────────────────────────────────────────

_scan_running = False
_scan_log: list[str] = []


@app.post("/api/scan")
def api_scan(background_tasks: BackgroundTasks):
    global _scan_running
    if _scan_running:
        return {"status": "already_running"}
    _scan_running = True
    _scan_log.clear()
    background_tasks.add_task(_run_scan)
    return {"status": "started"}


@app.get("/api/scan/status")
def api_scan_status():
    return {"running": _scan_running, "log": _scan_log[-50:]}


def _run_scan():
    global _scan_running
    try:
        def log(msg):
            print(msg)
            _scan_log.append(msg)

        from playwright.sync_api import sync_playwright
        from auth import login_handshake
        from scraper import (
                search_jobs, search_drexel_careers, search_workstudy,
                search_drexel_recreation, search_acc_jobs,
                search_indeed_swe, search_linkedin_swe,
                search_builtin_philly, search_wellfound,
            )
        from notifier import send_jobs_email
        from apply import auto_apply_jobs
        from database import is_new_job, save_job, get_unemailed_jobs, get_unapplied_jobs

        use_profile = BROWSER_PROFILE_DIR.exists() and any(BROWSER_PROFILE_DIR.iterdir())

        log("Starting scan...")
        if use_profile:
            log("Using saved browser session (DrexelOne).")
        else:
            log("No saved session — using password login.")

        with sync_playwright() as p:
            if use_profile:
                # Remove Chromium profile lock files that can cause hangs
                for lock in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
                    lock_path = BROWSER_PROFILE_DIR / lock
                    if lock_path.exists():
                        lock_path.unlink()

                log("Launching browser with saved profile...")
                context = p.chromium.launch_persistent_context(
                    user_data_dir=str(BROWSER_PROFILE_DIR),
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                    viewport={"width": 1280, "height": 900},
                )
            else:
                log("Launching browser...")
                browser = p.chromium.launch(
                    headless=True,
                    args=["--no-sandbox", "--disable-dev-shm-usage"],
                )
                context = browser.new_context(viewport={"width": 1280, "height": 900})

            # ── Handshake ──────────────────────────────────────────────────
            log("Opening Handshake...")
            hs_page = context.new_page()
            try:
                hs_page.goto(
                    "https://drexel.joinhandshake.com/jobs",
                    wait_until="load",
                    timeout=30_000,
                )
            except Exception as e:
                log(f"Handshake navigation error: {e}")

            log(f"Handshake URL: {hs_page.url}")
            if "login" in hs_page.url or "handshake.com" not in hs_page.url:
                log("Handshake session expired — logging in with credentials...")
                if not login_handshake(hs_page):
                    log("Login failed.")
                    context.close()
                    return
            else:
                log("Handshake session active — skipping login.")

            hs_jobs = search_jobs(hs_page)
            log(f"Handshake: {len(hs_jobs)} job(s) found.")
            hs_page.close()

            # ── Drexel Careers (public) ────────────────────────────────────
            careers_jobs = []
            try:
                careers_page = context.new_page()
                careers_jobs = search_drexel_careers(careers_page)
                log(f"Drexel Careers: {len(careers_jobs)} job(s) found.")
                careers_page.close()
            except Exception as e:
                log(f"Drexel Careers scan error: {e}")

            # ── Work-Study (DrexelOne session required) ────────────────────
            ws_jobs = []
            if use_profile:
                try:
                    ws_page = context.new_page()
                    ws_jobs = search_workstudy(ws_page)
                    log(f"Work-Study: {len(ws_jobs)} job(s) found.")
                    ws_page.close()
                except Exception as e:
                    log(f"Work-Study scan error: {e}")
            else:
                log("Work-Study: skipped (no saved session — set one up in Settings).")

            # ── American Campus Communities (public) ───────────────────────
            acc_jobs = []
            try:
                acc_page = context.new_page()
                acc_jobs = search_acc_jobs(acc_page)
                log(f"American Campus Communities: {len(acc_jobs)} job(s) found.")
                acc_page.close()
            except Exception as e:
                log(f"ACC scan error: {e}")

            # ── Drexel Recreation (public) ─────────────────────────────────
            rec_jobs = []
            try:
                rec_page = context.new_page()
                rec_jobs = search_drexel_recreation(rec_page)
                log(f"Drexel Recreation: {len(rec_jobs)} job(s) found.")
                rec_page.close()
            except Exception as e:
                log(f"Drexel Recreation scan error: {e}")

            # ── Off-campus SWE sources ─────────────────────────────────────
            swe_keywords = [
                k.strip() for k in
                os.environ.get("SWE_KEYWORDS", "software engineer,backend engineer,software developer").split(",")
                if k.strip()
            ]
            log(f"SWE keywords: {swe_keywords}")

            indeed_jobs = []
            try:
                indeed_page = context.new_page()
                indeed_jobs = search_indeed_swe(indeed_page, swe_keywords)
                log(f"Indeed: {len(indeed_jobs)} job(s) found.")
                indeed_page.close()
            except Exception as e:
                log(f"Indeed scan error: {e}")

            linkedin_jobs = []
            try:
                li_page = context.new_page()
                linkedin_jobs = search_linkedin_swe(li_page, swe_keywords)
                log(f"LinkedIn: {len(linkedin_jobs)} job(s) found.")
                li_page.close()
            except Exception as e:
                log(f"LinkedIn scan error: {e}")

            builtin_jobs = []
            try:
                bip_page = context.new_page()
                builtin_jobs = search_builtin_philly(bip_page, swe_keywords)
                log(f"BuiltIn Philly: {len(builtin_jobs)} job(s) found.")
                bip_page.close()
            except Exception as e:
                log(f"BuiltIn scan error: {e}")

            wellfound_jobs = []
            try:
                wf_page = context.new_page()
                wellfound_jobs = search_wellfound(wf_page, swe_keywords)
                log(f"Wellfound: {len(wellfound_jobs)} job(s) found.")
                wf_page.close()
            except Exception as e:
                log(f"Wellfound scan error: {e}")

            all_jobs = (
                hs_jobs + careers_jobs + ws_jobs + rec_jobs + acc_jobs
                + indeed_jobs + linkedin_jobs + builtin_jobs + wellfound_jobs
            )
            log(f"Total across all sources: {len(all_jobs)} job(s).")

            keywords = [k.strip().lower() for k in os.environ.get("JOB_KEYWORDS", "").split(",") if k.strip()]
            if keywords:
                all_jobs = [j for j in all_jobs if any(kw in (j["title"] + j["description"]).lower() for kw in keywords)]

            new_count = 0
            for job in all_jobs:
                if is_new_job(job["id"]):
                    save_job(job)
                    new_count += 1
                    log(f"New: {job['title']} @ {job['employer']}")

            log(f"{new_count} new job(s) saved.")

            unemailed = get_unemailed_jobs()
            if unemailed:
                try:
                    send_jobs_email(unemailed)
                    log(f"Email sent for {len(unemailed)} job(s).")
                except Exception as e:
                    log(f"Email failed: {e}")

            # Auto-apply only works for Handshake jobs (logged-in session)
            hs_unapplied = [j for j in get_unapplied_jobs() if "handshake" in j.get("url", "")]
            if hs_unapplied:
                apply_page = context.new_page()
                auto_apply_jobs(apply_page, hs_unapplied)
                apply_page.close()

            context.close()
            log("Scan complete.")
    finally:
        _scan_running = False


# ── Browser session setup ───────────────────────────────────────────────────────

_setup_running = False
_setup_done_event = threading.Event()


@app.get("/api/browser/status")
def api_browser_status():
    session_saved = BROWSER_PROFILE_DIR.exists() and any(BROWSER_PROFILE_DIR.iterdir())
    return {"session_saved": session_saved, "setting_up": _setup_running}


@app.post("/api/browser/setup")
def api_browser_setup(background_tasks: BackgroundTasks):
    global _setup_running
    if _setup_running:
        return {"status": "already_running"}
    _setup_running = True
    _setup_done_event.clear()
    background_tasks.add_task(_setup_browser_session)
    return {"status": "started"}


@app.post("/api/browser/done")
def api_browser_done():
    """User signals they've finished logging in — close the browser and save the session."""
    _setup_done_event.set()
    return {"status": "ok"}


@app.post("/api/browser/clear")
def api_browser_clear():
    import shutil
    if BROWSER_PROFILE_DIR.exists():
        shutil.rmtree(BROWSER_PROFILE_DIR)
    return {"status": "cleared"}


def _setup_browser_session():
    global _setup_running
    try:
        from playwright.sync_api import sync_playwright
        BROWSER_PROFILE_DIR.mkdir(exist_ok=True)
        print("[session] Launching browser for DrexelOne login...")
        with sync_playwright() as p:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(BROWSER_PROFILE_DIR),
                headless=False,
                args=["--start-maximized"],
            )
            page = context.new_page()
            page.goto("https://login.drexel.edu", wait_until="networkidle", timeout=15_000)
            print("[session] Waiting for you to click 'Done' in the dashboard...")

            # Wait until the user clicks Done in the UI (or 10 minute timeout)
            _setup_done_event.wait(timeout=600)

            # Also establish Handshake session via SSO while the browser is still open
            try:
                print("[session] Navigating to Handshake to save that session too...")
                page.goto("https://drexel.joinhandshake.com/login", wait_until="networkidle", timeout=15_000)
                try:
                    btn = page.locator("text=Sign in with your school email").first
                    btn.wait_for(timeout=5_000)
                    btn.click()
                    page.wait_for_url("**/jobs**", timeout=60_000)
                except Exception:
                    pass
            except Exception:
                pass

            context.close()
            print("[session] Session saved successfully.")
    except Exception as e:
        print(f"[session] Setup failed: {e}")
    finally:
        _setup_running = False


# ── Resume ─────────────────────────────────────────────────────────────────────

@app.get("/api/resume")
def api_get_resume():
    resume_path = Path(os.environ.get("RESUME_PATH", ""))
    stored = UPLOADS_DIR / "resume.pdf"
    if stored.exists():
        return {"filename": "resume.pdf", "path": str(stored), "size": stored.stat().st_size}
    if resume_path.exists():
        return {"filename": resume_path.name, "path": str(resume_path), "size": resume_path.stat().st_size}
    return {"filename": None}


@app.post("/api/resume")
async def api_upload_resume(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")
    dest = UPLOADS_DIR / "resume.pdf"
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    # Update .env to point to uploaded file
    if ENV_FILE.exists():
        set_key(str(ENV_FILE), "RESUME_PATH", str(dest))
    os.environ["RESUME_PATH"] = str(dest)
    return {"status": "ok", "filename": "resume.pdf", "size": dest.stat().st_size}


@app.get("/api/resume/download")
def api_download_resume():
    stored = UPLOADS_DIR / "resume.pdf"
    if stored.exists():
        return FileResponse(stored, filename="resume.pdf", media_type="application/pdf")
    resume_path = Path(os.environ.get("RESUME_PATH", ""))
    if resume_path.exists():
        return FileResponse(resume_path, filename=resume_path.name, media_type="application/pdf")
    raise HTTPException(404, "No resume on file")


# ── Cover letter ───────────────────────────────────────────────────────────────

@app.get("/api/cover-letter")
def api_get_cover_letter():
    cl_path = Path(os.environ.get("COVER_LETTER_PATH", UPLOADS_DIR / "cover_letter.txt"))
    if cl_path.exists():
        return {"text": cl_path.read_text()}
    return {"text": ""}


class CoverLetterBody(BaseModel):
    text: str


@app.post("/api/cover-letter")
def api_save_cover_letter(body: CoverLetterBody):
    cl_path = UPLOADS_DIR / "cover_letter.txt"
    cl_path.write_text(body.text)
    if ENV_FILE.exists():
        set_key(str(ENV_FILE), "COVER_LETTER_PATH", str(cl_path))
    os.environ["COVER_LETTER_PATH"] = str(cl_path)
    return {"status": "ok"}


# ── Settings ───────────────────────────────────────────────────────────────────

SAFE_KEYS = {
    "DREXEL_USERNAME", "NOTIFY_EMAIL", "SMTP_HOST", "SMTP_PORT",
    "SMTP_USER", "JOB_KEYWORDS", "MIN_PAY_RATE", "CHECK_INTERVAL_MINUTES",
    "SWE_KEYWORDS",
}
SECRET_KEYS = {"DREXEL_PASSWORD", "SMTP_PASSWORD"}


@app.get("/api/settings")
def api_get_settings():
    values = dotenv_values(ENV_FILE) if ENV_FILE.exists() else {}
    result = {}
    for key in SAFE_KEYS | SECRET_KEYS:
        val = values.get(key, os.environ.get(key, ""))
        result[key] = "••••••••" if key in SECRET_KEYS and val else val
    return result


class SettingsBody(BaseModel):
    settings: dict


@app.post("/api/settings")
def api_save_settings(body: SettingsBody):
    if not ENV_FILE.exists():
        ENV_FILE.touch()
    for key, value in body.settings.items():
        allowed = SAFE_KEYS | SECRET_KEYS
        if key not in allowed:
            continue
        if value == "••••••••":
            continue  # Don't overwrite masked secrets
        set_key(str(ENV_FILE), key, value)
        os.environ[key] = value
    load_dotenv(override=True)
    return {"status": "ok"}
