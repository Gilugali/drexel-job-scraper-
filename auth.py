"""
Handles Drexel CAS (Central Authentication Service) login via Playwright.
"""
import os
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout


HANDSHAKE_URL = "https://drexel.joinhandshake.com/login"
CAS_LOGIN_URL = "https://login.drexel.edu"


def login_handshake(page: Page) -> bool:
    """
    Logs into Handshake using Drexel CAS credentials.
    Returns True on success, False on failure.
    """
    username = os.environ["DREXEL_USERNAME"]
    password = os.environ["DREXEL_PASSWORD"]

    print("[auth] Navigating to Handshake login...")
    page.goto(HANDSHAKE_URL, wait_until="load", timeout=30_000)

    # Click "Sign in with your school email"
    try:
        school_btn = page.locator("text=Sign in with your school email").first
        school_btn.wait_for(timeout=10_000)
        school_btn.click()
    except PlaywrightTimeout:
        # May already be on a different auth page
        pass

    # Enter Drexel email to trigger CAS redirect
    try:
        email_input = page.locator('input[type="email"], input[name="email"], input[placeholder*="email" i]').first
        email_input.wait_for(timeout=8_000)
        email_input.fill(username)
        page.keyboard.press("Enter")
        page.wait_for_load_state("networkidle")
    except PlaywrightTimeout:
        pass

    # Handle Drexel CAS login form
    try:
        user_field = page.locator('#username, input[name="username"]').first
        user_field.wait_for(timeout=10_000)
        user_field.fill(username.replace("@drexel.edu", ""))  # CAS uses short username

        pass_field = page.locator('#password, input[name="password"]').first
        pass_field.fill(password)

        page.locator('input[type="submit"], button[type="submit"]').first.click()
        page.wait_for_load_state("networkidle", timeout=15_000)
        print("[auth] CAS credentials submitted.")
    except PlaywrightTimeout:
        print("[auth] CAS form not found — may already be logged in or different flow.")

    # Handle Duo 2FA if prompted
    try:
        duo_frame = page.frame_locator('iframe[id*="duo"]').first
        push_btn = duo_frame.locator("button", has_text="Send Me a Push")
        push_btn.wait_for(timeout=5_000)
        push_btn.click()
        print("[auth] Duo push sent — approve it on your phone (waiting up to 60s)...")
        # Wait for Duo to redirect away from the CAS/Duo page automatically after approval
        page.wait_for_url("**/jobs**", timeout=60_000)
    except Exception:
        pass  # No Duo prompt or already redirected

    # Verify login success
    try:
        page.wait_for_url("**/jobs**", timeout=20_000)
        print("[auth] Login successful.")
        return True
    except PlaywrightTimeout:
        # Check if we're on Handshake dashboard at all
        if "handshake" in page.url and "login" not in page.url:
            print("[auth] Login successful (dashboard detected).")
            return True
        print(f"[auth] Login may have failed. Current URL: {page.url}")
        return False
