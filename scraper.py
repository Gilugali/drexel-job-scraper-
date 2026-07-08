"""
Scrapes job listings from multiple sources.

On-campus sources  (category="on_campus"):
  - Handshake          — Drexel student portal (login required)
  - Drexel Careers     — careers.drexel.edu PageUp ATS (public)
  - Work-Study         — DrexelOne PowerApps portal (Drexel SSO required)
  - Drexel Recreation  — public employment page
  - American Campus Communities — UC Crossings / Chestnut area (public)

Off-campus sources (category="off_campus"):
  - Indeed      — keyword-driven SWE/backend search
  - LinkedIn    — public job listings, no login needed
  - BuiltIn Philly — Philly/remote tech jobs
  - Wellfound   — startup & tech roles
"""
import re
from urllib.parse import quote_plus
from playwright.sync_api import Page, TimeoutError as PlaywrightTimeout

# ── Handshake ──────────────────────────────────────────────────────────────────

HANDSHAKE_URL = (
    "https://drexel.joinhandshake.com/jobs"
    "?page=1&per_page=50&sort_direction=desc&sort_column=created_at"
    "&job.job_types[]=3"  # job_type 3 = on-campus / student employment
    "&status=approved"
)

# ── Drexel Careers (PageUp ATS) ────────────────────────────────────────────────

DREXEL_CAREERS_URL = "https://careers.drexel.edu/cw/en-us/listing/"

# ── Drexel University Recreation ──────────────────────────────────────────────

DREXEL_REC_URL = "https://drexel.edu/university-recreation/about/employment/current-openings"

# ── American Campus Communities ───────────────────────────────────────────────

ACC_CAREERS_URL = "https://careers.americancampus.com"
ACC_POSTINGS_URL = "https://careers.americancampus.com/postings.json"

ACC_LOCATION_KEYWORDS = [
    "philadelphia", "chestnut", "uc crossings", "ucrossings",
    "university crossings", "drexel",
]

# ── PowerApps Work-Study ───────────────────────────────────────────────────────

POWERAPPS_URL = (
    "https://apps.powerapps.com/play/e/default-3664e6fa-47bd-45a6-9670-8c4f080f8ca6"
    "/a/32369067-5fe4-4884-9278-92ea41864f02"
    "?tenantId=3664e6fa-47bd-45a6-9670-8c4f080f8ca6"
    "&hint=c3c302bb-c27f-4a02-8e12-fef20e3982f9"
    "&hidenavbar=true"
)

_UUID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)


# ── On-campus: Handshake ───────────────────────────────────────────────────────

def search_jobs(page: Page) -> list[dict]:
    """Scrapes Handshake for Drexel on-campus student jobs."""
    print("[scraper] Navigating to Handshake jobs search...")
    captured = []

    def handle_response(response):
        if "joinhandshake.com" not in response.url:
            return
        if response.status != 200:
            return
        ct = response.headers.get("content-type", "")
        if "json" not in ct:
            return
        try:
            data = response.json()
            captured.append((response.url, data))
        except Exception:
            pass

    page.on("response", handle_response)
    page.goto(HANDSHAKE_URL, wait_until="load", timeout=30_000)
    page.wait_for_timeout(5_000)

    print(f"[scraper] Handshake JSON responses captured: {len(captured)}")
    for url, _ in captured:
        print(f"[scraper]   {url[:120]}")

    jobs = []
    for url, data in captured:
        if isinstance(data, dict) and "jobs" in data:
            for j in data["jobs"]:
                jobs.append(_parse_handshake_job(j))
        elif isinstance(data, dict) and "results" in data:
            for j in data["results"]:
                if isinstance(j, dict):
                    jobs.append(_parse_handshake_job(j))
        elif isinstance(data, list):
            for j in data:
                if isinstance(j, dict) and ("title" in j or "id" in j):
                    jobs.append(_parse_handshake_job(j))

    if jobs:
        print(f"[scraper] Found {len(jobs)} Handshake jobs via API intercept.")
        return jobs

    print("[scraper] API intercept empty — trying direct API request...")
    jobs = _fetch_handshake_api(page)
    if jobs:
        print(f"[scraper] Found {len(jobs)} Handshake jobs via direct API.")
        return jobs

    print("[scraper] Falling back to DOM parsing...")
    jobs = _parse_handshake_dom(page)
    print(f"[scraper] Found {len(jobs)} Handshake jobs via DOM.")
    return jobs


