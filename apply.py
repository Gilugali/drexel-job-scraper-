"""
Auto-applies to Handshake jobs where the application is handled within Handshake.
"""
import os
from pathlib import Path
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout
from database import mark_applied


def auto_apply_jobs(page: Page, jobs: list[dict]):
    resume_path = os.environ.get("RESUME_PATH", "")
    cover_letter_path = os.environ.get("COVER_LETTER_PATH", "")

    cover_letter_text = ""
    if cover_letter_path and Path(cover_letter_path).exists():
        cover_letter_text = Path(cover_letter_path).read_text().strip()

    for job in jobs:
        print(f"[apply] Attempting to apply to: {job['title']} at {job['employer']}")
        success = _apply_to_job(page, job, resume_path, cover_letter_text)
        if success:
            mark_applied(job["id"])
            print(f"[apply] Applied to: {job['title']}")
        else:
            print(f"[apply] Could not auto-apply to: {job['title']} — may require manual application")


def _apply_to_job(page: Page, job: dict, resume_path: str, cover_letter_text: str) -> bool:
    if not job.get("url"):
        return False

    try:
        page.goto(job["url"], wait_until="networkidle", timeout=20_000)

        # Look for an "Apply" or "Quick Apply" button
        apply_btn = None
        for selector in [
            'button:has-text("Quick Apply")',
            'button:has-text("Apply Now")',
            'a:has-text("Quick Apply")',
            'a:has-text("Apply Now")',
            '[data-hook="apply-button"]',
        ]:
            btn = page.query_selector(selector)
            if btn and btn.is_visible():
                apply_btn = btn
                break

        if not apply_btn:
            print(f"[apply] No quick-apply button found for: {job['title']}")
            return False

        # Check if it redirects to an external site
        href = apply_btn.get_attribute("href") or ""
        if href and "handshake" not in href and href.startswith("http"):
            print(f"[apply] External application site detected — skipping auto-apply for: {job['title']}")
            return False

        apply_btn.click()
        page.wait_for_load_state("networkidle", timeout=15_000)

        # Handle multi-step Handshake apply modal
        _handle_apply_modal(page, resume_path, cover_letter_text)
        return True

    except PlaywrightTimeout as e:
        print(f"[apply] Timeout applying to {job['title']}: {e}")
        return False
    except Exception as e:
        print(f"[apply] Error applying to {job['title']}: {e}")
        return False


def _handle_apply_modal(page: Page, resume_path: str, cover_letter_text: str):
    # Step 1: Upload resume if prompted and not already on file
    try:
        upload_btn = page.locator('[data-hook="resume-upload"], input[type="file"][accept*="pdf"]').first
        upload_btn.wait_for(timeout=5_000)
        if resume_path and Path(resume_path).exists():
            upload_btn.set_input_files(resume_path)
            print("[apply] Resume uploaded.")
    except PlaywrightTimeout:
        pass  # Resume already on file or not required

    # Step 2: Fill cover letter if field present
    if cover_letter_text:
        try:
            cl_field = page.locator('textarea[placeholder*="cover" i], [data-hook="cover-letter-input"]').first
            cl_field.wait_for(timeout=3_000)
            cl_field.fill(cover_letter_text)
        except PlaywrightTimeout:
            pass

    # Step 3: Click through "Next" / "Submit" buttons
    for _ in range(5):  # max 5 steps
        submitted = False
        for btn_text in ["Submit Application", "Submit", "Next", "Continue"]:
            try:
                btn = page.locator(f'button:has-text("{btn_text}")').first
                if btn.is_visible(timeout=3_000):
                    btn.click()
                    page.wait_for_load_state("networkidle", timeout=10_000)
                    if btn_text in ("Submit Application", "Submit"):
                        submitted = True
                    break
            except PlaywrightTimeout:
                continue

        if submitted:
            break

        # Check if there's a success message
        try:
            page.locator('text="Application submitted"').wait_for(timeout=3_000)
            break
        except PlaywrightTimeout:
            pass
