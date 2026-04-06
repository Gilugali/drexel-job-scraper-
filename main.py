"""
Drexel On-Campus Jobs Bot
Scrapes Handshake for new on-campus jobs, sends email alerts, and auto-applies.

Usage:
    python main.py             # Run once
    python main.py --daemon    # Run continuously on CHECK_INTERVAL_MINUTES schedule
"""
import os
import sys
import time
import schedule
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from database import init_db, is_new_job, save_job, get_unemailed_jobs, get_unapplied_jobs
from auth import login_handshake
from scraper import (
    search_jobs,
    search_indeed_swe, search_linkedin_swe,
    search_builtin_philly, search_wellfound,
)
from notifier import send_jobs_email
from apply import auto_apply_jobs


def run_once():
    print("\n=== Drexel Jobs Bot — Starting Run ===")
    init_db()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # headless=False helps with 2FA/CAS
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (X11; Linux x86_64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
        )
        page = context.new_page()

        # Step 1: Log in
        logged_in = login_handshake(page)
        if not logged_in:
            print("[main] Login failed — aborting this run.")
            browser.close()
            return

        # Step 2: Scrape on-campus jobs (Handshake)
        all_jobs = search_jobs(page)

        # Step 2b: Scrape off-campus SWE/backend jobs
        swe_keywords = [
            k.strip() for k in
            os.environ.get("SWE_KEYWORDS", "software engineer,backend engineer,software developer").split(",")
            if k.strip()
        ]
        print(f"[main] SWE keywords: {swe_keywords}")

        for scraper_fn in [search_indeed_swe, search_linkedin_swe, search_builtin_philly, search_wellfound]:
            try:
                ext_page = context.new_page()
                ext_jobs = scraper_fn(ext_page, swe_keywords)
                all_jobs.extend(ext_jobs)
                ext_page.close()
            except Exception as e:
                print(f"[main] {scraper_fn.__name__} failed: {e}")

        # Step 3: Filter on-campus jobs by JOB_KEYWORDS if set
        job_keywords = [k.strip().lower() for k in os.environ.get("JOB_KEYWORDS", "").split(",") if k.strip()]
        if job_keywords:
            on_campus = [j for j in all_jobs if j.get("category") == "on_campus"]
            off_campus = [j for j in all_jobs if j.get("category") != "on_campus"]
            filtered_on = [j for j in on_campus if any(kw in (j["title"] + j["description"]).lower() for kw in job_keywords)]
            print(f"[main] On-campus keyword filter: {len(filtered_on)}/{len(on_campus)} match.")
            all_jobs = filtered_on + off_campus

        # Step 4: Save new jobs to DB
        new_jobs = []
        for job in all_jobs:
            if is_new_job(job["id"]):
                save_job(job)
                new_jobs.append(job)
                print(f"[main] New job: {job['title']} at {job['employer']}")

        print(f"[main] {len(new_jobs)} new job(s) out of {len(all_jobs)} total found.")

        # Step 5: Send email for any unemailed jobs
        unemailed = get_unemailed_jobs()
        if unemailed:
            try:
                send_jobs_email(unemailed)
            except Exception as e:
                print(f"[main] Email send failed: {e}")

        # Step 6: Auto-apply to new jobs
        unapplied = get_unapplied_jobs()
        if unapplied:
            auto_apply_jobs(page, unapplied)

        browser.close()

    print("=== Run Complete ===\n")


def main():
    load_dotenv()

    daemon_mode = "--daemon" in sys.argv

    if daemon_mode:
        interval = int(os.environ.get("CHECK_INTERVAL_MINUTES", "30"))
        print(f"[main] Daemon mode — checking every {interval} minutes.")
        run_once()  # Run immediately on start
        schedule.every(interval).minutes.do(run_once)
        while True:
            schedule.run_pending()
            time.sleep(30)
    else:
        run_once()


if __name__ == "__main__":
    main()
