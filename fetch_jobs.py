import os
import re
import json
import time
import html
import requests
import pandas as pd
import gspread
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, as_completed
from jobspy import scrape_jobs

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Pull direct career postings published/updated within the last 48 hours
DIRECT_CAREER_MAX_AGE_HOURS = 48

# Set True to require explicit 4-6 YoE mention; False also allows Senior/SDE-2/3/Lead titles when YoE is omitted
STRICT_REQUIRE_EXPLICIT_YOE = False

# ==============================================================================
# 1. DIRECT CAREER SITE SLUGS (Greenhouse, Lever, Ashby) — ₹25 LPA+ Product Tier
# ==============================================================================
GREENHOUSE_BOARDS = {
    # Data, Distributed Systems & Databases
    "Databricks": "databricks",
    "Confluent": "confluent",
    "Rubrik": "rubrik",
    "Cohesity": "cohesity",
    "Nutanix": "nutanix",
    "MongoDB": "mongodb",
    "Cockroach Labs": "cockroachlabs",
    "Yugabyte": "yugabyte",
    "ClickHouse": "clickhouse",
    "SingleStore": "singlestore",
    "Elastic": "elastic",
    "Fivetran": "fivetran",
    "Starburst": "starburst",
    "Dremio": "dremio",
    "Airbyte": "airbyte",
    "Temporal": "temporal",
    "ThoughtSpot": "thoughtspot",
    "Alation": "alation",
    "Celonis": "celonis",
    "Acceldata": "acceldata",
    # Security & IAM
    "Okta": "okta",
    "Zscaler": "zscaler",
    "CrowdStrike": "crowdstrike",
    "Netskope": "netskope",
    "SentinelOne": "sentinelone",
    "Druva": "druva",
    "Ping Identity": "pingidentity",
    "SailPoint": "sailpoint",
    "Snyk": "snyk",
    "Abnormal AI": "abnormal",
    "Cloudflare": "cloudflare",
    "Safe Security": "safesecurity",
    # DevTools, Cloud & Enterprise SaaS
    "BrowserStack": "browserstack",
    "Postman": "postman",
    "Harness": "harness",
    "Grafana Labs": "grafanalabs",
    "GitLab": "gitlab",
    "HashiCorp": "hashicorp",
    "LaunchDarkly": "launchdarkly",
    "Amplitude": "amplitude",
    "Braze": "braze",
    "Twilio": "twilio",
    "Dropbox": "dropbox",
    "Box": "box",
    "DocuSign": "docusign",
    "6sense": "6sense",
    "Rippling": "rippling",
    "Samsara": "samsara",
    "Figma": "figma",
    "Contentstack": "contentstack",
    "Gupshup": "gupshup",
    # FinTech & Global Consumer Internet
    "Stripe": "stripe",
    "Razorpay": "razorpay",
    "PhonePe": "phonepe",
    "Coinbase": "coinbase",
    "Robinhood": "robinhood",
    "Toast": "toast",
    "Coupang": "coupang",
    "Agoda": "agoda",
    "Airbnb": "airbnb",
    "Pinterest": "pinterest",
    "Reddit": "reddit",
    "Discord": "discord",
    "Wayfair": "wayfair",
    "Instacart": "instacart",
    "DoorDash": "doordash",
    "Glean": "glean",
}

LEVER_BOARDS = {
    "Atlassian": "atlassian",
    "Grab": "grab",
    "Gojek": "gojek",
    "Swiggy": "swiggy",
    "CRED": "cred",
    "Meesho": "meesho",
    "Juspay": "juspay",
    "Cashfree": "cashfree",
    "Paytm": "paytm",
    "Slice": "slice",
    "Smallcase": "smallcase",
    "Freshworks": "freshworks",
    "Chargebee": "chargebee",
    "Plaid": "plaid",
    "Spotify": "spotify",
    "ShareChat": "sharechat",
    "InMobi": "inmobi",
    "MoEngage": "moengage",
    "CleverTap": "clevertap",
    "Whatfix": "whatfix",
    "Amagi": "amagi",
    "Mindtickle": "mindtickle",
    "Zenoti": "zenoti",
    "HighRadius": "highradius",
    "Darwinbox": "darwinbox",
    "Exotel": "exotel",
    "LeadSquared": "leadsquared",
    "Hasura": "hasura",
}

