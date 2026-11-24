import os
import re
import time
import html
import requests
import pandas as pd
from jobspy import scrape_jobs

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Set to True to drop JDs that do not explicitly state a number of years.
# Set to False to also allow Senior/SDE-3/Lead titles when YoE is omitted.
STRICT_REQUIRE_EXPLICIT_YOE = True

# Consulting, staffing, and non-product firms to exclude
SKIP_COMPANIES = [
    "tcs", "tata consultancy", "infosys", "wipro", "cognizant", "accenture",
    "capgemini", "hcl", "tech mahindra", "deloitte", "ey", "pwc", "kpmg",
    "mathco", "mu sigma", "tiger analytics", "fractal", "ltimindtree",
    "mphasis", "persistent", "coforge", "ust", "zensar", "birlasoft",
    "staffing", "recruiting", "recruitment", "consultancy", "talent"
]

# Titles to exclude (wrong domain or mismatched seniority)
SKIP_TITLE_TERMS = [
    "intern", "internship", "fresher", "trainee", "junior", "entry level",
    "sde-1", "sde 1", "swe i", "frontend", "front-end", "react", "angular",
    "ui/ux", "ios", "android", "flutter", "qa", "quality assurance", "sdet",
    "automation test", "manual test", "devops", "site reliability", "sre",
    "data analyst", "business analyst", "sap", "salesforce", "servicenow",
    ".net", "php", "ruby", "director", "vp ", "vice president", "head of",
    "principal", "distinguished", "architect"
]

# Targeted search queries across Bengaluru & Chennai
SEARCHES = [
    ("Backend Engineer Java 4-6 years", "Bengaluru"),
    ("Backend Engineer Java 4-6 years", "Chennai"),
    ("Senior Backend Engineer Java", "Bengaluru"),
    ("Senior Backend Engineer Java", "Chennai"),
    ("Distributed Systems Backend Engineer", "Bengaluru"),
    ("Backend Engineer Spark Kafka", "Bengaluru"),
    ("IAM Security Backend Engineer", "Bengaluru"),
]

# Weighted keywords mapped directly from your resume
KEYWORD_WEIGHTS = {
    # Core stack & domain (+3 pts)
    "java": 3,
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

    # Architecture, databases & infra (+2 pts)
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

    # AI / LLM exposure (+2 pts)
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

# Regex patterns for experience extraction
RANGE_EXP_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
MIN_EXP_RE = re.compile(
    r"\b(?:(?:minimum|min\.?|at least|experience|exp)\s*[:\-]?\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)|(\d{1,2})\s*\+\s*(?:years?|yrs?))\b",
    re.IGNORECASE,
)


def clean_str(val) -> str:
    return "" if pd.isna(val) else str(val).strip()


def check_experience_fit(title: str, desc: str, exp_field: str):
    """
    Strictly validates experience around 4-6 years.
    Returns (is_fit: bool, label: str).
    """
    combined = f"{exp_field}\n{title}\n{desc}"

    target_labels = []
    saw_junior_only = False

    # 1. Inspect explicit ranges (e.g., "4-6 years", "3-5 yrs", "7-10 years")
    for low_s, high_s in RANGE_EXP_RE.findall(combined):
        low, high = int(low_s), int(high_s)
        if low >= 7:
            return False, ""  # Too senior
        if 3 <= low <= 6 and 4 <= high <= 8:
            target_labels.append(f"{low}-{high} yrs")
        elif high <= 3:
            saw_junior_only = True

    # 2. Inspect minimum/plus statements (e.g., "4+ years", "minimum 5 yrs", "7+ years")
    for g1, g2 in MIN_EXP_RE.findall(combined):
        val = int(g1 or g2)
        if val >= 7:
            return False, ""  # Too senior
        if 4 <= val <= 6:
            target_labels.append(f"{val}+ yrs")
        elif val <= 3:
            saw_junior_only = True

    if target_labels:
        # Deduplicate preserving order
        seen = set()
        unique_labels = [x for x in target_labels if not (x in seen or seen.add(x))]
        return True, unique_labels[0]

    if saw_junior_only:
        return False, ""

    # 3. Fallback when JD omits numeric years completely
    if not STRICT_REQUIRE_EXPLICIT_YOE:
        title_l = title.lower()
        if any(t in title_l for t in ["sde-2", "sde 2", "sde-3", "sde 3", "swe iii", "senior", "lead"]):
            return True, "Unspecified (Title Fit)"

    return False, ""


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


def evaluate_job(row):
    title = clean_str(row.get("title"))
    company = clean_str(row.get("company"))
    desc = clean_str(row.get("description"))
    exp_field = clean_str(row.get("experience"))

    title_lower = title.lower()
    company_lower = company.lower()

    if any(skip in company_lower for skip in SKIP_COMPANIES):
        return 0, [], ""

    if any(skip in title_lower for skip in SKIP_TITLE_TERMS):
        return 0, [], ""

    exp_ok, exp_label = check_experience_fit(title, desc, exp_field)
    if not exp_ok:
        return 0, [], ""

    score = 0
    matched = []

    for kw, (pattern, weight) in COMPILED_PATTERNS.items():
        in_title = bool(pattern.search(title))
        in_desc = bool(pattern.search(desc))

        if in_title or in_desc:
            score += weight + (2 if in_title else 0)
            matched.append(kw.upper() if len(kw) <= 4 else kw.title())

    seen = set()
    unique_matched = [m for m in matched if not (m in seen or seen.add(m))]
    return score, unique_matched[:6], exp_label


def main():
    frames = []
    for term, loc in SEARCHES:
        try:
            df = scrape_jobs(
                site_name=["linkedin", "indeed", "naukri"],
                search_term=term,
                location=loc,
                results_wanted=12,
                hours_old=24,
                country_indeed="India",
                fetch_description=True,
            )
            if not df.empty:
                frames.append(df)
        except Exception as e:
            print(f"Error scraping '{term}' in {loc}: {e}")
        time.sleep(3)

    if not frames:
        send_telegram("No new matching jobs found in the last 24h.")
        return

    jobs = pd.concat(frames, ignore_index=True)
    jobs = jobs.drop_duplicates(subset=["job_url"])
    jobs = jobs.drop_duplicates(subset=["company", "title"])

    scored_rows = []
    for _, row in jobs.iterrows():
        score, tags, exp_label = evaluate_job(row)
        if score >= 5:
            scored_rows.append((score, tags, exp_label, row))

    if not scored_rows:
        send_telegram("No 4–6 yr backend product roles matched your stack in the last 24h.")
        return

    scored_rows.sort(key=lambda x: x[0], reverse=True)
    top_jobs = scored_rows[:20]

    lines = [f"<b>Daily 4–6 Yr Backend Roles ({len(top_jobs)} hits)</b>\n"]
    for score, tags, exp_label, row in top_jobs:
        title = html.escape(clean_str(row.get("title")) or "Role")
        company = html.escape(clean_str(row.get("company")) or "Unknown")
        loc = html.escape(clean_str(row.get("location")))
        link = clean_str(row.get("job_url"))
        tag_str = html.escape(", ".join(tags))

        lines.append(
            f"• <b>{company}</b> — {title} ({loc})\n"
            f"  <i>Exp: {html.escape(exp_label)} | Match ({score} pts): {tag_str}</i>\n"
            f"  <a href='{link}'>Apply / View JD</a>"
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