def _fetch_handshake_api(page: Page) -> list[dict]:
    """Try common Handshake API endpoints directly using the authenticated page session."""
    candidate_urls = [
        "https://drexel.joinhandshake.com/api/v2/jobs.json?page=1&per_page=50&job.job_types[]=3&status=approved",
        "https://drexel.joinhandshake.com/api/v2/jobs?page=1&per_page=50&job_types[]=3",
        "https://drexel.joinhandshake.com/api/v2/students/me/jobs?page=1&per_page=50",
    ]
    for url in candidate_urls:
        try:
            resp = page.request.get(url, headers={"Accept": "application/json"})
            if resp.status == 200:
                data = resp.json()
                print(f"[scraper] Direct API hit: {url[:100]}")
                jobs = []
                records = data.get("jobs") or data.get("results") or (data if isinstance(data, list) else [])
                for j in records:
                    if isinstance(j, dict):
                        jobs.append(_parse_handshake_job(j))
                if jobs:
                    return jobs
        except Exception as e:
            print(f"[scraper] Direct API attempt failed ({url[:60]}): {e}")
    return []


# ── On-campus: Drexel Careers ─────────────────────────────────────────────────

def search_drexel_careers(page: Page) -> list[dict]:
    """
    Scrapes job listings from careers.drexel.edu (PageUp CW ATS).
    No login required — public-facing portal.
    """
    print("[scraper] Navigating to Drexel Careers portal...")
    captured = []

    def handle_response(response):
        url = response.url
        if ("drexel.edu" in url or "pageuppeople.com" in url) and response.status == 200:
            ct = response.headers.get("content-type", "")
            if "json" in ct:
                try:
                    captured.append(response.json())
                except Exception:
                    pass

    page.on("response", handle_response)

    try:
        page.goto(DREXEL_CAREERS_URL, wait_until="load", timeout=30_000)
    except Exception:
        page.goto("https://careers.drexel.edu/cw/en-us/listing/", wait_until="load", timeout=30_000)

    page.wait_for_timeout(4_000)

    seen_ids: set[str] = set()
    jobs = []
    for data in captured:
        for job in _parse_pageup_response(data):
            if job["id"] not in seen_ids:
                seen_ids.add(job["id"])
                jobs.append(job)

    if jobs:
        print(f"[scraper] Found {len(jobs)} jobs on Drexel Careers (API).")
        return jobs

    print("[scraper] Falling back to DOM for Drexel Careers...")
    jobs = _parse_careers_dom(page)
    print(f"[scraper] Found {len(jobs)} jobs on Drexel Careers (DOM).")
    return jobs


# ── On-campus: Work-Study (DrexelOne / PowerApps) ────────────────────────────

def search_workstudy(page: Page) -> list[dict]:
    """
    Scrapes student job listings from Drexel's PowerApps portal.
    Requires a saved Microsoft/DrexelOne browser session.
    """
    print("[scraper] Navigating to Drexel PowerApps job portal...")
    captured = []

    def handle_response(response):
        url = response.url
        if response.status != 200:
            return
        if not any(k in url for k in ("api/data/v9", "_api/web/lists", "sharepoint.com", "crm.dynamics.com", "api.bap.microsoft.com")):
            return
        ct = response.headers.get("content-type", "")
        if "json" not in ct:
            return
        try:
            captured.append((url, response.json()))
        except Exception:
            pass

    page.on("response", handle_response)

    try:
        page.goto(POWERAPPS_URL, wait_until="domcontentloaded", timeout=30_000)
    except Exception as e:
        print(f"[scraper] PowerApps navigation error: {e}")
        return []

    page.wait_for_timeout(8_000)

    if "login.microsoftonline.com" in page.url or "login.live.com" in page.url:
        print("[scraper] PowerApps requires Microsoft login — session may have expired.")
        return []

    print(f"[scraper] PowerApps API responses captured: {len(captured)}")
    for url, data in captured:
        print(f"[scraper]   {url[:120]}")
        records = data.get("value", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])
        if records and isinstance(records[0], dict):
            print(f"[scraper]   Fields: {list(records[0].keys())[:20]}")

    jobs = _parse_powerapps_responses(captured)

    if jobs:
        print(f"[scraper] Found {len(jobs)} Work-Study job(s) via API intercept.")
        return jobs

    print("[scraper] No API data captured — trying accessibility tree...")
    jobs = _parse_powerapps_accessibility(page)
    print(f"[scraper] Found {len(jobs)} Work-Study job(s) via accessibility tree.")
    return jobs


