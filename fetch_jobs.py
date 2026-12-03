import os
import re
import json
import time
import html
import subprocess
from pathlib import Path
from urllib.parse import quote
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, as_completed

# Bypass shell/system HTTP proxies before importing network/GenAI libraries
for proxy_var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(proxy_var, None)

import requests
import pandas as pd
import gspread
from bs4 import BeautifulSoup
from jobspy import scrape_jobs
from pypdf import PdfReader
from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_FILE = BASE_DIR / "resume.typ"
SCRATCHPAD_FILE = BASE_DIR / "master_bullets.md"
BUILD_DIR = BASE_DIR / ".build"

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]

# 7 days for direct ATS portals (Google Sheet deduplicates already-seen URLs)
DIRECT_CAREER_MAX_AGE_HOURS = 168
STRICT_REQUIRE_EXPLICIT_YOE = False
MAX_LINKEDIN_JD_FETCHES_PER_RUN = 18

# ==============================================================================
# 1. DIRECT CAREER SITE SLUGS (Greenhouse, Lever, Ashby, SmartRecruiters)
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
    # Security & Identity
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
    "project44": "project44",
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
    "Zapier": "zapier",
}

SMARTRECRUITERS_BOARDS = {
    "Visa": "Visa",
    "ServiceNow": "ServiceNow",
    "Adobe": "Adobe",
    "Western Digital": "WesternDigital",
    "Experian": "Experian",
    "Equifax": "Equifax",
    "Nielsen": "Nielsen",
    "Baxter": "Baxter",
    "Arcesium": "Arcesium",
}

APPROVED_PRODUCT_COMPANIES = {
    "amazon", "microsoft", "google", "apple", "meta", "netflix", "uber",
    "linkedin", "salesforce", "servicenow", "adobe", "oracle", "cisco",
    "nvidia", "qualcomm", "vmware", "broadcom", "netapp", "splunk",
    "snowflake", "datadog", "new relic", "amd", "micron", "samsung r&d",
    "kla", "trimble", "genesys", "hewlett packard enterprise", "hpe",
    "arista", "juniper", "fortinet", "check point", "radware",
    "paypal", "intuit", "stripe", "phonepe", "razorpay", "cred", "groww",
    "zerodha", "visa", "mastercard", "american express", "goldman sachs",
    "morgan stanley", "jpmorgan", "jpmorganchase", "wells fargo", "fidelity",
    "barclays", "bny mellon", "bny", "citi", "citibank", "societe generale",
    "ubs", "deutsche bank", "standard chartered", "hsbc", "transunion",
    "experian", "equifax", "d.e. shaw", "de shaw", "arcesium",
    "tower research", "plaid", "wise", "revolut", "billdesk", "juspay",
    "cashfree", "setu", "smallcase", "slice", "jupiter", "fi money",
    "bharatpe", "paytm", "pine labs", "toast", "coinbase", "robinhood",
    "apexx", "youtrip", "zeta", "perfios", "navis", "wayfair",
    "flipkart", "myntra", "swiggy", "zomato", "zepto", "blinkit", "meesho",
    "grab", "gojek", "ola", "makemytrip", "booking.com", "expedia", "agoda",
    "coupang", "airbnb", "walmart", "walmart global tech", "target", "tesco",
    "lowe's", "lowes", "udaan", "porter", "rapido", "ather energy",
    "urban company", "lenskart", "nykaa", "sharechat", "inmobi", "glance",
    "dailyhunt", "dream11", "games24x7", "skillz",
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
    "acceldata", "exotel", "epsilon", "sabre", "amadeus", "project44",
}

HARD_BLOCK_TERMS = [
    "zoho", "staffing", "recruiting", "recruitment", "consultancy",
    "global solutions", "global services", "tcs", "infosys", "wipro",
    "cognizant", "accenture", "capgemini", "hcl", "deloitte", "ey", "pwc", "kpmg"
]

SKIP_TITLE_TERMS = [
    "intern", "internship", "fresher", "trainee", "junior", "entry level",
    "sde-1", "sde 1", "swe i", "director", "vp ", "vice president",
    "head of", "principal", "distinguished", "architect",
    "frontend", "front-end", "full stack", "fullstack", "full-stack",
    "react", "angular", "ui/ux", "ios", "android", "flutter",
    "qa", "quality assurance", "sdet", "automation test", "manual test",
    "test engineer", "verification", "validation",
    "database reliability", "dbre", "database engineer", "database administrator",
    "dba", "reliability engineer", "site reliability", "sre", "devops",
    "devsecops", "secops", "mlops", "infrastructure engineer", "infra engineer",
    "production engineer", "operations engineer", "systems administrator",
    "sysadmin", "release engineer", "build engineer", "network engineer",
    "security engineer", "cybersecurity",
    "data analyst", "business analyst", "analytics engineer", "bi engineer",
    "support engineer", "technical support", "solutions engineer",
    "sales engineer", "presales", "pre-sales", "field engineer",
    "implementation engineer", "deployment engineer", "customer engineer",
    "sap", "salesforce", "servicenow", ".net", "php", "ruby", "japanese",
    "firmware", "embedded", "hardware", "asic", "fpga"
]

TARGET_LOCATIONS = ("bengaluru", "bangalore", "chennai")

# Broader queries so