ASHBY_BOARDS = {
    "Tekion": "Tekion",
    "APEXX Global": "apexx",
    "Harvey": "harvey",
    "Ema": "ema",
    "Cerebras": "cerebras",
    "Sarvam AI": "sarvam",
    "Anyscale": "anyscale",
    "Ramp": "ramp",
    "Deel": "deel",
    "Linear": "linear",
    "Notion": "notion",
    "Perplexity": "perplexity",
    "Retool": "retool",
    "Vanta": "vanta",
    "Cohere": "cohere",
    "Pinecone": "pinecone",
    "Weaviate": "weaviate",
    "Qdrant": "qdrant",
    "Neon": "neon",
    "Supabase": "supabase",
    "Cursor": "cursor",
    "ElevenLabs": "elevenlabs",
    "Crusoe": "crusoe",
}

# ==============================================================================
# 2. STRICT ALLOWLIST FOR LINKEDIN / NAUKRI (Workday & Custom Career Portals)
# ==============================================================================
APPROVED_PRODUCT_COMPANIES = {
    # Big Tech, Cloud & Semiconductors (Bengaluru & Chennai)
    "amazon", "microsoft", "google", "apple", "meta", "netflix", "uber",
    "linkedin", "salesforce", "servicenow", "adobe", "oracle", "cisco",
    "nvidia", "qualcomm", "vmware", "broadcom", "netapp", "splunk",
    "snowflake", "datadog", "new relic", "amd", "micron", "samsung r&d",
    "kla", "trimble", "genesys", "hewlett packard enterprise", "hpe",
    "arista", "juniper", "fortinet", "check point", "radware",
    # FinTech, Banking Tech, Credit & Quant
    "paypal", "intuit", "stripe", "phonepe", "razorpay", "cred", "groww",
    "zerodha", "visa", "mastercard", "american express", "goldman sachs",
    "morgan stanley", "jpmorgan", "wells fargo", "fidelity", "barclays",
    "bny mellon", "citi", "citibank", "societe generale", "ubs", "deutsche bank",
    "standard chartered", "hsbc", "transunion", "experian", "equifax",
    "d.e. shaw", "de shaw", "arcesium", "tower research", "plaid", "wise",
    "revolut", "billdesk", "juspay", "cashfree", "setu", "smallcase", "slice",
    "jupiter", "fi money", "bharatpe", "paytm", "pine labs", "toast",
    "coinbase", "robinhood", "apexx", "youtrip", "zeta", "perfios",
    # Consumer Internet, Mobility & Retail Tech
    "flipkart", "myntra", "swiggy", "zomato", "zepto", "blinkit", "meesho",
    "grab", "gojek", "ola", "makemytrip", "booking.com", "expedia", "agoda",
    "coupang", "airbnb", "walmart", "walmart global tech", "target", "tesco",
    "lowe's", "lowes", "udaan", "porter", "rapido", "ather energy",
    "urban company", "lenskart", "nykaa", "sharechat", "inmobi", "glance",
    "dailyhunt", "dream11", "games24x7", "skillz",
    # Enterprise SaaS, Data, HealthTech & Security (₹25L+ Tier)
    "atlassian", "databricks", "confluent", "rubrik", "cohesity", "nutanix",
    "palo alto networks", "crowdstrike", "zscaler", "okta", "sailpoint",
    "cyberark", "proofpoint", "ping identity", "netskope", "sentinelone",
    "druva", "wiz", "snyk", "abnormal", "nightfall", "safe security", "ivanti",
    "hid", "assa abloy", "harness", "postman", "browserstack", "freshworks",
    "chargebee", "kissflow", "rocketlane", "superops", "uniphore", "tekion",
    "sirion", "sprinklr", "thoughtspot", "alation", "informatica", "teradata",
    "autodesk", "rippling", "celonis", "yugabyte", "clickhouse", "singlestore",
    "mongodb", "cockroach labs", "elastic", "fivetran", "grafana labs",
    "gitlab", "hashicorp", "twilio", "cloudflare", "dropbox", "box",
    "docusign", "samsara", "figma", "moengage", "clevertap", "whatfix",
    "amagi", "mindtickle", "zenoti", "highradius", "darwinbox", "glean",
    "cohere", "anthropic", "openai", "scale ai", "guidewire", "athenahealth",
    "optum", "philips", "siemens healthineers", "ge healthcare", "nielsen",
    "acceldata", "exotel", "epsilon", "sabre", "amadeus",
}