def _parse_powerapps_responses(captured: list) -> list[dict]:
    jobs = []
    seen_ids = set()

    for url, data in captured:
        records = []
        if isinstance(data, dict):
            records = data.get("value", [])
        elif isinstance(data, list):
            records = data

        for rec in records:
            if not isinstance(rec, dict):
                continue

            title = (
                rec.get("Title") or rec.get("title") or rec.get("JobTitle") or
                rec.get("cr_jobtitle") or rec.get("Position") or rec.get("name") or ""
            )
            if not title:
                continue

            raw_id = str(
                rec.get("id") or rec.get("ID") or rec.get("JobId") or
                rec.get("cr_studentjobpostingid") or rec.get("@odata.id") or
                re.sub(r"\W+", "_", title.lower())[:40]
            )
            job_id = f"ws_{re.sub(r'[^a-z0-9_]', '_', raw_id.lower())[:40]}"

            if job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            employer = (
                rec.get("Department") or rec.get("department") or
                rec.get("cr_department") or rec.get("EmployerName") or
                "Drexel University"
            )
            location = rec.get("Location") or rec.get("location") or rec.get("cr_location") or "On Campus"
            pay = rec.get("PayRate") or rec.get("pay_rate") or rec.get("cr_payrate") or rec.get("HourlyRate") or "Not listed"
            deadline = rec.get("Deadline") or rec.get("deadline") or rec.get("cr_applicationdeadline") or rec.get("ExpirationDate") or ""
            description = rec.get("Description") or rec.get("description") or rec.get("cr_jobdescription") or rec.get("Summary") or ""

            jobs.append({
                "id": job_id,
                "title": title,
                "employer": employer,
                "location": location,
                "pay_rate": str(pay) if pay else "Not listed",
                "job_type": "Federal Work-Study",
                "posted_date": str(rec.get("Created") or rec.get("created_at") or ""),
                "deadline": str(deadline) if deadline else "",
                "description": str(description)[:1000],
                "url": POWERAPPS_URL,
                "source": "workstudy",
                "category": "on_campus",
            })

    return jobs


def _parse_powerapps_accessibility(page: Page) -> list[dict]:
    jobs = []
    try:
        snapshot = page.accessibility.snapshot(interesting_only=False)
        if not snapshot:
            return []

        texts = _collect_accessibility_text(snapshot)
        print(f"[scraper] PowerApps accessibility text sample ({len(texts)} nodes):")
        for t in texts[:30]:
            print(f"[scraper]   {repr(t)}")

        chunk = []
        for text in texts:
            text = text.strip()
            if not text or len(text) < 3 or _UUID_RE.match(text):
                if chunk:
                    job = _accessibility_chunk_to_job(chunk)
                    if job:
                        jobs.append(job)
                    chunk = []
            else:
                chunk.append(text)
        if chunk:
            job = _accessibility_chunk_to_job(chunk)
            if job:
                jobs.append(job)

    except Exception as e:
        print(f"[scraper] Accessibility tree extraction failed: {e}")

    return jobs


def _collect_accessibility_text(node: dict, depth: int = 0) -> list[str]:
    texts = []
    if isinstance(node, dict):
        name = node.get("name", "")
        role = node.get("role", "")
        if name and role in ("StaticText", "text", "listitem", "row", "gridcell", "cell", "button", "link"):
            texts.append(name)
        for child in node.get("children", []):
            texts.extend(_collect_accessibility_text(child, depth + 1))
    return texts


def _accessibility_chunk_to_job(lines: list[str]) -> dict | None:
    if not lines:
        return None
    title = lines[0]
    if len(title) < 5 or len(title) > 120:
        return None
    job_id = f"ws_{re.sub(r'\W+', '_', title.lower())[:40]}"
    description = " | ".join(lines[1:])[:1000]
    return {
        "id": job_id,
        "title": title,
        "employer": "Drexel University",
        "location": "On Campus",
        "pay_rate": "Not listed",
        "job_type": "Federal Work-Study",
        "posted_date": "",
        "deadline": "",
        "description": description,
        "url": POWERAPPS_URL,
        "source": "workstudy",
        "category": "on_campus",
    }


# ── On-campus: Drexel Recreation ──────────────────────────────────────────────

def search_drexel_recreation(page: Page) -> list[dict]:
    """Scrapes job listings from Drexel University Recreation (public page)."""
    print("[scraper] Navigating to Drexel Recreation jobs...")
    jobs = []
    try:
        page.goto(DREXEL_REC_URL, wait_until="load", timeout=20_000)

        title_els = page.query_selector_all(".rich-text h2")
        for el in title_els:
            title = el.inner_text().strip()
            if not title:
                continue

            description = el.evaluate("el => el.nextElementSibling?.textContent?.trim() ?? ''")
            apply_url = el.evaluate(
                "el => el.nextElementSibling?.nextElementSibling?.querySelector('a')?.href ?? ''"
            )

            job_id = ""
            id_match = re.search(r"sJobIDs=(\d+)", apply_url) or re.search(r"/job/(\d+)", apply_url)
            if id_match:
                job_id = f"rec_{id_match.group(1)}"
            else:
                job_id = f"rec_{re.sub(r'\W+', '_', title.lower())[:40]}"

            jobs.append({
                "id": job_id,
                "title": title,
                "employer": "Drexel University Recreation",
                "location": "On Campus",
                "pay_rate": "Not listed",
                "job_type": "Part-time",
                "posted_date": "",
                "deadline": "",
                "description": description[:1000],
                "url": apply_url or DREXEL_REC_URL,
                "source": "drexel_recreation",
                "category": "on_campus",
            })

        print(f"[scraper] Found {len(jobs)} Recreation job(s).")
    except Exception as e:
        print(f"[scraper] Recreation scraping failed: {e}")

    return jobs


# ── On-campus: American Campus Communities ────────────────────────────────────

