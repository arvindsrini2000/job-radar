import os
import re
import time
import html
import requests
import pandas as pd
from jobspy import scrape_jobs

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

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
    "frontend", "front-end", "react", "angular", "ui/ux", "ios", "android",
    "flutter", "qa", "quality assurance", "sdet", "automation test", "manual test",
    "devops", "site reliability", "sre", "data analyst", "business analyst",
    "sap", "salesforce", "servicenow", ".net", "php", "ruby", "golang only",
    "director", "vp ", "vice president", "head of", "principal", "distinguished"
]

# Targeted search queries across Bengaluru & Chennai
SEARCHES = [
    ("Senior Backend Engineer Java", "Bengaluru"),
    ("Senior Backend Engineer Java", "Chennai"),
    ("Lead Backend Engineer Java", "Bengaluru"),
    ("Lead Backend Engineer Java", "Chennai"),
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

# Pre-compile regex word boundaries so 'java' never matches 'javascript'
COMPILED_PATTERNS = {
    kw: (re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE), weight)
    for kw, weight in KEYWORD_WEIGHTS.items()
}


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
    title = str(row.get("title") or "")
    company = str(row.get("company") or "")
    desc = str(row.get("description") or "")

    title_lower = title.lower()
    company_lower = company.lower()

    # 1. Exclude consulting/staffing firms
    if any(skip in company_lower for skip in SKIP_COMPANIES):
        return 0, []

    # 2. Exclude mismatched roles/seniority
    if any(skip in title_lower for skip in SKIP_TITLE_TERMS):
        return 0, []

    # 3. Skip roles explicitly demanding 8+ or 10+ years in the title/first lines
    if re.search(r"\b(8|9|10|11|12)\+?\s*(yrs|years)\b", desc[:600], re.IGNORECASE):
        return 0, []

    score = 0
    matched = []

    for kw, (pattern, weight) in COMPILED_PATTERNS.items():
        in_title = bool(pattern.search(title))
        in_desc = bool(pattern.search(desc))

        if in_title or in_desc:
            score += weight + (2 if in_title else 0)
            matched.append(kw.upper() if len(kw) <= 4 else kw.title())

    # Fallback: if LinkedIn didn't return a description but title is a strong backend fit
    if not desc.strip() and any(
        t in title_lower for t in ["backend", "distributed", "java", "platform"]
    ):
        score = max(score, 4)
        matched.append("Title Match")

    # Deduplicate matched tags while preserving order
    seen = set()
    unique_matched = [m for m in matched if not (m in seen or seen.add(m))]
    return score, unique_matched[:6]


def main():
    frames = []
    for term, loc in SEARCHES:
        try:
            df = scrape_jobs(
                site_name=["linkedin", "indeed", "naukri"],
                search_term=term,
                location=loc,
                results_wanted=10,
                hours_old=24,
                country_indeed="India",
                linkedin_fetch_description=True,
            )
            if not df.empty:
                frames.append(df)
        except Exception as e:
            print(f"Error scraping '{term}' in {loc}: {e}")
        time.sleep(3)  # Avoid IP rate limits across queries

    if not frames:
        send_telegram("No new matching jobs found in the last 24h.")
        return

    jobs = pd.concat(frames, ignore_index=True)
    jobs = jobs.drop_duplicates(subset=["job_url"])
    jobs = jobs.drop_duplicates(subset=["company", "title"])

    scored_rows = []
    for _, row in jobs.iterrows():
        score, tags = evaluate_job(row)
        # Require minimum score of 5 (at least 2 relevant resume keyword hits)
        if score >= 5:
            scored_rows.append((score, tags, row))

    if not scored_rows:
        send_telegram("No high-match product backend roles found in the last 24h.")
        return

    # Sort best keyword matches to the top
    scored_rows.sort(key=lambda x: x[0], reverse=True)
    top_jobs = scored_rows[:20]

    lines = [f"<b>Daily Resume-Matched Roles ({len(top_jobs)} hits)</b>\n"]
    for score, tags, row in top_jobs:
        title = html.escape(str(row.get("title", "Role")))
        company = html.escape(str(row.get("company", "Unknown")))
        loc = html.escape(str(row.get("location", "")))
        link = row.get("job_url", "")
        tag_str = html.escape(", ".join(tags))

        lines.append(
            f"• <b>{company}</b> — {title} ({loc})\n"
            f"  <i>Match ({score} pts): {tag_str}</i>\n"
            f"  <a href='{link}'>Apply / View JD</a>"
        )

    # Chunk messages cleanly under Telegram's 4096-character limit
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