HARD_BLOCK_TERMS = [
    "zoho", "staffing", "recruiting", "recruitment", "consultancy",
    "global solutions", "global services", "tcs", "infosys", "wipro",
    "cognizant", "accenture", "capgemini", "hcl", "deloitte", "ey", "pwc", "kpmg"
]

SKIP_TITLE_TERMS = [
    # Junior / Intern / Seniority Mismatches
    "intern", "internship", "fresher", "trainee", "junior", "entry level",
    "sde-1", "sde 1", "swe i", "director", "vp ", "vice president",
    "head of", "principal", "distinguished", "architect",
    # Frontend / Mobile / Full-Stack
    "frontend", "front-end", "full stack", "fullstack", "full-stack",
    "react", "angular", "ui/ux", "ios", "android", "flutter",
    # QA / SDET / Test
    "qa", "quality assurance", "sdet", "automation test", "manual test",
    "test engineer", "verification", "validation",
    # Database / Reliability / Infra / Ops / SRE (Non-Core Backend SWE)
    "database reliability", "dbre", "database engineer", "database administrator",
    "dba", "reliability engineer", "site reliability", "sre", "devops",
    "devsecops", "secops", "mlops", "infrastructure engineer", "infra engineer",
    "production engineer", "operations engineer", "systems administrator",
    "sysadmin", "release engineer", "build engineer", "network engineer",
    "security engineer", "cybersecurity",
    # Analytics / Support / Solutions / Low-Code / Hardware
    "data analyst", "business analyst", "analytics engineer", "bi engineer",
    "support engineer", "technical support", "solutions engineer",
    "sales engineer", "presales", "pre-sales", "field engineer",
    "implementation engineer", "deployment engineer", "customer engineer",
    "sap", "salesforce", "servicenow", ".net", "php", "ruby", "japanese",
    "firmware", "embedded", "hardware", "asic", "fpga"
]

TARGET_LOCATIONS = ("bengaluru", "bangalore", "chennai")

SEARCHES = [
    ("Senior Backend Engineer Java", "Bengaluru"),
    ("Senior Backend Engineer Java", "Chennai"),
    ("Backend Engineer Distributed Systems", "Bengaluru"),
    ("Backend Engineer Distributed Systems", "Chennai"),
    ("Software Engineer Backend Java", "Bengaluru"),
]

# Full-JD postings must match at least one core backend development keyword
CORE_BACKEND_RE = re.compile(
    r"\b(?:java|backend|back-end|microservices|restful|grpc|spring boot)\b",
    re.IGNORECASE,
)

KEYWORD_WEIGHTS = {
    "java": 3,
    "backend": 2,
    "distributed systems": 3,
    "apache spark": 3,
    "spark": 3,
    "iam": 3,
    "identity and access": 3,
    "rbac": 3,
    "authorization": 3,
    "concurrency": 3,
    "multithreading": 3,
    "thread safety": 3,
    "microservices": 3,
    "high throughput": 3,
    "high-throughput": 3,
    "batch processing": 3,
    "spring boot": 2,
    "kafka": 2,
    "redis": 2,
    "mysql": 2,
    "postgresql": 2,
    "postgres": 2,
    "pgvector": 2,
    "elasticsearch": 2,
    "hdfs": 2,
    "cqrs": 2,
    "event-driven": 2,
    "event driven": 2,
    "hexagonal": 2,
    "idempotent": 2,
    "protocol buffers": 2,
    "protobuf": 2,
    "docker": 2,
    "sql": 1,
    "rag": 2,
    "retrieval-augmented": 2,
    "langchain": 2,
    "langchain4j": 2,
    "multi-agent": 2,
    "llm": 2,
}

COMPILED_PATTERNS = {
    kw: (re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE), weight)
    for kw, weight in KEYWORD_WEIGHTS.items()
}