def search_acc_jobs(page: Page) -> list[dict]:
    """
    Scrapes student job listings from American Campus Communities
    (UC Crossings, Chestnut area, and other Drexel-adjacent properties).
    """
    print("[scraper] Fetching American Campus Communities jobs...")
    jobs = []

    try:
        resp = page.request.get(ACC_POSTINGS_URL, headers={"Accept": "application/json"})
        if resp.status == 200:
            data = resp.json()
            print(f"[scraper] ACC API returned {len(data) if isinstance(data, list) else '?'} record(s).")
            if isinstance(data, list):
                jobs = _parse_acc_postings(data)
            elif isinstance(data, dict):
                records = data.get("postings") or data.get("jobs") or data.get("results") or []
                jobs = _parse_acc_postings(records)
        else:
            print(f"[scraper] ACC API returned status {resp.status} — falling back to page intercept.")
    except Exception as e:
        print(f"[scraper] ACC direct API request failed: {e}")

    if jobs:
        print(f"[scraper] Found {len(jobs)} ACC job(s) via API.")
        return jobs

    print("[scraper] Navigating ACC careers page to intercept data...")
    captured = []

    def handle_response(response):
        if "postings.json" in response.url and response.status == 200:
            try:
                captured.append(response.json())
            except Exception:
                pass

    page.on("response", handle_response)
    try:
        page.goto(ACC_CAREERS_URL, wait_until="load", timeout=30_000)
        page.wait_for_timeout(4_000)
    except Exception as e:
        print(f"[scraper] ACC page navigation failed: {e}")

    for data in captured:
        records = data if isinstance(data, list) else (
            data.get("postings") or data.get("jobs") or data.get("results") or []
        )
        jobs.extend(_parse_acc_postings(records))

    print(f"[scraper] Found {len(jobs)} ACC job(s) via page intercept.")
    return jobs


def _parse_acc_postings(records: list) -> list[dict]:
    jobs = []
    for rec in records:
        if not isinstance(rec, dict):
            continue

        division = (rec.get("division") or rec.get("Division") or "").lower()
        if division and "student" not in division:
            continue

        location = (
            rec.get("location") or rec.get("Location") or
            rec.get("location_name") or rec.get("city") or ""
        )
        if location and not any(kw in location.lower() for kw in ACC_LOCATION_KEYWORDS):
            continue

        title = rec.get("title") or rec.get("Title") or rec.get("name") or "Unknown"
        job_id = str(rec.get("id") or rec.get("job_id") or re.sub(r"\W+", "_", title.lower())[:40])

        slug = rec.get("slug") or rec.get("id") or ""
        url = f"{ACC_CAREERS_URL}/postings/{slug}" if slug else ACC_CAREERS_URL

        jobs.append({
            "id": f"acc_{job_id}",
            "title": title,
            "employer": "American Campus Communities",
            "location": location or "Philadelphia, PA",
            "pay_rate": rec.get("salary") or rec.get("pay_rate") or "Not listed",
            "job_type": rec.get("employment_type") or rec.get("type") or "Part-time",
            "posted_date": rec.get("created_at") or rec.get("posted_at") or "",
            "deadline": rec.get("deadline") or rec.get("closes_at") or "",
            "description": (rec.get("description") or rec.get("summary") or "")[:1000],
            "url": url,
            "source": "acc",
            "category": "on_campus",
        })

    return jobs


# ── Off-campus: Indeed ────────────────────────────────────────────────────────

def search_indeed_swe(page: Page, keywords: list[str]) -> list[dict]:
    """
    Scrapes Indeed for SWE/backend jobs near Philadelphia.
    Uses provided keywords to build the search query.
    """
    query = " OR ".join(f'"{k}"' for k in keywords[:4]) if keywords else '"software engineer"'
    url = (
        f"https://www.indeed.com/jobs"
        f"?q={quote_plus(query)}&l=Philadelphia%2C+PA&radius=25"
    )
    print(f"[scraper] Indeed SWE: {url[:100]}...")
    jobs = []
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_timeout(3_000)

        cards = page.query_selector_all("[data-jk]")
        if not cards:
            cards = page.query_selector_all(".job_seen_beacon, .slider_item")

        for card in cards:
            job_id = card.get_attribute("data-jk") or ""

            title_el = (
                card.query_selector("h2.jobTitle a")
                or card.query_selector("[id^='jobTitle'] a")
                or card.query_selector("a[data-jk]")
            )
            if not title_el:
                continue
            title = title_el.inner_text().strip() or "Unknown"
            if not job_id:
                job_id = title_el.get_attribute("data-jk") or re.sub(r"\W+", "_", title.lower())[:40]

            employer = (
                _text(card, '[data-testid="company-name"]')
                or _text(card, ".companyName")
            )
            location = (
                _text(card, '[data-testid="text-location"]')
                or _text(card, ".companyLocation")
            )
            pay = (
                _text(card, ".salary-snippet-container")
                or _text(card, ".estimated-salary")
                or _text(card, '[data-testid*="salary"]')
            )
            snippet = _text(card, ".job-snippet") or _text(card, '[class*="snippet"]')

            jobs.append({
                "id": f"indeed_{job_id}",
                "title": title,
                "employer": employer or "Unknown",
                "location": location or "Philadelphia, PA",
                "pay_rate": pay or "Not listed",
                "job_type": "Full-time",
                "posted_date": "",
                "deadline": "",
                "description": snippet[:1000],
                "url": f"https://www.indeed.com/viewjob?jk={job_id}" if job_id else "",
                "source": "indeed",
                "category": "off_campus",
            })

        print(f"[scraper] Indeed: {len(jobs)} job(s) found.")
    except Exception as e:
        print(f"[scraper] Indeed scraping failed: {e}")

    return jobs


