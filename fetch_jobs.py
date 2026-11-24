import os
import html
import requests
import pandas as pd
from jobspy import scrape_jobs

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# Companies/agencies to filter out
SKIP_KEYWORDS = [
    "tcs", "infosys", "wipro", "cognizant", "accenture", "capgemini",
    "hcl", "tech mahindra", "deloitte", "ey", "pwc", "kpmg", "mathco",
    "mu sigma", "tiger analytics", "fractal", "staffing", "recruiting"
]

SEARCHES = [
    ("Senior Backend Engineer Java", "Bengaluru"),
    ("Senior Backend Engineer Java", "Chennai"),
    ("Distributed Systems Engineer", "Bengaluru"),
]

def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    requests.post(url, json={
        "chat_id": CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }, timeout=15)

def main():
    frames = []
    for term, loc in SEARCHES:
        try:
            df = scrape_jobs(
                site_name=["linkedin", "indeed", "naukri"],
                search_term=term,
                location=loc,
                results_wanted=15,
                hours_old=24,
                country_indeed="India",
            )
            if not df.empty:
                frames.append(df)
        except Exception as e:
            print(f"Error scraping {term} in {loc}: {e}")

    if not frames:
        send_telegram("No new matching jobs found in the last 24h.")
        return

    jobs = pd.concat(frames, ignore_index=True)
    jobs = jobs.drop_duplicates(subset=["job_url"])

    # Filter out consulting/staffing firms
    def is_clean(row):
        comp = str(row.get("company", "")).lower()
        return not any(skip in comp for skip in SKIP_KEYWORDS)

    jobs = jobs[jobs.apply(is_clean, axis=1)].head(20)

    if jobs.empty:
        send_telegram("No filtered product jobs found in the last 24h.")
        return

    lines = ["<b>Daily Backend Roles (Last 24h)</b>\n"]
    for _, row in jobs.iterrows():
        title = html.escape(str(row.get("title", "Role")))
        company = html.escape(str(row.get("company", "Unknown")))
        loc = html.escape(str(row.get("location", "")))
        link = row.get("job_url", "")
        lines.append(f"• <b>{company}</b> — {title} ({loc})\n  <a href='{link}'>Apply / View JD</a>")

    # Send in chunks to stay under Telegram's 4096-char limit
    msg = ""
    for line in lines:
        if len(msg) + len(line) > 3500:
            send_telegram(msg)
            msg = line + "\n"
        else:
            msg += line + "\n"
    if msg:
        send_telegram(msg)

if __name__ == "__main__":
    main()