RANGE_EXP_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
MIN_EXP_RE = re.compile(
    r"\b(?:(?:minimum|min\.?|at least|experience|exp)\s*[:\-]?\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)|(\d{1,2})\s*\+\s*(?:years?|yrs?))\b",
    re.IGNORECASE,
)


def normalize_url(url: str) -> str:
    return (url or "").split("?")[0].rstrip("/").strip()


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    return re.sub(r"<[^>]+>", " ", text)


def build_linkedin_search_links(company: str) -> tuple[str, str, str]:
    """Builds 1-click LinkedIn People search URLs prioritizing Alumni -> Recruiters -> Backend Peers."""
    base = "https://www.linkedin.com/search/results/people/?keywords="
    c = company.strip()
    alum_q = quote(f'"{c}" ("Zoho" OR "Kumaraguru")')
    recruiter_q = quote(f'"{c}" ("Recruiter" OR "Talent Acquisition") ("Bengaluru" OR "Bangalore" OR "Chennai")')
    peer_q = quote(f'"{c}" ("Backend" OR "Software Engineer") ("Bengaluru" OR "Bangalore" OR "Chennai")')
    return base + alum_q, base + recruiter_q, base + peer_q


def is_target_location(loc: str) -> bool:
    low = (loc or "").lower()
    return any(city in low for city in TARGET_LOCATIONS)


def is_approved_product_company(company: str) -> bool:
    low = (company or "").lower().strip()
    if not low or any(bad in low for bad in HARD_BLOCK_TERMS):
        return False
    return any(
        re.search(rf"\b{re.escape(brand)}\b", low)
        for brand in APPROVED_PRODUCT_COMPANIES
    )


def check_experience_fit(title: str, desc: str, exp_field: str = ""):
    combined = f"{exp_field}\n{title}\n{desc}"
    target_labels = []
    saw_junior_only = False

    for low_s, high_s in RANGE_EXP_RE.findall(combined):
        low, high = int(low_s), int(high_s)
        if low >= 7:
            return False, ""
        if 3 <= low <= 6 and 4 <= high <= 8:
            target_labels.append(f"{low}-{high} yrs")
        elif high <= 3:
            saw_junior_only = True

    for g1, g2 in MIN_EXP_RE.findall(combined):
        val = int(g1 or g2)
        if val >= 7:
            return False, ""
        if 4 <= val <= 6:
            target_labels.append(f"{val}+ yrs")
        elif val <= 3:
            saw_junior_only = True

    if target_labels:
        seen = set()
        unique_labels = [x for x in target_labels if not (x in seen or seen.add(x))]
        return True, unique_labels[0]

    if saw_junior_only:
        return False, ""

    if not STRICT_REQUIRE_EXPLICIT_YOE:
        title_l = title.lower()
        if any(t in title_l for t in ["sde-2", "sde 2", "sde-3", "sde 3", "swe iii", "senior", "lead", "backend"]):
            return True, "Unspecified (Senior/Backend)"

    return False, ""


def score_role(company: str, title: str, loc: str, desc: str, url: str, source: str, exp_field: str = ""):
    title_lower = title.lower()
    if any(skip in title_lower for skip in SKIP_TITLE_TERMS):
        return None

    # Block standalone "Data Engineer" roles unless explicitly Backend-focused
    if "data engineer" in title_lower and "backend" not in title_lower:
        return None

    exp_ok, exp_label = check_experience_fit(title, desc, exp_field)
    if not exp_ok:
        return None

    # Require at least one core backend development keyword when full JD text is present
    if desc.strip() and not CORE_BACKEND_RE.search(f"{title}\n{desc}"):
        return None

    score = 0
    matched = []
    for kw, (pattern, weight) in COMPILED_PATTERNS.items():
        in_title = bool(pattern.search(title))
        in_desc = bool(pattern.search(desc)) if desc else False
        if in_title or in_desc:
            score += weight + (2 if in_title else 0)
            matched.append(kw.upper() if len(kw) <= 4 else kw.title())

    # Title-only LinkedIn rows lack full JD text, so require >= 4 pts there vs >= 6 pts with full JD
    min_score = 4 if not desc.strip() else 6
    if score < min_score:
        return None

    seen = set()
    unique_matched = [m for m in matched if not (m in seen or seen.add(m))]
    return {
        "score": score,
        "company": company,
        "title": title,
        "location": loc,
        "exp": exp_label,
        "tags": unique_matched[:6],
        "url": normalize_url(url),
        "source": source,
    }