# ── Off-campus: LinkedIn ──────────────────────────────────────────────────────

def search_linkedin_swe(page: Page, keywords: list[str]) -> list[dict]:
    """
    Scrapes LinkedIn public job listings for SWE/backend roles.
    No login required for basic listings.
    """
    kw = quote_plus(" ".join(keywords[:3]) if keywords else "software engineer backend")
    url = (
        f"https://www.linkedin.com/jobs/search/"
        f"?keywords={kw}&location=Philadelphia%2C+PA&distance=25&f_TPR=r604800"
    )
    print(f"[scraper] LinkedIn SWE: {url[:100]}...")
    jobs = []
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_timeout(3_000)

        # Bail out if LinkedIn triggered an auth/captcha wall
        if any(x in page.url for x in ("checkpoint", "authwall", "captcha", "login")):
            print("[scraper] LinkedIn: auth/captcha wall — skipping.")
            return []

        cards = page.query_selector_all(".base-card, [data-entity-urn]")
        for card in cards:
            urn = card.get_attribute("data-entity-urn") or ""
            id_match = re.search(r":(\d+)$", urn)

            title_el = (
                card.query_selector("h3.base-search-card__title")
                or card.query_selector(".job-search-card__title")
            )
            if not title_el:
                continue
            title = title_el.inner_text().strip() or "Unknown"

            if id_match:
                job_id = f"li_{id_match.group(1)}"
            else:
                job_id = f"li_{re.sub(r'\W+', '_', title.lower())[:40]}"

            employer_el = (
                card.query_selector("h4.base-search-card__subtitle a")
                or card.query_selector(".job-search-card__company-name")
                or card.query_selector(".base-search-card__subtitle")
            )
            employer = employer_el.inner_text().strip() if employer_el else "Unknown"

            location = (
                _text(card, ".job-search-card__location")
                or _text(card, ".base-search-card__location")
                or "Philadelphia, PA"
            )

            link = card.query_selector("a.base-card__full-link, a[href*='/jobs/view/']")
            href = link.get_attribute("href") if link else ""
            clean_url = href.split("?")[0] if href else ""

            jobs.append({
                "id": job_id,
                "title": title,
                "employer": employer,
                "location": location,
                "pay_rate": "Not listed",
                "job_type": "Full-time",
                "posted_date": "",
                "deadline": "",
                "description": "",
                "url": clean_url or href or "",
                "source": "linkedin",
                "category": "off_campus",
            })

        print(f"[scraper] LinkedIn: {len(jobs)} job(s) found.")
    except Exception as e:
        print(f"[scraper] LinkedIn scraping failed: {e}")

    return jobs


# ── Off-campus: BuiltIn Philly ────────────────────────────────────────────────

def search_builtin_philly(page: Page, keywords: list[str]) -> list[dict]:
    """
    Scrapes BuiltIn Philly for tech job listings.
    Tries API intercept first, falls back to DOM.
    """
    kw = quote_plus(" ".join(keywords[:2]) if keywords else "software engineer")
    url = f"https://www.builtinphilly.com/jobs?search[keywords]={kw}"
    print(f"[scraper] BuiltIn Philly: {url[:100]}...")
    jobs = []
    captured = []

    def handle_response(response):
        if "builtinphilly.com" in response.url and response.status == 200:
            ct = response.headers.get("content-type", "")
            if "json" in ct:
                try:
                    captured.append(response.json())
                except Exception:
                    pass

    page.on("response", handle_response)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_timeout(3_000)
    except Exception as e:
        print(f"[scraper] BuiltIn navigation failed: {e}")
        return []

    for data in captured:
        jobs.extend(_parse_builtin_response(data))

    if jobs:
        print(f"[scraper] BuiltIn Philly: {len(jobs)} job(s) found (API).")
        return jobs

    # DOM fallback: look for job title links
    try:
        job_links = page.query_selector_all(
            "a[href*='/job/'], [data-id] a, .ListingTitle a"
        )
        seen_urls: set[str] = set()
        for link in job_links:
            href = link.get_attribute("href") or ""
            if not href or href in seen_urls or "/job/" not in href:
                continue
            seen_urls.add(href)

            title = link.inner_text().strip() or link.get_attribute("aria-label") or "Unknown"
            if len(title) < 3 or len(title) > 120:
                continue

            full_url = f"https://www.builtinphilly.com{href}" if href.startswith("/") else href
            job_id = f"bip_{re.sub(r'\W+', '_', title.lower())[:40]}"

            jobs.append({
                "id": job_id,
                "title": title,
                "employer": "Unknown",
                "location": "Philadelphia, PA",
                "pay_rate": "Not listed",
                "job_type": "Full-time",
                "posted_date": "",
                "deadline": "",
                "description": "",
                "url": full_url,
                "source": "builtin",
                "category": "off_campus",
            })
    except Exception as e:
        print(f"[scraper] BuiltIn DOM parsing failed: {e}")

    print(f"[scraper] BuiltIn Philly: {len(jobs)} job(s) found.")
    return jobs


