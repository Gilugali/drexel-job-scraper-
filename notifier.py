"""
Sends email notifications for new job listings, grouped by category.
"""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from database import mark_emailed

_SOURCE_LABELS = {
    "handshake": "Handshake",
    "drexel_careers": "Drexel Careers",
    "workstudy": "Work-Study",
    "drexel_recreation": "Recreation",
    "acc": "ACC",
    "indeed": "Indeed",
    "linkedin": "LinkedIn",
    "builtin": "BuiltIn",
    "wellfound": "Wellfound",
}


def send_jobs_email(jobs: list[dict]):
    if not jobs:
        return

    smtp_host = os.environ["SMTP_HOST"]
    smtp_port = int(os.environ["SMTP_PORT"])
    smtp_user = os.environ["SMTP_USER"]
    smtp_pass = os.environ["SMTP_PASSWORD"]
    notify_to = os.environ["NOTIFY_EMAIL"]

    on_campus = [j for j in jobs if j.get("category") == "on_campus"]
    off_campus = [j for j in jobs if j.get("category") != "on_campus"]

    parts = []
    if on_campus:
        parts.append(f"{len(on_campus)} on-campus")
    if off_campus:
        parts.append(f"{len(off_campus)} off-campus")
    subject = f"[Jobs Bot] {', '.join(parts)} new job{'s' if len(jobs) != 1 else ''} found"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = notify_to
    msg.attach(MIMEText(_build_text(jobs, on_campus, off_campus), "plain"))
    msg.attach(MIMEText(_build_html(jobs, on_campus, off_campus), "html"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_user, notify_to, msg.as_string())

    print(f"[notifier] Email sent: {len(jobs)} jobs to {notify_to}")

    for job in jobs:
        mark_emailed(job["id"])


def _build_html(jobs: list[dict], on_campus: list[dict], off_campus: list[dict]) -> str:
    sections = ""
    if on_campus:
        sections += _html_section("On-Campus Jobs (Drexel)", on_campus, "#003865")
    if off_campus:
        sections += _html_section("Off-Campus / SWE Jobs", off_campus, "#1a6e3c")

    return f"""
    <html><body style="font-family:Arial,sans-serif;max-width:900px;margin:auto;">
    <h2 style="color:#003865;">New Job Listings Found</h2>
    <p>{len(jobs)} new listing(s) found across all sources.</p>
    {sections}
    <br><p style="color:#888;font-size:12px;">Jobs Bot — running automatically</p>
    </body></html>"""


def _html_section(heading: str, jobs: list[dict], color: str) -> str:
    rows = ""
    for j in jobs:
        source = _SOURCE_LABELS.get(j.get("source", ""), j.get("source", "").replace("_", " ").title())
        rows += f"""
        <tr>
            <td style="padding:8px;border-bottom:1px solid #eee;">
                <a href="{j['url']}" style="font-weight:bold;color:{color};">{j['title']}</a><br>
                <span style="color:#555;">{j['employer']}</span>
            </td>
            <td style="padding:8px;border-bottom:1px solid #eee;">{j['location']}</td>
            <td style="padding:8px;border-bottom:1px solid #eee;">{j['pay_rate']}</td>
            <td style="padding:8px;border-bottom:1px solid #eee;">
                <span style="background:{color};color:white;padding:2px 6px;border-radius:3px;font-size:11px;">{source}</span>
            </td>
        </tr>"""

    return f"""
    <h3 style="color:{color};border-bottom:2px solid {color};padding-bottom:5px;margin-top:30px;">
        {heading} ({len(jobs)})
    </h3>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin-bottom:20px;">
        <thead>
            <tr style="background:{color};color:white;">
                <th style="padding:10px;text-align:left;">Job / Employer</th>
                <th style="padding:10px;text-align:left;">Location</th>
                <th style="padding:10px;text-align:left;">Pay</th>
                <th style="padding:10px;text-align:left;">Source</th>
            </tr>
        </thead>
        <tbody>{rows}</tbody>
    </table>"""


def _build_text(jobs: list[dict], on_campus: list[dict], off_campus: list[dict]) -> str:
    lines = [f"New Job Listings Found ({len(jobs)} total)\n" + "=" * 60]

    if on_campus:
        lines.append(f"\n── ON-CAMPUS JOBS (Drexel) ── {len(on_campus)} listing(s)")
        for j in on_campus:
            source = _SOURCE_LABELS.get(j.get("source", ""), j.get("source", ""))
            lines.append(
                f"\n{j['title']}\n"
                f"  Employer : {j['employer']}\n"
                f"  Location : {j['location']}\n"
                f"  Pay      : {j['pay_rate']}\n"
                f"  Source   : {source}\n"
                f"  Deadline : {j['deadline'] or 'N/A'}\n"
                f"  Link     : {j['url']}"
            )

    if off_campus:
        lines.append(f"\n── OFF-CAMPUS / SWE JOBS ── {len(off_campus)} listing(s)")
        for j in off_campus:
            source = _SOURCE_LABELS.get(j.get("source", ""), j.get("source", ""))
            lines.append(
                f"\n{j['title']}\n"
                f"  Employer : {j['employer']}\n"
                f"  Location : {j['location']}\n"
                f"  Pay      : {j['pay_rate']}\n"
                f"  Source   : {source}\n"
                f"  Link     : {j['url']}"
            )

    return "\n".join(lines)