# ==============================================================================
# DIRECT ATS FETCHERS
# ==============================================================================
def fetch_greenhouse(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json().get("jobs", []):
            loc = (job.get("location") or {}).get("name", "")
            if not is_target_location(loc):
                continue
            updated = job.get("updated_at")
            if updated:
                dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            title = job.get("title", "")
            desc = strip_html(job.get("content", ""))
            job_url = job.get("absolute_url", "")
            scored = score_role(company, title, loc, desc, job_url, "Direct Career")
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_lever(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json():
            loc = (job.get("categories") or {}).get("location", "")
            if not is_target_location(loc):
                continue
            created_ms = job.get("createdAt")
            if created_ms:
                dt = datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc)
                if dt < cutoff:
                    continue
            title = job.get("text", "")
            desc = strip_html(job.get("descriptionPlain") or job.get("description", ""))
            job_url = job.get("hostedUrl", "")
            scored = score_role(company, title, loc, desc, job_url, "Direct Career")
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_ashby(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json().get("jobs", []):
            loc = job.get("location", "")
            if not is_target_location(loc):
                continue
            pub = job.get("publishedAt")
            if pub:
                dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            title = job.get("title", "")
            desc = strip_html(job.get("descriptionPlain") or job.get("descriptionHtml", ""))
            job_url = job.get("jobUrl", "")
            scored = score_role(company, title, loc, desc, job_url, "Direct Career")
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_all_direct_careers() -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=DIRECT_CAREER_MAX_AGE_HOURS)
    results = []
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = []
        for comp, slug in GREENHOUSE_BOARDS.items():
            futures.append(pool.submit(fetch_greenhouse, comp, slug, cutoff))
        for comp, slug in LEVER_BOARDS.items():
            futures.append(pool.submit(fetch_lever, comp, slug, cutoff))
        for comp, slug in ASHBY_BOARDS.items():
            futures.append(pool.submit(fetch_ashby, comp, slug, cutoff))

        for fut in as_completed(futures):
            results.extend(fut.result())
    print(f"Direct career portals matched: {len(results)}")
    return results


# ==============================================================================
# ALLOWLISTED JOBSPY FETCHER (Naukri w/ descriptions + LinkedIn title-only)
# ==============================================================================
def fetch_allowlisted_boards() -> list[dict]:
    frames = []
    board_configs = [
        (["naukri"], True),
        (["linkedin"], False),
    ]
    for sites, get_desc in board_configs:
        for term, loc in SEARCHES:
            try:
                df = scrape_jobs(
                    site_name=sites,
                    search_term=term,
                    location=loc,
                    results_wanted=20,
                    hours_old=48,
                    fetch_description=get_desc,
                )
                if not df.empty:
                    frames.append(df)
            except Exception as e:
                print(f"Error scraping {sites} '{term}' in {loc}: {e}")
            time.sleep(2.0)

    if not frames:
        print("Job boards matched: 0")
        return []

    jobs = pd.concat(frames, ignore_index=True)
    jobs = jobs.drop_duplicates(subset=["job_url"])

    hits = []
    for _, row in jobs.iterrows():
        company = "" if pd.isna(row.get("company")) else str(row.get("company")).strip()
        if not is_approved_product_company(company):
            continue

        title = "" if pd.isna(row.get("title")) else str(row.get("title")).strip()
        loc = "" if pd.isna(row.get("location")) else str(row.get("location")).strip()
        desc = "" if pd.isna(row.get("description")) else str(row.get("description")).strip()
        exp_field = "" if pd.isna(row.get("experience")) else str(row.get("experience")).strip()
        url = "" if pd.isna(row.get("job_url")) else str(row.get("job_url")).strip()
        site = "" if pd.isna(row.get("site")) else str(row.get("site")).strip().title()

        scored = score_role(company, title, loc, desc, url, site or "Job Board", exp_field)
        if scored:
            hits.append(scored)
    print(f"Allowlisted job boards matched: {len(hits)}")
    return hits


# ==============================================================================
# GOOGLE SHEETS SYNC (Deduplicates & Appends to `Applications` Tab)
# ==============================================================================
def get_sheets_worksheet():
    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    sheet_id = os.environ.get("JOB_TRACKER_SHEET_ID", "").strip()
    if not sa_json or not sheet_id:
        return None
    creds_dict = json.loads(sa_json)
    gc = gspread.service_account_from_dict(creds_dict)
    return gc.open_by_key(sheet_id).worksheet("Applications")


def sync_with_google_sheet(ranked_jobs: list[dict]) -> tuple[list[dict], str]:
    try:
        worksheet = get_sheets_worksheet()
        if worksheet is None:
            print("Google Sheets secrets missing.")
            return ranked_jobs, " • Sheet skipped (missing secrets)"

        # Column E (index 5) is `Job Link`
        existing_links = {
            normalize_url(u)
            for u in worksheet.col_values(5)[1:]
            if u and u.strip()
        }
        print(f"Google Sheets connected ({len(existing_links)} existing rows in Applications).")

        new_jobs = [
            item for item in ranked_jobs
            if item["url"] and item["url"] not in existing_links
        ]

        if not new_jobs:
            print("No unseen links to append to Google Sheet.")
            return [], ""

        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
        rows_to_append = []
        for item in new_jobs:
            notes = f"[{item['source']}] Exp: {item['exp']} | Score: {item['score']} pts ({', '.join(item['tags'])})"
            rows_to_append.append([
                today_ist,          # Date Added
                item["company"],    # Company
                item["title"],      # Role Title
                item["location"],   # Location
                item["url"],        # Job Link
                "",                 # Resume PDF
                "",                 # Referrers Pinged
                "Shortlisted",      # Status
                today_ist,          # Last Updated
                notes,              # Notes / Next Action
            ])

        worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        print(f"Appended {len(rows_to_append)} new rows to Google Sheet.")
        return new_jobs, f" • Logged {len(rows_to_append)} to Sheet"

    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:120]}"
        print(f"Google Sheets sync failed: {err}")
        return ranked_jobs, f" • Sheet err ({html.escape(err)})"