def _parse_builtin_response(data) -> list[dict]:
    records = []
    if isinstance(data, list):
        records = data
    elif isinstance(data, dict):
        for key in ("jobs", "data", "results", "items", "listings"):
            if key in data and isinstance(data[key], list):
                records = data[key]
                break

    jobs = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        title = rec.get("title") or rec.get("name") or ""
        if not title:
            continue
        job_id = str(rec.get("id") or rec.get("job_id") or re.sub(r"\W+", "_", title.lower())[:40])
        slug = rec.get("slug") or rec.get("url") or ""
        url = f"https://www.builtinphilly.com/job/{slug}" if slug and not slug.startswith("http") else (slug or "")

        jobs.append({
            "id": f"bip_{job_id}",
            "title": title,
            "employer": rec.get("company") or rec.get("employer") or rec.get("company_name") or "Unknown",
            "location": rec.get("location") or rec.get("city") or "Philadelphia, PA",
            "pay_rate": rec.get("salary") or rec.get("pay") or "Not listed",
            "job_type": rec.get("employment_type") or rec.get("type") or "Full-time",
            "posted_date": rec.get("created_at") or rec.get("posted_at") or "",
            "deadline": "",
            "description": (rec.get("description") or rec.get("summary") or "")[:1000],
            "url": url,
            "source": "builtin",
            "category": "off_campus",
        })
    return jobs


# ── Off-campus: Wellfound ─────────────────────────────────────────────────────

def search_wellfound(page: Page, keywords: list[str]) -> list[dict]:
    """
    Scrapes Wellfound (AngelList) for SWE/startup job listings.
    Intercepts GraphQL/JSON API responses.
    """
    role = quote_plus(keywords[0] if keywords else "Software Engineer")
    url = f"https://wellfound.com/jobs?role={role}&locations[]=Philadelphia%2C+Pennsylvania"
    print(f"[scraper] Wellfound: {url[:100]}...")
    jobs = []
    captured = []

    def handle_response(response):
        if "wellfound.com" not in response.url:
            return
        if response.status != 200:
            return
        ct = response.headers.get("content-type", "")
        if "json" in ct or "graphql" in response.url:
            try:
                captured.append(response.json())
            except Exception:
                pass

    page.on("response", handle_response)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_timeout(4_000)
    except Exception as e:
        print(f"[scraper] Wellfound navigation failed: {e}")
        return []

    for data in captured:
        jobs.extend(_parse_wellfound_response(data))

    if jobs:
        print(f"[scraper] Wellfound: {len(jobs)} job(s) found (API).")
        return jobs

    # DOM fallback
    try:
        cards = page.query_selector_all(
            "[class*='StartupResult'], [data-test*='job'], a[href*='/jobs/']"
        )
        seen_urls: set[str] = set()
        for el in cards:
            href = el.get_attribute("href") or ""
            if not href or "/jobs/" not in href or href in seen_urls:
                continue
            seen_urls.add(href)
            title = el.inner_text().strip() or "Unknown"
            if len(title) < 3 or len(title) > 120:
                continue
            full_url = f"https://wellfound.com{href}" if href.startswith("/") else href
            job_id = f"wf_{re.sub(r'\W+', '_', title.lower())[:40]}"
            jobs.append({
                "id": job_id,
                "title": title,
                "employer": "Unknown",
                "location": "Philadelphia, PA",
                "pay_rate": "Not listed",
                "job_type": "Full-time",
                "posted_date": "",
                "deadline": "",
                "description": "",
                "url": full_url,
                "source": "wellfound",
                "category": "off_campus",
            })
    except Exception as e:
        print(f"[scraper] Wellfound DOM parsing failed: {e}")

    print(f"[scraper] Wellfound: {len(jobs)} job(s) found.")
    return jobs


def _parse_wellfound_response(data) -> list[dict]:
    """Parse Wellfound API/GraphQL response by recursively finding job-like objects."""
    def _extract(obj, depth=0):
        if depth > 8 or not isinstance(obj, (dict, list)):
            return []
        result = []
        if isinstance(obj, list):
            for item in obj:
                result.extend(_extract(item, depth + 1))
        elif isinstance(obj, dict):
            if ("title" in obj or "role" in obj) and ("company" in obj or "startup" in obj or "employer" in obj):
                result.append(obj)
            else:
                for v in obj.values():
                    result.extend(_extract(v, depth + 1))
        return result

    jobs = []
    for rec in _extract(data):
        title = rec.get("title") or rec.get("role") or rec.get("name") or ""
        if not title:
            continue

        company = rec.get("company") or rec.get("startup") or rec.get("employer") or {}
        if isinstance(company, dict):
            employer = company.get("name") or company.get("company_name") or "Unknown"
        else:
            employer = str(company) if company else "Unknown"

        job_id_raw = str(rec.get("id") or rec.get("job_id") or re.sub(r"\W+", "_", title.lower())[:40])
        slug = rec.get("slug") or rec.get("url") or ""
        url = f"https://wellfound.com/jobs/{slug}" if slug and not slug.startswith("http") else (slug or "")

        location_raw = rec.get("location") or rec.get("locations") or "Philadelphia, PA"
        location = ", ".join(str(l) for l in location_raw[:2]) if isinstance(location_raw, list) else str(location_raw)

        jobs.append({
            "id": f"wf_{job_id_raw[:40]}",
            "title": title,
            "employer": employer,
            "location": location,
            "pay_rate": str(rec.get("salary") or rec.get("compensation") or "Not listed"),
            "job_type": rec.get("type") or rec.get("employment_type") or "Full-time",
            "posted_date": str(rec.get("created_at") or rec.get("posted_at") or ""),
            "deadline": "",
            "description": (rec.get("description") or "")[:1000],
            "url": url,
            "source": "wellfound",
            "category": "off_campus",
        })

    return jobs


# ── Internal helpers ───────────────────────────────────────────────────────────

def _parse_handshake_job(j: dict) -> dict:
    return {
        "id": str(j.get("id", "")),
        "title": j.get("title", "Unknown"),
        "employer": j.get("employer_name") or (j.get("employer") or {}).get("name", "Unknown"),
        "location": j.get("city") or j.get("location", "On Campus"),
        "pay_rate": _format_pay(j),
        "job_type": j.get("job_type_name", "On Campus"),
        "posted_date": j.get("created_at", ""),
        "deadline": j.get("apply_end", j.get("expiration_date", "")),
        "description": (j.get("description") or "")[:1000],
        "url": f"https://drexel.joinhandshake.com/jobs/{j.get('id', '')}",
        "source": "handshake",
        "category": "on_campus",
    }


def _format_pay(j: dict) -> str:
    low = j.get("salary_floor")
    high = j.get("salary_ceiling")
    period = j.get("salary_type", "hour")
    if low and high:
        return f"${low}–${high}/{period}"
    if low:
        return f"${low}/{period}"
    return j.get("compensation", "Not listed")


def _parse_handshake_dom(page: Page) -> list[dict]:
    jobs = []
    try:
        page.wait_for_selector('[data-hook="jobs-list"] [data-hook="job-card"]', timeout=15_000)
        cards = page.query_selector_all('[data-hook="job-card"]')
        for card in cards:
            job_id = ""
            url = ""
            link = card.query_selector("a")
            if link:
                href = link.get_attribute("href") or ""
                url = f"https://drexel.joinhandshake.com{href}" if href.startswith("/") else href
                match = re.search(r"/jobs/(\d+)", href)
                if match:
                    job_id = match.group(1)

            title = _text(card, '[data-hook="job-title"]') or _text(card, "h3") or "Unknown"
            employer = _text(card, '[data-hook="employer-name"]') or "Unknown"
            location = _text(card, '[data-hook="job-location"]') or "On Campus"
            pay_rate = _text(card, '[data-hook="pay-rate"]') or "Not listed"

            if not job_id:
                job_id = re.sub(r"\W+", "_", title.lower())[:40]

            jobs.append({
                "id": job_id,
                "title": title,
                "employer": employer,
                "location": location,
                "pay_rate": pay_rate,
                "job_type": "On Campus",
                "posted_date": "",
                "deadline": "",
                "description": "",
                "url": url,
                "source": "handshake",
                "category": "on_campus",
            })
    except PlaywrightTimeout:
        print("[scraper] Handshake DOM job cards not found.")
    return jobs