def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=15,
    )


def main():
    direct_hits = fetch_all_direct_careers()
    board_hits = fetch_allowlisted_boards()

    # Deduplicate across sources, prioritizing Direct Career URLs
    combined = {}
    for item in direct_hits + board_hits:
        key = (item["company"].lower(), item["title"].lower())
        if key not in combined or item["source"] == "Direct Career":
            combined[key] = item

    ranked = sorted(combined.values(), key=lambda x: x["score"], reverse=True)[:30]
    new_jobs, sheet_badge = sync_with_google_sheet(ranked)

    if not new_jobs:
        send_telegram("No new unseen product backend roles (₹25L+ tier, 4–6 yrs) today.")
        return

    lines = [f"<b>Daily Product Backend Roles ({len(new_jobs)} new{sheet_badge})</b>\n"]

    for item in new_jobs:
        company = html.escape(item["company"])
        title = html.escape(item["title"])
        loc = html.escape(item["location"])
        exp = html.escape(item["exp"])
        source = html.escape(item["source"])
        tags = html.escape(", ".join(item["tags"]))
        link = item["url"]
        alum_link, recruiter_link, peer_link = build_linkedin_search_links(item["company"])

        lines.append(
            f"• <b>{company}</b> — {title} ({loc})\n"
            f"  <i>[{source}] Exp: {exp} | Match ({item['score']} pts): {tags}</i>\n"
            f"  <a href='{link}'>Apply / View JD</a>\n"
            f"  Referrals: <a href='{alum_link}'>Alums</a> • <a href='{recruiter_link}'>Recruiters</a> • <a href='{peer_link}'>Peers</a>"
        )

    msg = ""
    for line in lines:
        if len(msg) + len(line) > 3500:
            send_telegram(msg)
            msg = line + "\n\n"
        else:
            msg += line + "\n\n"
    if msg:
        send_telegram(msg)


if __name__ == "__main__":
    main()