def _parse_pageup_response(data) -> list[dict]:
    items = []
    if isinstance(data, list):
        items = data
    elif isinstance(data, dict):
        # PageUp CW API uses various envelope keys
        for key in ("jobs", "data", "results", "items", "jobList", "positions", "jobResults", "vacancies"):
            if key in data and isinstance(data[key], list):
                items = data[key]
                break
        # PageUp CW sometimes wraps in {"data": {"jobs": [...]}}
        if not items and isinstance(data.get("data"), dict):
            for key in ("jobs", "results", "items", "positions"):
                if key in data["data"] and isinstance(data["data"][key], list):
                    items = data["data"][key]
                    break

    jobs = []
    for j in items:
        if not isinstance(j, dict):
            continue
        job_id = str(
            j.get("id") or j.get("jobId") or j.get("positionId") or
            j.get("vacancyId") or j.get("referenceNumber") or ""
        )
        if not job_id:
            continue
        title = (
            j.get("title") or j.get("jobTitle") or j.get("positionTitle") or
            j.get("name") or "Unknown"
        )
        url_path = (
            j.get("url") or j.get("jobUrl") or j.get("applyUrl") or
            j.get("detailUrl") or f"/cw/en-us/job/{job_id}/"
        )
        if not url_path.startswith("http"):
            url_path = f"https://careers.drexel.edu{url_path}"

        jobs.append({
            "id": f"careers_{job_id}",
            "title": title,
            "employer": (
                j.get("department") or j.get("organisationName") or j.get("organisation") or
                j.get("hiringDepartment") or j.get("businessUnit") or "Drexel University"
            ),
            "location": (
                j.get("location") or j.get("suburb") or j.get("city") or
                j.get("workLocation") or "Philadelphia, PA"
            ),
            "pay_rate": j.get("salary") or j.get("payRate") or j.get("salaryRange") or "Not listed",
            "job_type": (
                j.get("jobCategory") or j.get("category") or j.get("jobType") or
                j.get("employmentType") or "Student"
            ),
            "posted_date": j.get("postedDate") or j.get("datePosted") or j.get("openDate") or "",
            "deadline": j.get("closingDate") or j.get("expiresAt") or j.get("closeDate") or "",
            "description": (
                j.get("description") or j.get("summary") or j.get("shortDescription") or ""
            )[:1000],
            "url": url_path,
            "source": "drexel_careers",
            "category": "on_campus",
        })
    return jobs


def _parse_careers_dom(page: Page) -> list[dict]:
    jobs = []
    try:
        # PageUp CW listing selectors (try most specific first)
        rows = []
        for sel in [
            '[data-automation-id="job-result"]',
            '[class*="job-result"]',
            '[class*="job-card"]',
            ".responsive-table-row",
            ".job-list__item",
            'tr[class*="job"]',
            'li[class*="job"]',
        ]:
            try:
                page.wait_for_selector(sel, timeout=6_000)
                rows = page.query_selector_all(sel)
                if rows:
                    print(f"[scraper] DOM selector matched: {sel} ({len(rows)} rows)")
                    break
            except Exception:
                pass

        for row in rows:
            # PageUp CW uses /cw/en-us/job/<id>/ paths
            link = row.query_selector("a[href*='/job/'], a[href*='/position/']") or row.query_selector("a")
            if not link:
                continue

            href = link.get_attribute("href") or ""
            title = link.inner_text().strip() or row.query_selector_all("*")[0].inner_text().strip() if row.query_selector_all("*") else "Unknown"
            title = title.strip() or "Unknown"

            m = re.search(r"/(?:job|position)/(\d+)", href)
            job_id = m.group(1) if m else re.sub(r"\W+", "_", title.lower())[:40]
            url = f"https://careers.drexel.edu{href}" if href.startswith("/") else href

            # Try to extract employer/department, location, deadline from sibling cells
            employer = "Drexel University"
            location = "Philadelphia, PA"
            deadline = ""
            for cell in row.query_selector_all("td, [class*='col'], [class*='cell'], [class*='detail'], span, p"):
                text = cell.inner_text().strip()
                if not text or text == title:
                    continue
                if re.match(r"\d{4}-\d{2}-\d{2}", text) or re.match(r"\d{1,2}/\d{1,2}/\d{4}", text):
                    deadline = text
                elif any(w in text.lower() for w in ["department", "college", "drexel", "library", "school of"]):
                    employer = text
                elif 3 < len(text) < 80:
                    location = text

            jobs.append({
                "id": f"careers_{job_id}",
                "title": title,
                "employer": employer,
                "location": location,
                "pay_rate": "Not listed",
                "job_type": "Student",
                "posted_date": "",
                "deadline": deadline,
                "description": "",
                "url": url,
                "source": "drexel_careers",
                "category": "on_campus",
            })
    except Exception as e:
        print(f"[scraper] Drexel Careers DOM parsing failed: {e}")
    return jobs


def _text(element, selector: str) -> str:
    el = element.query_selector(selector)
    return el.inner_text().strip() if el else ""


def get_job_details(page: Page, job: dict) -> dict:
    """Visit the job's detail page to get full description."""
    if not job.get("url"):
        return job
    try:
        page.goto(job["url"], wait_until="networkidle", timeout=20_000)
        desc_el = page.query_selector('[data-hook="job-description"], .job-description, [class*="description"]')
        if desc_el:
            job["description"] = desc_el.inner_text().strip()[:2000]
        deadline_el = page.query_selector('[data-hook="deadline"], [class*="deadline"]')
        if deadline_el:
            job["deadline"] = deadline_el.inner_text().strip()
    except Exception as e:
        print(f"[scraper] Could not fetch details for {job['title']}: {e}")
    return job
