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

# 30-day window for direct ATS portals & broader boards (Sheet deduplicates by career portal URL)
DIRECT_CAREER_MAX_AGE_DAYS = 30
BOARD_MAX_AGE_DAYS = 30
STRICT_REQUIRE_EXPLICIT_YOE = True
MAX_LINKEDIN_JD_FETCHES_PER_RUN = 18

DEFAULT_PROJECTS = [
    (
        "Second Brain RAG — Semantic Note Knowledge Engine",
        "https://github.com/arvindsrini2000/second-brain-rag",
        [
            "Built a note-taking RAG engine using Java, Spring Boot, LangChain4j, PostgreSQL (pgvector), and Docker, enabling semantic search and streaming AI chat over past notes.",
            "Implemented CommonMark AST Markdown chunking, PDF parsing, and sliding-window chat memory with word-by-word SSE streaming.",
        ],
    ),
]

# ==============================================================================
# 1. DIRECT CAREER SITE SLUGS (Greenhouse, Lever, Ashby, SmartRecruiters, Workday, Eightfold)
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
    "YipitData": "yipitdata",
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
    # High-Growth Series A–C AI, SaaS & DevTools Startups (BLR / Chennai / Remote)
    "Atomicwork": "atomicwork",
    "DevRev": "devrev",
    "Emergence AI": "emergenceai",
    "Eudia": "eudia",
    "Instead": "instead",
    "SuperApp": "superapp",
    "Karya": "karya",
    "AiDASH": "aidashinc",
    "Observe.AI": "observeai",
    "Kore.ai": "koreaiinc",
    "Cambridge Mobile Telematics": "cambridgemobiletelematics",
    "Zeta Global": "zetaglobal",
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
    "UnifyApps": "unifyapps",
    "Portkey": "portkey",
    "Qure.ai": "qureai",
    "Innovaccer": "innovaccer",
    "Cropin": "cropin",
    "SatSure": "satsure",
    "Netradyne": "netradyne",
    "Detect Technologies": "detecttechnologies",
    "Gnani.ai": "gnaniai",
    "CoRover": "corover",
    # FinTech, Quant & Global Consumer Internet
    "Tower Research Capital": "towerresearchcapital",
    "OpenFX": "openfx",
    "Tide": "tide",
    "Eltropy": "eltropyinc",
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
    "Sprinto": "sprinto",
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
    "Perfios": "perfios",
    "HyperVerge": "hyperverge",
}

ASHBY_BOARDS = {
    # High-Conviction Series A–C & AI Startups (Bengaluru, Chennai & India Remote)
    "AiPrise": "aiprise",
    "Oscilar": "oscilar",
    "Level AI": "level-ai",
    "SigNoz": "SigNoz",
    "Atlan": "atlan",
    "Lyric": "lyric",
    "CodeRabbit": "coderabbit",
    "Aspora": "aspora",
    "Lyzr": "lyzr",
    "Rox": "Rox-Data-Corp",
    "Granica": "granica",
    "Broccoli AI": "broccoli",
    "Smallest AI": "smallest",
    "Avoca": "avoca",
    "Coram AI": "coram-ai",
    "Rezolv AI": "rezolv",
    "Refold AI": "refoldai",
    "Outmarket AI": "outmarket",
    "BJAK": "bjakcareer",
    "Novo": "novo",
    "Certa": "certa",
    "SpotDraft": "spotdraft",
    "Bureau": "bureau",
    "NuPlay (Nurix AI)": "Meraki-Labs",
    "Bolna AI": "bolna",
    "Reacher": "reacher",
    "Secfix": "secfix",
    "Abnormal AI": "Abnormal.ai",
    "Composio": "composio",
    "Sarvam AI": "sarvam",
    "Ema": "ema",
    "Harvey": "harvey",
    "LangChain": "langchain",
    "Cognition": "cognition",
    "Pear VC (Oodle & Portfolio)": "pear-vc",
    "Tekion": "Tekion",
    "APEXX Global": "apexx",
    "Cerebras": "cerebras",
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
    # Added from 2026 Series A–C Bengaluru/Chennai/Remote search
    "Hinge Health": "hinge-health",
    "Emergent": "emergent",
    "Simplismart": "simplismart",
    "Ringg AI": "ringg-ai",
    "RapidCanvas": "rapidcanvas",
    "Nava (Kluisz)": "nava",
    "Krutrim": "krutrim",
    "Neysa": "neysa",
    "Rocket": "rocket",
    "SpeakX": "speakx",
    "Seekho": "seekho",
    "Genloop": "genloop",
    "Shodh AI": "shodhai",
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

# Format: "Company": (tenant, wd_cluster, career_site_id)
WORKDAY_BOARDS = {
    "Salesforce": ("salesforce", "wd12", "External_Career_Site"),
    "NVIDIA": ("nvidia", "wd5", "NVIDIAExternalCareerSite"),
    "PayPal": ("paypal", "wd1", "jobs"),
    "Walmart": ("walmart", "wd5", "WalmartExternal"),
    "Workday": ("workday", "wd5", "Workday"),
    "Mastercard": ("mastercard", "wd1", "CorporateCareers"),
    "Target": ("target", "wd5", "targetcareers"),
    "Autodesk": ("autodesk", "wd1", "Ext"),
    "Fidelity": ("fmr", "wd1", "FidelityCareers"),
    "Dell": ("dell", "wd1", "External"),
    "Thomson Reuters": ("thomsonreuters", "wd5", "External_Career_Site"),
    "S&P Global": ("spgi", "wd5", "SPGI_Careers"),
    "Broadcom": ("broadcom", "wd1", "External_Career"),
    "Cadence": ("cadence", "wd1", "External_Careers"),
    "Synopsys": ("synopsys", "wd5", "External_Careers"),
    "Cisco": ("cisco", "wd5", "Cisco_Careers"),
    "HP": ("hp", "wd5", "ExternalCareerSite"),
    "GE HealthCare": ("gehc", "wd5", "GEHealthCare"),
    "Intel": ("intel", "wd1", "External"),
}

# Format: "Company": (base_url, domain)
EIGHTFOLD_BOARDS = {
    "American Express": ("https://aexp.eightfold.ai", "aexp.com"),
}

# Maps known startups to their current stage for the Google Sheet "Company Type" column
COMPANY_STAGE_MAP = {
    # Series A / Seed+ High-Conviction Startups
    "aiprise": "Startup (Series A)",
    "oscilar": "Startup (Series A)",
    "signoz": "Startup (Series A)",
    "lyzr": "Startup (Series A)",
    "bolna ai": "Startup (Series A)",
    "bolna": "Startup (Series A)",
    "reacher": "Startup (Series A)",
    "secfix": "Startup (Series A)",
    "composio": "Startup (Series A)",
    "nuplay": "Startup (Series A)",
    "nurix": "Startup (Series A)",
    "smallest ai": "Startup (Series A)",
    "smallest": "Startup (Series A)",
    "avoca": "Startup (Series A)",
    "broccoli ai": "Startup (Series A)",
    "broccoli": "Startup (Series A)",
    "rezolv ai": "Startup (Series A)",
    "rezolv": "Startup (Series A)",
    "refold ai": "Startup (Series A)",
    "outmarket ai": "Startup (Series A)",
    "outmarket": "Startup (Series A)",
    "eudia": "Startup (Series A)",
    "instead": "Startup (Series A)",
    "superapp": "Startup (Series A)",
    "karya": "Startup (Series A)",
    "openfx": "Startup (Series A)",
    "pear vc": "Startup (Series A)",
    "oodle": "Startup (Series A)",
    "ema": "Startup (Series A)",
    "ringg ai": "Startup (Series A)",
    "nava": "Startup (Series A)",
    "kluisz": "Startup (Series A)",
    "onfinance ai": "Startup (Series A)",
    "alma": "Startup (Series A)",
    "johnaic": "Startup (Series A)",
    "different": "Startup (Series A)",
    "kula": "Startup (Series A)",
    "toplyne": "Startup (Series A)",
    "decentro": "Startup (Series A)",
    "finbox": "Startup (Series A)",
    "neysa": "Startup (Series A)",
    "krutrim": "Startup (Series A)",
    "gobblecube": "Startup (Series A)",
    "sahi": "Startup (Series A)",
    "wizcommerce": "Startup (Series A)",
    "portkey": "Startup (Series A)",
    "genloop": "Startup (Series A)",
    "shodh ai": "Startup (Series A)",
    "gnani.ai": "Startup (Series A)",
    "corover": "Startup (Series A)",
    # Series B Startups
    "sarvam ai": "Startup (Series B / Unicorn)",
    "sarvam": "Startup (Series B / Unicorn)",
    "simplismart": "Startup (Series B)",
    "rapidcanvas": "Startup (Series B)",
    "coderabbit": "Startup (Series B)",
    "aspora": "Startup (Series B)",
    "rox": "Startup (Series B)",
    "granica": "Startup (Series B)",
    "lyric": "Startup (Series B)",
    "coram ai": "Startup (Series B)",
    "atomicwork": "Startup (Series B)",
    "emergence ai": "Startup (Series B)",
    "certa": "Startup (Series B)",
    "spotdraft": "Startup (Series B)",
    "bureau": "Startup (Series B)",
    "sprinto": "Startup (Series B)",
    "scrut": "Startup (Series B)",
    "superops": "Startup (Series B)",
    "everstage": "Startup (Series B)",
    "hyperverge": "Startup (Series B)",
    "acceldata": "Startup (Series B)",
    "safe security": "Startup (Series B)",
    "airbyte": "Startup (Series B)",
    "qdrant": "Startup (Series B)",
    "weaviate": "Startup (Series B)",
    "neon": "Startup (Series B)",
    "setu": "Startup (Series B)",
    "apexx": "Startup (Series B)",
    "eltropy": "Startup (Series B)",
    "novo": "Startup (Series B)",
    "zolve": "Startup (Series B)",
    "unifyapps": "Startup (Series B)",
    "speakx": "Startup (Series B)",
    "seekho": "Startup (Series B)",
    # Series C+ / Late-Stage Startups
    "emergent": "Startup (Series C+ / Unicorn)",
    "rocketlane": "Startup (Series C+)",
    "atlan": "Startup (Series C+)",
    "level ai": "Startup (Series C+)",
    "observe.ai": "Startup (Series C+)",
    "aidash": "Startup (Series C+)",
    "kore.ai": "Startup (Series C+)",
    "tide": "Startup (Series C+)",
    "bjak": "Startup (Series C+)",
    "langchain": "Startup (Series C+)",
    "cognition": "Startup (Series C+)",
    "yipitdata": "Startup (Series C+)",
    "devrev": "Startup (Series C+)",
    "tekion": "Startup (Series C+)",
    "harvey": "Startup (Series C+)",
    "linear": "Startup (Series C+)",
    "perplexity": "Startup (Series C+)",
    "vanta": "Startup (Series C+)",
    "retool": "Startup (Series C+)",
    "pinecone": "Startup (Series C+)",
    "supabase": "Startup (Series C+)",
    "cursor": "Startup (Series C+)",
    "elevenlabs": "Startup (Series C+)",
    "crusoe": "Startup (Series C+)",
    "anyscale": "Startup (Series C+)",
    "cohere": "Startup (Series C+)",
    "temporal": "Startup (Series C+)",
    "clickhouse": "Startup (Series C+)",
    "yugabyte": "Startup (Series C+)",
    "cockroach labs": "Startup (Series C+)",
    "fivetran": "Startup (Series C+)",
    "starburst": "Startup (Series C+)",
    "dremio": "Startup (Series C+)",
    "hasura": "Startup (Series C+)",
    "juspay": "Startup (Series C+)",
    "cashfree": "Startup (Series C+)",
    "slice": "Startup (Series C+)",
    "smallcase": "Startup (Series C+)",
    "jupiter": "Startup (Series C+)",
    "fi money": "Startup (Series C+)",
    "moengage": "Startup (Series C+)",
    "clevertap": "Startup (Series C+)",
    "whatfix": "Startup (Series C+)",
    "amagi": "Startup (Series C+)",
    "mindtickle": "Startup (Series C+)",
    "darwinbox": "Startup (Series C+)",
    "exotel": "Startup (Series C+)",
    "leadsquared": "Startup (Series C+)",
    "contentstack": "Startup (Series C+)",
    "kissflow": "Startup (Series C+)",
    "uniphore": "Startup (Series C+)",
    "sirion": "Startup (Series C+)",
    "abnormal": "Startup (Series C+)",
    "wiz": "Startup (Series C+)",
    "snyk": "Startup (Series C+)",
    "harness": "Startup (Series C+)",
    "grafana labs": "Startup (Series C+)",
    "launchdarkly": "Startup (Series C+)",
    "6sense": "Startup (Series C+)",
    "project44": "Startup (Series C+)",
    "perfios": "Startup (Series C+)",
    "zeta": "Startup (Series C+)",
    "hinge health": "Startup (Series C+)",
    "qure.ai": "Startup (Series C+)",
    "innovaccer": "Startup (Series C+)",
    "cropin": "Startup (Series C+)",
    "satsure": "Startup (Series C+)",
    "netradyne": "Startup (Series C+)",
    "detect technologies": "Startup (Series C+)",
    # Growth / Unicorn Startups
    "glean": "Startup (Growth)",
    "rippling": "Startup (Growth)",
    "ramp": "Startup (Growth)",
    "deel": "Startup (Growth)",
    "notion": "Startup (Growth)",
    "stripe": "Startup (Growth)",
    "databricks": "Startup (Growth)",
    "postman": "Startup (Growth)",
    "browserstack": "Startup (Growth)",
    "chargebee": "Startup (Growth)",
    "razorpay": "Startup (Growth)",
    "phonepe": "Startup (Growth)",
    "cred": "Startup (Growth)",
    "groww": "Startup (Growth)",
    "zerodha": "Startup (Growth)",
    "zepto": "Startup (Growth)",
    "meesho": "Startup (Growth)",
    "swiggy": "Startup (Growth)",
    "zomato": "Startup (Growth)",
    "porter": "Startup (Growth)",
    "rapido": "Startup (Growth)",
    "urban company": "Startup (Growth)",
    "lenskart": "Startup (Growth)",
    "sharechat": "Startup (Growth)",
    "dream11": "Startup (Growth)",
    "scale ai": "Startup (Growth)",
    "anthropic": "Startup (Growth)",
    "openai": "Startup (Growth)",
    "cerebras": "Startup (Growth)",
    "figma": "Startup (Growth)",
}

# Approximate India SDE-2 / Mid-Senior (4–5 yrs) TC market benchmarks used ONLY when
# a posting does not publish explicit compensation in its ATS payload or JD text.
COMPANY_CTC_MAP = {
    "databricks": "~₹50L–₹75L [Est.]",
    "stripe": "~₹50L–₹75L [Est.]",
    "google": "~₹48L–₹70L [Est.]",
    "meta": "~₹50L–₹75L [Est.]",
    "coinbase": "~₹50L–₹70L [Est.]",
    "confluent": "~₹45L–₹65L [Est.]",
    "rubrik": "~₹48L–₹70L [Est.]",
    "cohesity": "~₹42L–₹60L [Est.]",
    "glean": "~₹50L–₹75L [Est.]",
    "rippling": "~₹45L–₹68L [Est.]",
    "uber": "~₹45L–₹65L [Est.]",
    "linkedin": "~₹45L–₹65L [Est.]",
    "airbnb": "~₹50L–₹70L [Est.]",
    "doordash": "~₹45L–₹65L [Est.]",
    "snowflake": "~₹45L–₹65L [Est.]",
    "datadog": "~₹42L–₹60L [Est.]",
    "anthropic": "~₹55L–₹85L [Est.]",
    "openai": "~₹55L–₹85L [Est.]",
    "cerebras": "~₹45L–₹65L [Est.]",
    "tower research": "~₹55L–₹85L [Est.]",
    "quadeye": "~₹55L–₹85L [Est.]",
    "d.e. shaw": "~₹45L–₹65L [Est.]",
    "de shaw": "~₹45L–₹65L [Est.]",
    "arcesium": "~₹40L–₹58L [Est.]",
    "atlassian": "~₹42L–₹60L [Est.]",
    "amazon": "~₹40L–₹58L [Est.]",
    "microsoft": "~₹38L–₹55L [Est.]",
    "apple": "~₹40L–₹58L [Est.]",
    "nvidia": "~₹40L–₹60L [Est.]",
    "salesforce": "~₹38L–₹55L [Est.]",
    "servicenow": "~₹35L–₹50L [Est.]",
    "adobe": "~₹35L–₹52L [Est.]",
    "intuit": "~₹38L–₹55L [Est.]",
    "paypal": "~₹32L–₹48L [Est.]",
    "walmart": "~₹32L–₹48L [Est.]",
    "flipkart": "~₹35L–₹50L [Est.]",
    "phonepe": "~₹38L–₹55L [Est.]",
    "razorpay": "~₹35L–₹50L [Est.]",
    "cred": "~₹40L–₹58L [Est.]",
    "groww": "~₹35L–₹50L [Est.]",
    "zepto": "~₹35L–₹52L [Est.]",
    "meesho": "~₹35L–₹50L [Est.]",
    "swiggy": "~₹32L–₹48L [Est.]",
    "zomato": "~₹35L–₹52L [Est.]",
    "postman": "~₹38L–₹55L [Est.]",
    "browserstack": "~₹35L–₹50L [Est.]",
    "harness": "~₹38L–₹55L [Est.]",
    "nutanix": "~₹35L–₹50L [Est.]",
    "zscaler": "~₹35L–₹50L [Est.]",
    "crowdstrike": "~₹38L–₹55L [Est.]",
    "okta": "~₹38L–₹55L [Est.]",
    "cloudflare": "~₹38L–₹55L [Est.]",
    "mongodb": "~₹38L–₹55L [Est.]",
    "elastic": "~₹35L–₹50L [Est.]",
    "cockroach labs": "~₹42L–₹60L [Est.]",
    "yugabyte": "~₹38L–₹55L [Est.]",
    "clickhouse": "~₹42L–₹62L [Est.]",
    "tekion": "~₹35L–₹52L [Est.]",
    "devrev": "~₹38L–₹55L [Est.]",
    "sarvam": "~₹35L–₹55L [Est.]",
    "emergent": "~₹40L–₹65L [Est.]",
    "simplismart": "~₹32L–₹50L [Est.]",
    "rapidcanvas": "~₹30L–₹48L [Est.]",
    "hinge health": "~₹38L–₹56L [Est.]",
    "aiprise": "~₹30L–₹50L [Est.]",
    "oscilar": "~₹35L–₹48L [Est.]",
    "coderabbit": "~₹35L–₹55L [Est.]",
    "atlan": "~₹30L–₹45L [Est.]",
    "signoz": "~₹30L–₹48L [Est.]",
    "atomicwork": "~₹32L–₹48L [Est.]",
    "sprinto": "~₹30L–₹45L [Est.]",
    "spotdraft": "~₹28L–₹42L [Est.]",
    "certa": "~₹30L–₹45L [Est.]",
    "bureau": "~₹28L–₹42L [Est.]",
    "rocketlane": "~₹28L–₹42L [Est.]",
    "superops": "~₹26L–₹40L [Est.]",
    "chargebee": "~₹28L–₹42L [Est.]",
    "freshworks": "~₹25L–₹38L [Est.]",
    "juspay": "~₹30L–₹45L [Est.]",
    "cashfree": "~₹28L–₹42L [Est.]",
    "zeta": "~₹32L–₹48L [Est.]",
    "goldman sachs": "~₹32L–₹48L [Est.]",
    "morgan stanley": "~₹30L–₹45L [Est.]",
    "jpmorgan": "~₹28L–₹42L [Est.]",
    "visa": "~₹30L–₹44L [Est.]",
    "mastercard": "~₹28L–₹42L [Est.]",
    "cisco": "~₹28L–₹42L [Est.]",
    "oracle": "~₹30L–₹45L [Est.]",
    "sap": "~₹26L–₹38L [Est.]",
    "target": "~₹28L–₹40L [Est.]",
    "fidelity": "~₹24L–₹36L [Est.]",
    "moveinsync": "~₹20L–₹34L [Est.]",
}

STAGE_CTC_FALLBACK = {
    "Startup (Series A)": "~₹25L–₹45L [Stage Est.]",
    "Startup (Series B)": "~₹30L–₹50L [Stage Est.]",
    "Startup (Series B / Unicorn)": "~₹35L–₹55L [Stage Est.]",
    "Startup (Series C+)": "~₹32L–₹52L [Stage Est.]",
    "Startup (Series C+ / Unicorn)": "~₹38L–₹60L [Stage Est.]",
    "Startup (Growth)": "~₹35L–₹55L [Stage Est.]",
    "Startup (Funded)": "~₹26L–₹45L [Stage Est.]",
    "Enterprise / Product": "~₹25L–₹42L [Est.]",
}

APPROVED_PRODUCT_COMPANIES = {
    "amazon", "microsoft", "google", "apple", "meta", "netflix", "uber",
    "linkedin", "salesforce", "servicenow", "adobe", "oracle", "cisco",
    "nvidia", "qualcomm", "vmware", "broadcom", "netapp", "splunk",
    "snowflake", "datadog", "new relic", "amd", "micron", "samsung r&d",
    "samsung", "intel", "sap", "sap labs", "kla", "trimble", "genesys",
    "hewlett packard enterprise", "hpe", "hp", "dell", "honeywell",
    "arista", "juniper", "fortinet", "check point", "radware", "citrix",
    "synopsys", "cadence", "mediatek", "texas instruments", "veritas",
    "mathworks", "appdynamics", "workday", "adp", "mcafee", "thomson reuters",
    "s&p global", "snap", "snapchat", "twitter", "x corp", "disney+ hotstar",
    "hotstar", "media.net", "directi", "bookmyshow", "cambridge mobile telematics",
    "zeta global",
    "paypal", "intuit", "stripe", "phonepe", "razorpay", "cred", "groww",
    "zerodha", "visa", "mastercard", "american express", "goldman sachs",
    "morgan stanley", "jpmorgan", "jpmorganchase", "wells fargo", "fidelity",
    "bank of america", "barclays", "bny mellon", "bny", "citi", "citibank",
    "societe generale", "ubs", "deutsche bank", "standard chartered", "hsbc",
    "transunion", "experian", "equifax", "d.e. shaw", "de shaw", "arcesium",
    "tower research", "quadeye", "worldquant", "aqr", "aqr capital", "plaid", "wise",
    "revolut", "billdesk", "juspay", "cashfree", "setu", "smallcase", "slice",
    "jupiter", "fi money", "bharatpe", "paytm", "pine labs", "toast",
    "coinbase", "robinhood", "apexx", "youtrip", "zeta", "perfios", "navis",
    "wayfair", "finbox", "decentro", "openfx", "tide", "eltropy", "aspora",
    "bjak", "novo", "zolve", "rezolv", "sahi",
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
    "aiprise", "oscilar", "level ai", "signoz", "atlan", "lyric", "coderabbit",
    "lyzr", "rox", "granica", "broccoli", "smallest", "avoca", "coram ai",
    "refold ai", "outmarket", "certa", "spotdraft", "bureau",
    "nuplay", "nurix", "bolna", "reacher", "secfix", "composio", "devrev",
    "sarvam", "ema", "harvey", "sprinto", "atomicwork", "scrut", "everstage",
    "hyperverge", "simplismart", "neysa", "krutrim", "kula", "toplyne",
    "temporal", "airbyte", "starburst", "dremio", "hasura", "linear",
    "notion", "perplexity", "retool", "vanta", "pinecone", "weaviate",
    "qdrant", "neon", "supabase", "cursor", "elevenlabs", "crusoe", "zapier",
    "ramp", "deel", "anyscale", "cerebras", "emergence ai", "eudia", "instead",
    "superapp", "karya", "aidash", "observe.ai", "kore.ai",
    "yipitdata", "langchain", "cognition", "oodle", "wizcommerce", "gobblecube",
    "moveinsync", "emergent", "ringg ai", "nava", "kluisz", "rapidcanvas",
    "hinge health", "onfinance ai", "capillary", "alma", "johnaic", "different",
    "unifyapps", "portkey", "qure.ai", "innovaccer", "cropin", "satsure",
    "netradyne", "detect technologies", "gnani.ai", "corover", "genloop", "shodh ai",
}

HARD_BLOCK_TERMS = [
    "zoho", "staffing", "recruiting", "recruitment", "consultancy",
    "consulting", "placement", "manpower", "talent acquisition agency",
    "talent solutions", "hr services", "hiring partner", "headhunters",
    "global solutions", "global services", "it services", "outsourcing",
    "infotech", "bpo", "kpo",
    "tcs", "tata consultancy", "infosys", "wipro", "cognizant", "accenture",
    "capgemini", "hcl", "deloitte", "ey", "ernst & young", "pwc", "kpmg",
    "mindtree", "lti", "ltimindtree", "tech mahindra", "genpact", "mphasis",
    "birlasoft", "happiest minds", "ntt data", "luxoft", "dxc", "csc",
    "zs associates", "sapient", "publicis sapient", "amdocs", "capco",
    "impetus", "aon", "thoughtworks", "ibm", "mckinsey", "bcg", "bain",
    "persistent systems", "coforge", "hexaware", "cyient", "zensar",
    "sonata software", "virtusa", "epam", "globant", "ust global",
    "nagarro", "emids", "brillio", "fractal", "mu sigma", "tata elxsi",
    "l&t technology", "ltts", "kpit", "quest global", "altran",
    "sutherland", "teleperformance", "concentrix", "wns", "exl service",
    "talent management", "talent partners", "talent hub", "staffing agency",
    "recruitment agency", "employment services", "workforce solutions",
    "managed services", "digital transformation", "system integrator",
    "consulting partner", "spectrum talent", "bounteous", "maxridge",
    "simpliigence", "xebia", "ness digital", "valtech", "slalom", "endava",
    "gspann", "mindcurv", "alcor", "qburst", "net solutions", "turing.com",
    "uplers", "crossover", "toptal", "andela", "collabera", "teksystems",
    "randstad", "adecco", "manpowergroup", "quess", "teamlease", "kelly services",
    "michael page", "hays", "robert half", "allegis", "insight global",
    "harvey nash", "pyramid consulting", "artech", "apidel", "akraya",
    "kforce", "experis", "modis", "akkodis", "synechron", "citiustech",
    "harman connected", "cybage", "softura", "trigent", "valuelabs",
    "yash technologies", "mastek", "saksoft", "niit",
    "confidential", "leading client", "reputed client", "undisclosed",
    "naukri assist", "multiple clients", "client payroll",
    "gold partner", "silver partner", "platinum partner", "premier partner",
    "solutions partner", "cloud partner", "delivery partner",
    "certified partner", "partner network", "partner solutions",
    "enterprise services", "shared services",
    "atos", "eviden", "cgi", "sopra steria", "hashedin", "neudesic",
    "altimetrik", "encora", "globallogic", "prodapt", "photon",
    "aspire systems", "movate", "css corp", "indium", "quantiphi",
    "htc global", "gavs", "dexian", "disys", "colan infotech",
    "precision infomatic", "tekplay", "focusr", "r systems", "infobeans",
    "mresult", "tredence", "tiger analytics", "perficient", "xpheno",
    "abc consultants", "ciel hr", "acme services", "embarkgcc",
    "uniq technologies", "genxlead", "eximio", "kryptos", "inspace",
    "bu soft tech", "playpower labs", "turing",
]

SKIP_TITLE_TERMS = [
    "intern", "internship", "fresher", "trainee", "junior", "entry level",
    "new grad", "graduate engineer", "associate software", "sde-1", "sde 1",
    "sde i ", "swe-1", "swe 1", "swe i ", "engineer 1", "engineer i ",
    "staff", "senior staff", "principal", "distinguished", "fellow",
    "architect", "director", "vp ", "vice president", "head of",
    "engineering manager", "tech lead", "team lead", "lead engineer",
    "lead software engineer", "lead developer",
    "sde-4", "sde 4", "sde iv", "swe iv", "swe 4", "mts 3", "mts iii",
    "smts", "lmts", "pmts",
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
    "mulesoft", "pega", "aem", "sharepoint", "dynamics 365", "oracle erp",
    "oracle fusion", "oracle apps", "workday consultant", "workday integration",
    "consultant", "contract", "contractor", "freelance", "c2h", "part-time",
    "temporary", "firmware", "embedded", "hardware", "asic", "fpga",
]

TARGET_CITIES = ("bengaluru", "bangalore", "chennai")
REMOTE_HINTS = ("remote", "work from home", "wfh", "anywhere", "distributed")
NON_INDIA_REGION_RE = re.compile(
    r"\b(?:"
    r"u\.?s\.?a?\.?|united states|north america|canada|u\.?k\.?|united kingdom|"
    r"emea|europe|eu|latam|latin america|australia|new zealand|germany|france|"
    r"spain|poland|brazil|mexico|singapore|japan|ireland|netherlands|"
    r"san francisco|new york|austin|seattle|london|berlin|toronto|"
    r"pst|est|cst|pt/et|us-only|us only"
    r")\b",
    re.IGNORECASE,
)
US_WORK_AUTH_RE = re.compile(
    r"\b(?:must be (?:located|based) in the u\.?s\.?|united states only|u\.?s\.? work authorization|authorized to work in the united states)\b",
    re.IGNORECASE,
)

SERVICE_INDUSTRY_BLOCK_RE = re.compile(
    r"\b(?:"
    r"it services|information technology\s*(?:&|and)\s*services|"
    r"consulting|management consulting|business consulting|"
    r"recruitment|staffing|executive search|outsourcing|manpower|"
    r"bpo|kpo|bpm|ites|human resources|hr services|employment services|"
    r"workforce|managed services|digital marketing agency|agency"
    r")\b",
    re.IGNORECASE,
)

AGENCY_CONTRACT_JD_RE = re.compile(
    r"\b(?:"
    r"third[- ]party\s+payroll|"
    r"on\s+the\s+(?:rolls|payroll)\s+of|"
    r"contract[- ]to[- ]hire|\bc2h\b|"
    r"contract\s+basis|\b\d+\s+months?\s+extendable\b|"
    r"staff\s+augmentation|"
    r"for\s+our\s+(?:fortune\s+\d+\s+|leading\s+|end\s+)?client\b|"
    r"for\s+one\s+of\s+our\s+(?:fortune\s+\d+\s+|leading\s+|enterprise\s+|global\s+)?clients?\b|"
    r"hiring\s+for\s+(?:a|our|one\s+of\s+our)\s+(?:fortune\s+\d+\s+|leading\s+|enterprise\s+|global\s+)?clients?\b|"
    r"our\s+client\s+is\b|\bclient\s+of\b|"
    r"client['’]?s?\s+(?:site|location|office|payroll)|"
    r"at\s+client\s+(?:site|location)|"
    r"deploy(?:ed)?\s+(?:at|on)\s+client|"
    r"immediate\s+joiner(?:s)?\s+only|"
    r"notice\s+period\s*[:\-]?\s*0\s*(?:-|to)\s*(?:7|15)\s*days?"
    r")\b",
    re.IGNORECASE,
)

SERVICE_JD_BLOCK_RE = re.compile(
    r"\b(?:"
    r"it\s+services\s*(?:&|and)\s*consulting|"
    r"it\s+consult(?:ing|ancy)|technology\s+consult(?:ing|ancy)|"
    r"consulting\s+(?:services|firm|partner|company)|"
    r"digital\s+transformation\s*(?:services?|company|firm|partner)?|"
    r"(?:digital|software|product|cloud|data)\s+engineering\s+services?|"
    r"digital\s+product\s+engineering|"
    r"digital\s+business\s+enablement|"
    r"software\s+development\s+services?|"
    r"custom\s+application\s+development|"
    r"application\s+modernization\s+services?|"
    r"ai\s+services\s+(?:firm|company)|"
    r"(?:it|tech|technology|software|digital|ai|data|consulting|engineering|professional|managed|staffing|outsourcing|bpo|ites)\s+services?\s+(?:provider|firm|company)\b|"
    r"service[- ]based|"
    r"managed\s+services(?:\s+provider|\s+partner)?|"
    r"(?:salesforce|sap|oracle|servicenow|workday|aws|azure|gcp)\s+(?:consulting|implementation|delivery|cloud|gold|silver|certified)\s+partner|"
    r"(?:implementation|delivery|solutions|cloud|gold|silver|platinum)\s+partner|"
    r"systems?\s+integrat(?:ion|or)|"
    r"staffing\s+(?:solutions|services|firm|agency|company)|"
    r"manpower\s+(?:solutions|services|provider)|"
    r"recruitment\s+(?:agency|firm|partner|solutions)|"
    r"it\s+outsourcing|dedicated\s+(?:development|engineering)\s+(?:team|center|centre)|provide\s+dedicated\s+developers?|"
    r"offshore\s+development\s+center|\bodc\b|"
    r"global\s+delivery\s+center|\bgdc\b|"
    r"gcc\s+setup"
    r")\b",
    re.IGNORECASE,
)

BAD_JOB_TYPE_RE = re.compile(
    r"\b(?:contract|contractor|temporary|part[- ]?time|internship|freelance)\b",
    re.IGNORECASE,
)

NAUKRI_URL_EXP_RE = re.compile(r"-(\d{1,2})-to-(\d{1,2})-years?-", re.IGNORECASE)

STARTUP_SERIES_A_RE = re.compile(r"\b(?:series\s*a\b|seed[- ]?(?:stage|funded)\b|y\s*combinator\b|\byc\s*[wsf]\d{2}\b)", re.IGNORECASE)
STARTUP_SERIES_B_RE = re.compile(r"\bseries\s*b\b", re.IGNORECASE)
STARTUP_SERIES_C_RE = re.compile(r"\bseries\s*[c-f]\b", re.IGNORECASE)
STARTUP_VC_SIGNAL_RE = re.compile(
    r"\b(?:"
    r"series\s*[a-e]\b|y\s*combinator|\byc\s*[wsf]\d{2}\b|venture[- ]backed|"
    r"funded startup|fast[- ]growing startup|backed by\s+(?:sequoia|peak\s*xv|accel|lightspeed|"
    r"matrix|z47|elevation|khosla|general catalyst|nexus|blume|tiger global|bessemer|a16z|"
    r"andreessen|founders fund|norwest|vertex|3one4|chiratae|stellar|kalaari|insight partners)"
    r")\b",
    re.IGNORECASE,
)

SEARCHES = [
    ("SDE 2 Backend Java", "Bengaluru"),
    ("SDE 2 Backend Java", "Chennai"),
    ("Software Engineer II Backend", "Bengaluru"),
    ("Software Engineer II Backend", "Chennai"),
    ("Senior Software Engineer Backend Java", "Bengaluru"),
    ("Senior Software Engineer Backend Java", "Chennai"),
    ("Backend Engineer 3 to 6 years Java", "Bengaluru"),
    ("Backend Engineer Java Remote", "India"),
    ("Software Engineer Backend Remote", "India"),
    ("AI Platform Backend Engineer", "Bengaluru"),
    ("Apache Spark Java Backend", "Bengaluru"),
    ("Distributed Systems Engineer Java", "Bengaluru"),
    ("Startup Backend Engineer Java", "Bengaluru"),
    ("Startup Backend Engineer Java", "Chennai"),
]

INSTAHYRE_QUERIES = [
    ("Java", "Bangalore"),
    ("Java", "Chennai"),
    ("Java", "Work From Home"),
    ("Backend", "Bangalore"),
    ("Backend", "Work From Home"),
    ("Spring Boot", "Bangalore"),
    ("Distributed Systems", "Bangalore"),
    ("Apache Spark", "Bangalore"),
]

CORE_BACKEND_RE = re.compile(
    r"\b(?:java|backend|back-end|microservices|restful|grpc|spring boot|distributed systems|ai platform|agentic|llm infrastructure|data pipeline|apache spark)\b",
    re.IGNORECASE,
)

TITLE_ONLY_SWE_RE = re.compile(
    r"\b(?:backend|back-end|java|distributed|platform|systems|ai platform|software engineer\s*(?:2|ii|3|iii)|sde[\s-]*(?:2|ii|3|iii))\b",
    re.IGNORECASE,
)

KEYWORD_WEIGHTS = {
    "java": 3, "backend": 2, "distributed systems": 3, "apache spark": 3,
    "spark": 3, "rbac": 3, "authorization": 3, "concurrency": 3,
    "multithreading": 3, "thread safety": 3, "microservices": 3,
    "high throughput": 3, "high-throughput": 3, "batch processing": 3,
    "data pipeline": 3, "ai platform": 3, "agentic": 3,
    "spring boot": 2, "kafka": 2, "redis": 2, "mysql": 2,
    "postgresql": 2, "postgres": 2, "pgvector": 2, "elasticsearch": 2,
    "hdfs": 2, "cqrs": 2, "event-driven": 2, "event driven": 2,
    "hexagonal": 2, "idempotent": 2, "protocol buffers": 2, "protobuf": 2,
    "docker": 2, "sql": 1, "rag": 2, "retrieval-augmented": 2,
    "langchain": 2, "langchain4j": 2, "multi-agent": 2, "llm": 2,
}

COMPILED_PATTERNS = {
    kw: (re.compile(rf"\b{re.escape(kw)}\b", re.IGNORECASE), weight)
    for kw, weight in KEYWORD_WEIGHTS.items()
}

NOISE_YOE_RE = re.compile(
    r"\b\d{1,2}\s*\+?\s*(?:years?|yrs?)\s+(?:ago\b|(?:of\s+)?(?:history|experience in business|in the industry|serving|operating|strong track record)\b)",
    re.IGNORECASE,
)

RANGE_EXP_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)

SINGLE_EXP_RE = re.compile(
    r"\b(?:"
    r"(?:minimum|min\.?|at least|requires?|requiring|with|have)\s+(\d{1,2})\s*\+?\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*\+\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*(?:years?|yrs?)\s+(?:of\s+)?(?:professional|software|backend|relevant|hands-on|industry)?\s*(?:experience|exp)"
    r")\b",
    re.IGNORECASE,
)

LOOSE_SENIOR_RE = re.compile(
    r"\b([6-9]|[1-2]\d)\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)

INR_LPA_RANGE_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,2}(?:\.\d)?)\s*(?:l|lac|lacs|lakh|lakhs|lpa)?\s*(?:-|–|—|to)\s*(?:₹|rs\.?|inr)?\s*(\d{1,2}(?:\.\d)?)\s*(?:lpa|lakhs?|lacs?|l\b)",
    re.IGNORECASE,
)
INR_FULL_RANGE_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*(\d{1,2},\d{2},\d{3})\s*(?:-|–|—|to)\s*(?:₹|rs\.?|inr)?\s*(\d{1,2},\d{2},\d{3})",
    re.IGNORECASE,
)

# ==============================================================================
# 2. VERIFIED SKILL & SYNONYM INVENTORY (Zero-Hallucination Guardrails)
# ==============================================================================
CORE_VERIFIED_SKILLS = {
    "Java": ("Programming Languages", [r"\bjava\b", r"\bjvm\b", r"\bjdk\b", r"\bcore java\b"]),
    "SQL": ("Programming Languages", [r"\bsql\b", r"\brdbms\b", r"\brelational database(?:s)?\b", r"\bquery optimization\b"]),
    "Apache Spark": ("Frameworks & Platforms", [r"\b(?:apache\s+)?spark\b"]),
    "Apache Tomcat": ("Frameworks & Platforms", [r"\btomcat\b", r"\bservlet(?:s)?\b"]),
    "Protocol Buffers": ("Frameworks & Platforms", [r"\bprotocol buffers?\b", r"\bprotobuf\b"]),
    "MySQL": ("Databases & Storage", [r"\bmysql\b", r"\binnodb\b", r"\bacid\b", r"\btransactions?\b"]),
    "HDFS (ORC & MapFile)": ("Databases & Storage", [r"\bhdfs\b", r"\bhadoop\b", r"\borc\b", r"\bcolumnar\b", r"\bmapfile\b"]),
    "Distributed Systems": ("Architecture & Patterns", [r"\bdistributed systems?\b", r"\bscalab(?:le|ility)\b", r"\bfault[- ]toleran(?:t|ce)\b", r"\bhigh availability\b"]),
    "Backend Platform Development": ("Architecture & Patterns", [r"\bbackend\b", r"\bplatform\b", r"\bmicroservices?\b"]),
    "Idempotent API Design": ("Architecture & Patterns", [r"\bidempoten(?:t|cy)\b", r"\brest(?:ful)?\s*apis?\b", r"\bapi\s*design\b", r"\bzero[- ]downtime\b"]),
    "Event-Driven Architecture": ("Architecture & Patterns", [r"\bevent[- ]driven\b", r"\bbatch processing\b", r"\bdata pipeline(?:s)?\b"]),
    "DSL Design": ("Architecture & Patterns", [r"\bdsl\b", r"\bpolicy engine\b", r"\byaml\b"]),
    "RBAC": ("Architecture & Patterns", [r"\brbac\b", r"\biam\b", r"\bauthorization\b", r"\baccess control\b", r"\bacl\b"]),
    "Multi-tenant Architecture": ("Architecture & Patterns", [r"\bmulti[- ]tenant\b", r"\bsaas\b"]),
    "CQRS": ("Architecture & Patterns", [r"\bcqrs\b", r"\bread[- ]heavy\b"]),
    "Hexagonal Architecture": ("Architecture & Patterns", [r"\bhexagonal\b", r"\bclean architecture\b", r"\bports and adapters\b"]),
    "Git": ("Tools & Testing", [r"\bgit\b", r"\bgithub\b", r"\bcode review(?:s)?\b"]),
    "Maven": ("Tools & Testing", [r"\bmaven\b"]),
    "Ant": ("Tools & Testing", [r"\bant\b"]),
    "TestNG": ("Tools & Testing", [r"\btestng\b", r"\bunit test(?:ing|s)?\b", r"\bintegration test(?:ing|s)?\b"]),
    "JEXL": ("Tools & Testing", [r"\bjexl\b"]),
}

EXPOSURE_VERIFIED_SKILLS = {
    "Kafka": [r"\bkafka\b", r"\bmessage broker(?:s)?\b", r"\bstreaming\b", r"\bpub/?sub\b"],
    "PostgreSQL (pgvector)": [r"\bpostgres(?:ql)?\b", r"\bpgvector\b", r"\bvector\s*(?:db|database|search)\b"],
    "Spring Boot": [r"\bspring\s*boot\b", r"\bspring\b"],
    "Redis": [r"\bredis\b", r"\bcach(?:e|ing)\b", r"\bin-memory\b", r"\bdistributed cache\b"],
    "RAG": [r"\brag\b", r"\bretrieval[- ]augmented\b", r"\bsemantic search\b", r"\bllm(?:s)?\b", r"\bgenerative ai\b", r"\bgenai\b"],
    "LangChain4j": [r"\blangchain(?:4j)?\b", r"\bagentic\b", r"\bai agent(?:s)?\b", r"\bmulti-agent\b"],
    "Docker": [r"\bdocker\b", r"\bcontainer(?:s|ization|ized)?\b"],
}

COMMON_UNVERIFIED_TERMS = {
    "AWS": r"\baws\b|\bamazon web services\b",
    "GCP": r"\bgcp\b|\bgoogle cloud\b",
    "Azure": r"\bazure\b",
    "Kubernetes": r"\bkubernetes\b|\bk8s\b",
    "Golang": r"\bgolang\b|\bgo\b",
    "Python": r"\bpython\b",
    "Scala": r"\bscala\b",
    "gRPC": r"\bgrpc\b",
    "GraphQL": r"\bgraphql\b",
    "MongoDB": r"\bmongodb\b",
    "Cassandra": r"\bcassandra\b",
    "DynamoDB": r"\bdynamodb\b",
    "Elasticsearch": r"\belasticsearch\b|\bopensearch\b",
    "RabbitMQ": r"\brabbitmq\b",
    "Flink": r"\bflink\b",
    "Terraform": r"\bterraform\b",
}

DEFAULT_HEADLINE = "Backend Engineer"
DEFAULT_SUMMARY = (
    "Backend Engineer with 4+ years of experience designing, building, and operating "
    "production-grade distributed systems, backend platform services, and enterprise authorization "
    "frameworks. Proven track record of scaling mission-critical platforms for 10M+ users, "
    "monitoring performance and diagnostic metrics, and executing zero-downtime migrations. "
    "Hands-on backend experience utilizing Java and SQL, complemented by exposure to Spring Boot, "
    "Kafka, AI/LLM agent frameworks, and RAG vector search integration."
)
DEFAULT_SKILL_LINES = [
    "Programming Languages: Java, SQL",
    "Frameworks & Platforms: Apache Spark, Apache Tomcat, Protocol Buffers",
    "Databases & Storage: MySQL, HDFS (ORC & MapFile)",
    "Architecture & Patterns: Distributed Systems, Backend Platform Development, Idempotent API Design, Event-Driven Architecture, DSL Design, RBAC, Multi-tenant Architecture, CQRS, Hexagonal Architecture",
    "Tools & Testing: Git, Maven, Ant, TestNG, JEXL",
]
DEFAULT_EXPOSURE = [
    "Kafka", "PostgreSQL (pgvector)", "Spring Boot", "Redis", "RAG", "LangChain4j", "Docker"
]
DEFAULT_BULLETS = [
    "Mission-Critical Centralized Authorization Architecture: Drive technical design for a unified RBAC system serving as a security-critical access control gateway. Leveraged Hexagonal Architecture and CQRS to decouple backend logic and optimize read-heavy evaluations for complex enterprise scenarios.",
    "Server-Side Access Control Policy Engine: Co-designed the company's IAM Policy Language (IPL), a custom YAML-based DSL serving as the server-side ACL layer across backend APIs. Pre-validated policies via JEXL at build-time to eliminate runtime overhead and ensure rapid, reliable policy enforcement.",
    "High-Scale Identity Provisioning & Concurrency: Revamped Zoho's core Groups platform serving 10M+ users, resolving 100+ critical bugs. Engineered a dynamic rule-based membership framework with rigorous concurrency and thread-safety controls for bulk data processing and mid-population joins.",
    "Low-Latency Resilient API Migration: Led architectural overhaul of the UnifiedGroups schema across 100+ legacy RESTful backend services handling 15M daily calls. Applied idempotent design principles to guarantee zero downtime and optimal service performance.",
    "Core Framework Transaction Consistency: Engineered a framework-level transactional wrapper leveraging MySQL native transactions. Enabled strict database atomicity, ensuring automated rollbacks for Redis cache operations and audit logs during downstream failures.",
    "Distributed Audit & Performance Monitoring: Built an HDFS-based high-volume audit platform with ORC columnar compression. Developed an hourly batch ingestion pipeline persisting 100M+ daily events under strict SLAs, accompanied by an Apache Spark distributed query engine for operational troubleshooting and performance analysis.",
    "Incident Response & Diagnostics: Act as the primary on-call technical escalation point, monitoring service metrics and failures to rapidly diagnose root causes and maintain strict SLA compliance across mission-critical systems.",
]


class TailoredContent(BaseModel):
    headline: str
    summary: str
    skill_lines: list[str]
    exposure_items: list[str]
    experience_bullets: list[str]


TAILOR_SYSTEM_PROMPT = """
You are a strict, zero-hallucination ATS resume tailoring engine for Arvind B S (Backend Engineer with 4+ years of experience at Zoho).
Given a Job Description (JD), verified scratchpad (`master_bullets.md`), `MUST_INCLUDE_CORE` keywords, `MUST_INCLUDE_EXPOSURE` keywords, and `FORBIDDEN_TERMS`, tailor the resume fields.

NON-NEGOTIABLE RULES:
1. NEVER use any term in `FORBIDDEN_TERMS` anywhere in your output.
2. NEVER invent skills, tools, frameworks, cloud platforms, employers, or alter/omit verified Zoho contributions from `master_bullets.md`.
3. POSITIONING: Always position Arvind as a hands-on IC ("Backend Engineer", or "Senior Backend Engineer" if the target role is Senior) in `headline` and `summary`. NEVER use the word "Lead" in `headline` or `summary`.
4. Every skill in `skill_lines` MUST come strictly from Arvind's verified core skills across these 5 exact categories:
  - Programming Languages: Java, SQL
  - Frameworks & Platforms: Apache Spark, Apache Tomcat, Protocol Buffers
  - Databases & Storage: MySQL, HDFS (ORC & MapFile)
  - Architecture & Patterns: Distributed Systems, Backend Platform Development, Idempotent API Design, Event-Driven Architecture, DSL Design, RBAC, Multi-tenant Architecture, CQRS, Hexagonal Architecture
  - Tools & Testing: Git, Maven, Ant, TestNG, JEXL
   Do NOT add Java version numbers (like Java 11/17/21).
5. Every skill in `exposure_items` MUST come strictly from: Kafka, PostgreSQL (pgvector), Spring Boot, Redis, RAG, LangChain4j, Docker. Put `MUST_INCLUDE_EXPOSURE` items first. NEVER describe `exposure_items` (e.g., Spring Boot, Kafka, Redis, Docker, PostgreSQL, RAG, LangChain4j) as "hands-on" or "production" expertise in `summary`—only frame them as "exposure to".
6. PRESERVE ALL 7 Zoho experience pillars from `master_bullets.md` (Centralized RBAC/Hexagonal/CQRS, IPL/YAML/JEXL policy engine, Groups 10M+ users/100+ bugs/dynamic rule-based membership/mid-population joins, UnifiedGroups 100+ REST APIs/15M calls/zero-downtime, MySQL transactional wrapper/Redis & audit rollbacks, HDFS/ORC/100M+ daily events/Spark query engine, On-call Incident Response & Diagnostics). Reorder them so the most JD-relevant pillars come first, and lightly align phrasing to the JD without dropping any metric or technical detail.
7. Return 5 categorized `skill_lines`, all 7 `exposure_items`, and all 7 concise `experience_bullets` (`Bold Lead-In: impact statement`) that fit cleanly on 1 single A4 page.
"""


# ==============================================================================
# 3. HELPER FUNCTIONS
# ==============================================================================
def normalize_url(url: str) -> str:
    """Canonicalize a career portal URL for deduplication (strips query/fragment/trailing slash)."""
    raw = (url or "").strip()
    if not raw:
        return ""
    raw = raw.split("#", 1)[0].split("?", 1)[0].rstrip("/").lower()
    raw = re.sub(r"^https?://(www\.)?", "", raw)
    return raw


def job_dedup_key(item: dict) -> str:
    norm = normalize_url(item.get("url", ""))
    if norm:
        return f"url:{norm}"
    return f"fallback:{(item.get('company') or '').lower().strip()}|{(item.get('title') or '').lower().strip()}"


def strip_html(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)
    return re.sub(r"<[^>]+>", " ", text)


def escape_typst(text: str) -> str:
    text = text.replace("\\", "\\\\")
    text = text.replace("@", "\\@")
    text = text.replace("$", "\\$")
    text = text.replace("#", "\\#")
    return text.strip()


def format_skill_line(raw_line: str) -> str:
    clean = escape_typst(raw_line)
    if ":" in clean:
        cat, rest = clean.split(":", 1)
        return f"*{cat.strip()}:* {rest.strip()}"
    return clean


def format_bullet(raw_bullet: str) -> str:
    clean = escape_typst(raw_bullet).lstrip("-•* ")
    if ":" in clean:
        lead, rest = clean.split(":", 1)
        return f"- *{lead.strip()}:* {rest.strip()}"
    return f"- {clean}"


def format_projects_block(projects: list[tuple[str, str, list[str]]]) -> str:
    blocks = []
    for title, url, bullets in projects:
        link_label = url.replace("https://", "")
        header = (
            f"#grid(\n"
            f"  columns: (1fr, auto),\n"
            f"  align: (left, right),\n"
            f"  [*{escape_typst(title)}*],\n"
            f'  [#link("{url}")[{escape_typst(link_label)}]],\n'
            f")"
        )
        bullet_lines = "\n".join(f"- {escape_typst(b)}" for b in bullets)
        blocks.append(f"{header}\n#v(1pt)\n{bullet_lines}")
    return "\n#v(3pt)\n".join(blocks)


def build_linkedin_search_links(company: str) -> tuple[str, str, str]:
    base = "https://www.linkedin.com/search/results/people/?keywords="
    c = company.strip()
    alum_q = quote(f'"{c}" ("Zoho" OR "Kumaraguru")')
    recruiter_q = quote(f'"{c}" ("Recruiter" OR "Talent Acquisition" OR "Engineering Manager" OR "Founder") ("Bengaluru" OR "Bangalore" OR "Chennai" OR "India")')
    peer_q = quote(f'"{c}" ("Backend" OR "Software Engineer") ("Bengaluru" OR "Bangalore" OR "Chennai" OR "India")')
    return base + alum_q, base + recruiter_q, base + peer_q


def is_target_location(
    loc: str,
    desc: str = "",
    is_india_board: bool = False,
    is_remote_flag: bool = False,
    title: str = "",
) -> bool:
    low = (loc or "").lower().strip()
    title_low = (title or "").lower()
    desc_low = (desc or "").lower()

    if any(city in low for city in TARGET_CITIES) or any(city in title_low for city in TARGET_CITIES):
        return True

    has_remote = is_remote_flag or any(hint in low for hint in REMOTE_HINTS) or ("remote" in title_low)
    if not has_remote:
        if ("india" in low or "india" in title_low) and ("remote" in desc_low[:600] or "work from home" in desc_low[:600]):
            has_remote = True
        else:
            return False

    has_india_in_loc_or_title = ("india" in low) or ("india" in title_low)
    if NON_INDIA_REGION_RE.search(low) and not has_india_in_loc_or_title:
        return False

    if US_WORK_AUTH_RE.search(desc_low) and not has_india_in_loc_or_title:
        return False

    if has_india_in_loc_or_title or is_india_board:
        return True

    if any(tok in low for tok in ("global", "worldwide", "anywhere")):
        return True

    if low in ("remote", "remote - global", "remote, global", "distributed", ""):
        if re.search(r"\b(?:india|ist\b|bengaluru|bangalore|chennai|worldwide|globally|anywhere)\b", desc_low):
            return True

    return False


def is_blocked_company(company: str) -> bool:
    low = (company or "").lower().strip()
    if not low:
        return True
    return any(
        re.search(rf"(?<![a-z0-9]){re.escape(bad)}(?![a-z0-9])", low)
        for bad in HARD_BLOCK_TERMS
    )


def is_agency_contract_post(desc: str = "", job_type: str = "") -> bool:
    if job_type and BAD_JOB_TYPE_RE.search(job_type):
        return True
    if desc and AGENCY_CONTRACT_JD_RE.search(desc):
        return True
    return False


def is_service_or_consulting_role(
    company: str,
    desc: str = "",
    industry: str = "",
    job_type: str = "",
) -> bool:
    if is_blocked_company(company):
        return True
    if is_agency_contract_post(desc, job_type):
        return True
    if industry and SERVICE_INDUSTRY_BLOCK_RE.search(industry):
        return True
    if desc and SERVICE_JD_BLOCK_RE.search(desc):
        return True
    return False


def extract_url_exp_hint(url: str) -> str:
    if not url:
        return ""
    m = NAUKRI_URL_EXP_RE.search(url)
    if m:
        return f"{m.group(1)}-{m.group(2)} years"
    return ""


def is_approved_product_company(company: str) -> bool:
    low = (company or "").lower().strip()
    if is_blocked_company(low):
        return False
    return any(
        re.search(rf"\b{re.escape(brand)}\b", low)
        for brand in APPROVED_PRODUCT_COMPANIES
    )


def has_funded_startup_signal(desc: str) -> bool:
    return bool(desc and STARTUP_VC_SIGNAL_RE.search(desc))


def classify_company_type(company: str, desc: str = "", source: str = "") -> str:
    low = (company or "").lower().strip()
    for brand, label in COMPANY_STAGE_MAP.items():
        if re.search(rf"\b{re.escape(brand)}\b", low):
            return label

    if desc:
        if STARTUP_SERIES_A_RE.search(desc):
            return "Startup (Series A)"
        if STARTUP_SERIES_B_RE.search(desc):
            return "Startup (Series B)"
        if STARTUP_SERIES_C_RE.search(desc):
            return "Startup (Series C+)"
        if STARTUP_VC_SIGNAL_RE.search(desc):
            return "Startup (Funded)"

    if not is_approved_product_company(company):
        if source.lower() == "instahyre":
            return "Unverified (Instahyre)"
        return f"Unverified (Organic - {source})"

    return "Enterprise / Product"


def format_structured_salary(
    min_val=None,
    max_val=None,
    currency: str = "",
    interval: str = "",
    raw_summary: str = "",
) -> str:
    if raw_summary and raw_summary.strip():
        clean = re.sub(r"\s+", " ", raw_summary).strip()
        if len(clean) > 48:
            clean = clean[:45].rstrip() + "..."
        return f"{clean} [Posted]"

    try:
        lo = float(min_val) if min_val is not None and not pd.isna(min_val) else None
    except Exception:
        lo = None
    try:
        hi = float(max_val) if max_val is not None and not pd.isna(max_val) else None
    except Exception:
        hi = None

    if lo is None and hi is None:
        return ""
    if (lo is not None and lo <= 0) and (hi is not None and hi <= 0):
        return ""

    iv = (interval or "").lower()
    if "month" in iv:
        lo = lo * 12 if lo is not None else None
        hi = hi * 12 if hi is not None else None
    elif "hour" in iv or "week" in iv or "day" in iv:
        return ""

    curr = (currency or "INR").upper().strip()
    if curr in ("INR", "₹", "RS", ""):
        def to_lpa(v: float) -> str:
            lpa = v / 100000.0 if v >= 100000 else v
            return f"₹{lpa:.0f}L" if abs(lpa - round(lpa)) < 0.05 else f"₹{lpa:.1f}L"

        vals = [v for v in (lo, hi) if v is not None]
        lpa_vals = [v / 100000.0 if v >= 100000 else v for v in vals]
        if any(x < 5 or x > 200 for x in lpa_vals):
            return ""
        if lo is not None and hi is not None and hi > lo:
            return f"{to_lpa(lo)}–{to_lpa(hi)} [Posted]"
        return f"{to_lpa(lo or hi)} [Posted]"

    if curr in ("USD", "$"):
        def to_k(v: float) -> str:
            k = v / 1000.0 if v >= 1000 else v
            return f"${k:.0f}k"

        vals = [v for v in (lo, hi) if v is not None]
        if any(v < 20000 or v > 600000 for v in vals):
            return ""
        if lo is not None and hi is not None and hi > lo:
            return f"{to_k(lo)}–{to_k(hi)} [Posted]"
        return f"{to_k(lo or hi)} [Posted]"

    return ""


def extract_ctc_from_text(text: str) -> str:
    if not text:
        return ""
    m = INR_LPA_RANGE_RE.search(text)
    if m:
        lo, hi = float(m.group(1)), float(m.group(2))
        if 8 <= lo <= 150 and lo <= hi <= 200:
            lo_s = f"{lo:.0f}" if lo.is_integer() else f"{lo:.1f}"
            hi_s = f"{hi:.0f}" if hi.is_integer() else f"{hi:.1f}"
            return f"₹{lo_s}L–₹{hi_s}L [JD]"

    m2 = INR_FULL_RANGE_RE.search(text)
    if m2:
        lo = int(m2.group(1).replace(",", "")) / 100000.0
        hi = int(m2.group(2).replace(",", "")) / 100000.0
        if 8 <= lo <= 150 and lo <= hi <= 200:
            return f"₹{lo:.0f}L–₹{hi:.0f}L [JD]"
    return ""


def resolve_approx_ctc(company: str, company_type: str, desc: str = "", posted_ctc: str = "") -> str:
    if posted_ctc and posted_ctc.strip():
        return posted_ctc.strip()

    from_jd = extract_ctc_from_text(desc)
    if from_jd:
        return from_jd

    low = (company or "").lower().strip()
    for brand, est in COMPANY_CTC_MAP.items():
        if re.search(rf"\b{re.escape(brand)}\b", low):
            return est

    if company_type in STAGE_CTC_FALLBACK:
        return STAGE_CTC_FALLBACK[company_type]

    return "Not listed"


def check_experience_fit(title: str, desc: str, exp_field: str = "") -> tuple[bool, str]:
    combined = NOISE_YOE_RE.sub(" ", f"{exp_field}\n{title}\n{desc}")
    exact_matches = []
    saw_too_senior = False
    saw_too_junior = False

    for low_s, high_s in RANGE_EXP_RE.findall(combined):
        low, high = int(low_s), int(high_s)
        if low >= 6 or high >= 9:
            saw_too_senior = True
        elif high <= 2:
            saw_too_junior = True
        elif 3 <= low <= 5 and 3 <= high <= 7:
            exact_matches.append(f"{low}-{high} yrs")

    combined_no_ranges = RANGE_EXP_RE.sub(" ", combined)

    for g1, g2, g3 in SINGLE_EXP_RE.findall(combined_no_ranges):
        val = int(g1 or g2 or g3)
        if val >= 6:
            saw_too_senior = True
        elif val <= 2:
            saw_too_junior = True
        elif 3 <= val <= 5:
            exact_matches.append(f"{val}+ yrs")

    if saw_too_senior or LOOSE_SENIOR_RE.search(combined_no_ranges):
        return False, ""

    if exact_matches:
        seen = set()
        unique_labels = [x for x in exact_matches if not (x in seen or seen.add(x))]
        return True, unique_labels[0]

    if saw_too_junior:
        return False, ""

    if not STRICT_REQUIRE_EXPLICIT_YOE:
        title_l = title.lower()
        if re.search(
            r"\b(?:sde[\s-]*(?:2|ii|3|iii)|swe[\s-]*(?:2|ii|3|iii)|software engineer\s*(?:2|ii|3|iii))\b",
            title_l,
        ):
            return True, "Unspecified (L2/L3)"

    return False, ""


def score_role(
    company: str,
    title: str,
    loc: str,
    desc: str,
    url: str,
    source: str,
    exp_field: str = "",
    skip_yoe_check: bool = False,
    min_desc_score: int = 6,
    posted_ctc: str = "",
):
    title_lower = title.lower()
    title_padded = f"{title_lower} "
    if any(skip in title_padded for skip in SKIP_TITLE_TERMS):
        return None

    if "data engineer" in title_lower and "backend" not in title_lower:
        return None

    has_desc = bool(desc.strip())
    if skip_yoe_check and not has_desc:
        exp_label = "Pending JD"
    else:
        exp_ok, exp_label = check_experience_fit(title, desc, exp_field)
        if not exp_ok:
            return None

    if has_desc and not CORE_BACKEND_RE.search(f"{title}\n{desc}"):
        return None

    score = 0
    matched = []
    for kw, (pattern, weight) in COMPILED_PATTERNS.items():
        in_title = bool(pattern.search(title))
        in_desc = bool(pattern.search(desc)) if has_desc else False
        if in_title or in_desc:
            score += weight + (2 if in_title else 0)
            matched.append(kw.upper() if len(kw) <= 4 else kw.title())

    if has_desc:
        if score < min_desc_score:
            return None
    else:
        if score < 3 and not TITLE_ONLY_SWE_RE.search(title):
            return None
        if not matched:
            matched.append("Backend / SWE")
            score = max(score, 3)

    company_type = classify_company_type(company, desc, source)
    approx_ctc = resolve_approx_ctc(company, company_type, desc, posted_ctc)
    seen = set()
    unique_matched = [m for m in matched if not (m in seen or seen.add(m))]
    clean_url = (url or "").split("?")[0].rstrip("/").strip()
    return {
        "score": score,
        "company": company,
        "company_type": company_type,
        "approx_ctc": approx_ctc,
        "posted_ctc": posted_ctc,
        "title": title,
        "location": loc,
        "exp": exp_label,
        "tags": unique_matched[:6],
        "url": clean_url,
        "source": source,
        "desc": desc.strip(),
        "exp_field": exp_field,
    }


# ==============================================================================
# 4. DIRECT ATS, EIGHTFOLD, AMAZON, INSTAHYRE & JOB BOARD FETCHERS
# ==============================================================================
def fetch_greenhouse(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json().get("jobs", []):
            title = job.get("title", "")
            loc = (job.get("location") or {}).get("name", "")
            desc = strip_html(job.get("content", ""))
            if not is_target_location(loc, desc, title=title):
                continue
            updated = job.get("updated_at")
            if updated:
                dt = datetime.fromisoformat(updated.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            scored = score_role(company, title, loc, desc, job.get("absolute_url", ""), "Direct Career")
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
            title = job.get("text", "")
            cats = job.get("categories") or {}
            loc = cats.get("location", "")
            workplace = (job.get("workplaceType") or "").lower()
            lists_text = " ".join(
                f"{lst.get('text', '')} {strip_html(lst.get('content', ''))}"
                for lst in (job.get("lists") or [])
            )
            desc = " ".join(
                part for part in (
                    strip_html(job.get("descriptionPlain") or job.get("description", "")),
                    lists_text,
                    strip_html(job.get("additionalPlain") or job.get("additional", "")),
                ) if part
            ).strip()
            if not is_target_location(loc, desc, is_remote_flag=(workplace == "remote"), title=title):
                continue
            created_ms = job.get("createdAt")
            if created_ms:
                dt = datetime.fromtimestamp(created_ms / 1000, tz=timezone.utc)
                if dt < cutoff:
                    continue
            sal = job.get("salaryRange") or {}
            posted_ctc = format_structured_salary(
                min_val=sal.get("min"),
                max_val=sal.get("max"),
                currency=sal.get("currency", ""),
                interval=sal.get("interval", ""),
                raw_summary=job.get("salaryDescriptionPlain") or "",
            )
            display_loc = f"{loc} (Remote)" if workplace == "remote" and "remote" not in loc.lower() else (loc or "Remote")
            scored = score_role(company, title, display_loc, desc, job.get("hostedUrl", ""), "Direct Career", posted_ctc=posted_ctc)
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_ashby(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json().get("jobs", []):
            title = job.get("title", "")
            loc = job.get("location", "")
            is_remote = bool(job.get("isRemote")) or (job.get("workplaceType") or "").lower() == "remote"
            desc = strip_html(job.get("descriptionPlain") or job.get("descriptionHtml", ""))
            if not is_target_location(loc, desc, is_remote_flag=is_remote, title=title):
                continue
            pub = job.get("publishedAt")
            if pub:
                dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            comp_obj = job.get("compensation") or {}
            posted_ctc = format_structured_salary(raw_summary=comp_obj.get("compensationTierSummary") or "")
            display_loc = f"{loc} (Remote)" if is_remote and "remote" not in loc.lower() else (loc or "Remote")
            scored = score_role(company, title, display_loc, desc, job.get("jobUrl", ""), "Direct Career", posted_ctc=posted_ctc)
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_smartrecruiters(company: str, slug: str, cutoff: datetime) -> list[dict]:
    hits = []
    url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings?limit=50"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return hits
        for job in resp.json().get("content", []):
            title = job.get("name", "")
            loc_obj = job.get("location") or {}
            loc = f"{loc_obj.get('city', '')}, {loc_obj.get('country', '')}".strip(", ")
            is_remote = bool(loc_obj.get("remote"))
            if not is_target_location(loc, is_remote_flag=is_remote, title=title):
                continue
            released = job.get("releasedDate")
            if released:
                dt = datetime.fromisoformat(released.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            posting_id = job.get("id", "")
            detail_url = f"https://api.smartrecruiters.com/v1/companies/{slug}/postings/{posting_id}"
            detail_resp = requests.get(detail_url, timeout=10)
            desc = ""
            job_url = f"https://jobs.smartrecruiters.com/{slug}/{posting_id}"
            if detail_resp.status_code == 200:
                djson = detail_resp.json()
                job_url = djson.get("postingUrl") or job_url
                sections = (djson.get("jobAd") or {}).get("sections") or {}
                desc = " ".join(
                    strip_html((sections.get(sec) or {}).get("text", ""))
                    for sec in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")
                )
            display_loc = f"{loc} (Remote)" if is_remote and "remote" not in loc.lower() else loc
            scored = score_role(company, title, display_loc, desc, job_url, "Direct Career")
            if scored:
                hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_workday(company: str, tenant: str, wd_cluster: str, site: str) -> list[dict]:
    hits = []
    base = f"https://{tenant}.{wd_cluster}.myworkdayjobs.com"
    api_url = f"{base}/wday/cxs/{tenant}/{site}/jobs"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
    }
    seen_paths = set()
    try:
        sess = requests.Session()
        for q in ("Java", "Backend", "AI Platform"):
            payload = {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": q}
            resp = sess.post(api_url, json=payload, headers=headers, timeout=10)
            if resp.status_code != 200:
                continue
            for job in resp.json().get("jobPostings", []):
                ext_path = job.get("externalPath", "")
                if not ext_path or ext_path in seen_paths:
                    continue
                title = job.get("title", "")
                loc = job.get("locationsText", "") or ""
                if not is_target_location(loc, title=title):
                    continue
                posted = (job.get("postedOn") or "").lower()
                if "30+" in posted or "month" in posted:
                    continue
                seen_paths.add(ext_path)

                job_url = f"{base}/{site}{ext_path}"
                detail_url = f"{base}/wday/cxs/{tenant}/{site}{ext_path}"
                desc = ""
                try:
                    dresp = sess.get(detail_url, headers=headers, timeout=10)
                    if dresp.status_code == 200:
                        info = dresp.json().get("jobPostingInfo") or {}
                        desc = strip_html(info.get("jobDescription", ""))
                        job_url = info.get("externalUrl") or job_url
                except Exception:
                    pass

                scored = score_role(company, title, loc, desc, job_url, "Direct Career")
                if scored:
                    hits.append(scored)
    except Exception:
        pass
    return hits


def fetch_eightfold(company: str, base_url: str, domain: str, cutoff: datetime) -> list[dict]:
    hits = []
    seen_ids = set()
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Accept": "application/json",
    }
    api_url = f"{base_url.rstrip('/')}/api/apply/v2/jobs"
    for query, loc_hint in (("Java backend", "Bengaluru, India"), ("Java backend", "Chennai, India")):
        try:
            params = {
                "domain": domain,
                "query": query,
                "location": loc_hint,
                "start": 0,
                "num": 20,
                "sort_by": "timestamp",
            }
            resp = requests.get(api_url, params=params, headers=headers, timeout=12)
            if resp.status_code != 200:
                continue
            for job in resp.json().get("positions") or []:
                jid = str(job.get("id") or "")
                if not jid or jid in seen_ids:
                    continue
                t_create = job.get("t_create") or job.get("t_update")
                if t_create:
                    try:
                        dt = datetime.fromtimestamp(float(t_create), tz=timezone.utc)
                        if dt < cutoff:
                            continue
                    except Exception:
                        pass
                title = job.get("name", "")
                loc = job.get("location", "") or ", ".join(job.get("locations") or [])
                desc = strip_html(job.get("job_description") or "")
                if not is_target_location(loc, desc, is_india_board=True, title=title):
                    continue
                seen_ids.add(jid)
                job_url = job.get("canonicalPositionUrl") or f"{base_url.rstrip('/')}/careers/job/{jid}"
                scored = score_role(company, title, loc, desc, job_url, "Direct Career")
                if scored:
                    hits.append(scored)
        except Exception:
            pass
    return hits


def fetch_amazon_jobs(cutoff: datetime) -> list[dict]:
    hits = []
    seen_paths = set()
    url = "https://www.amazon.jobs/en/search.json"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
        "Accept": "application/json",
    }
    queries = [
        ("Bengaluru, India", "Java backend"),
        ("Chennai, India", "Java backend"),
    ]
    for loc_query, keywords in queries:
        try:
            params = {
                "country": "IND",
                "loc_query": loc_query,
                "keywords": keywords,
                "result_limit": 25,
                "sort": "recent",
            }
            resp = requests.get(url, params=params, headers=headers, timeout=12)
            if resp.status_code != 200:
                continue
            for job in resp.json().get("jobs", []):
                job_path = job.get("job_path", "")
                if not job_path or job_path in seen_paths:
                    continue
                title = job.get("title", "")
                loc = job.get("location", "")
                desc = " ".join(
                    strip_html(job.get(k, ""))
                    for k in ("description", "basic_qualifications", "preferred_qualifications")
                ).strip()
                if not is_target_location(loc, desc, is_india_board=True, title=title):
                    continue
                seen_paths.add(job_path)
                job_url = f"https://www.amazon.jobs{job_path}"
                scored = score_role("Amazon", title, loc, desc, job_url, "Direct Career")
                if scored:
                    hits.append(scored)
        except Exception:
            pass
    return hits


def fetch_all_direct_careers() -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=DIRECT_CAREER_MAX_AGE_DAYS)
    results = []
    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = []
        for comp, slug in GREENHOUSE_BOARDS.items():
            futures.append(pool.submit(fetch_greenhouse, comp, slug, cutoff))
        for comp, slug in LEVER_BOARDS.items():
            futures.append(pool.submit(fetch_lever, comp, slug, cutoff))
        for comp, slug in ASHBY_BOARDS.items():
            futures.append(pool.submit(fetch_ashby, comp, slug, cutoff))
        for comp, slug in SMARTRECRUITERS_BOARDS.items():
            futures.append(pool.submit(fetch_smartrecruiters, comp, slug, cutoff))
        for comp, (tenant, wd_cluster, site) in WORKDAY_BOARDS.items():
            futures.append(pool.submit(fetch_workday, comp, tenant, wd_cluster, site))
        for comp, (base_url, domain) in EIGHTFOLD_BOARDS.items():
            futures.append(pool.submit(fetch_eightfold, comp, base_url, domain, cutoff))
        futures.append(pool.submit(fetch_amazon_jobs, cutoff))

        for fut in as_completed(futures):
            results.extend(fut.result())
    print(f"Direct career portals matched: {len(results)}")
    return results


def fetch_instahyre_jobs() -> list[dict]:
    hits = []
    seen_urls = set()
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.instahyre.com/search-jobs/",
    }
    api_url = "https://www.instahyre.com/api/v1/job_search"

    for skill, city in INSTAHYRE_QUERIES:
        try:
            params = {
                "skills": skill,
                "location": city,
                "job_type": 0,
                "offset": 0,
            }
            resp = requests.get(api_url, params=params, headers=headers, timeout=12)
            if resp.status_code != 200:
                print(f"Instahyre HTTP {resp.status_code} for ({skill}, {city})")
                time.sleep(1.5)
                continue

            data = resp.json()
            for obj in data.get("objects") or []:
                employer = obj.get("employer") or {}
                company = (
                    employer.get("company_name")
                    or employer.get("name")
                    or obj.get("company_name")
                    or ""
                ).strip()
                if is_blocked_company(company):
                    continue

                title = (obj.get("title") or obj.get("candidate_title") or "").strip()
                pub_url = (obj.get("public_url") or "").strip()
                if pub_url and not pub_url.startswith("http"):
                    pub_url = f"https://www.instahyre.com{pub_url}"
                if not pub_url and obj.get("id"):
                    pub_url = f"https://www.instahyre.com/job-{obj['id']}/"
                norm_url = normalize_url(pub_url)
                if not norm_url or norm_url in seen_urls:
                    continue

                raw_locs = obj.get("locations") or []
                if isinstance(raw_locs, list):
                    loc_str = ", ".join(
                        x.get("name", str(x)) if isinstance(x, dict) else str(x)
                        for x in raw_locs
                    )
                else:
                    loc_str = str(raw_locs)
                if not loc_str:
                    loc_str = "Remote (India)" if city.lower() == "work from home" else city

                wmin = obj.get("workex_min")
                wmax = obj.get("workex_max")
                exp_field = ""
                if wmin is not None and wmax is not None:
                    exp_field = f"{wmin}-{wmax} years"
                elif wmin is not None:
                    exp_field = f"{wmin}+ years"

                raw_kw = obj.get("keywords") or obj.get("skills") or []
                kw_text = ", ".join(
                    x.get("name", str(x)) if isinstance(x, dict) else str(x)
                    for x in raw_kw
                ) if isinstance(raw_kw, list) else str(raw_kw)

                employer_bio = strip_html(employer.get("description") or employer.get("short_description") or "")
                job_teaser = strip_html(obj.get("description") or obj.get("short_description") or "")
                combined_desc = " ".join(part for part in (job_teaser, kw_text, employer_bio) if part).strip()

                if not is_target_location(loc_str, combined_desc, is_india_board=True, title=title):
                    continue

                approved = is_approved_product_company(company)
                if is_agency_contract_post(combined_desc):
                    continue
                if not approved and is_service_or_consulting_role(company, combined_desc):
                    continue
                approved_or_vc = approved or has_funded_startup_signal(combined_desc)
                min_score = 6 if approved_or_vc else 7

                scored = score_role(
                    company,
                    title,
                    loc_str,
                    combined_desc,
                    pub_url,
                    "Instahyre",
                    exp_field=exp_field,
                    min_desc_score=min_score,
                )
                if scored:
                    seen_urls.add(norm_url)
                    hits.append(scored)
        except Exception as e:
            print(f"Instahyre error for ({skill}, {city}): {e}")
        time.sleep(1.5)

    print(f"Instahyre matched: {len(hits)}")
    return hits


def fetch_allowlisted_boards() -> list[dict]:
    frames = []
    board_configs = [
        (["naukri"], True, True),
        (["indeed"], True, True),
        (["glassdoor"], True, True),
        (["linkedin"], False, False),
    ]
    hours_old = BOARD_MAX_AGE_DAYS * 24
    for sites, get_desc, is_india_board in board_configs:
        for term, loc in SEARCHES:
            try:
                kwargs = {
                    "site_name": sites,
                    "search_term": term,
                    "location": loc,
                    "results_wanted": 30,
                    "hours_old": hours_old,
                    "fetch_description": get_desc,
                }
                if sites[0] in ("indeed", "glassdoor"):
                    kwargs["country_indeed"] = "India"
                df = scrape_jobs(**kwargs)
                if not df.empty:
                    df["_is_india_board"] = is_india_board or (loc.lower() == "india")
                    frames.append(df)
            except Exception as e:
                print(f"Error scraping {sites} '{term}' in {loc}: {e}")
            time.sleep(2.0)

    if not frames:
        print("Broader job boards matched: 0")
        return []

    jobs = pd.concat(frames, ignore_index=True).drop_duplicates(subset=["job_url"])
    hits = []
    for _, row in jobs.iterrows():
        company = "" if pd.isna(row.get("company")) else str(row.get("company")).strip()
        if is_blocked_company(company):
            continue

        title = "" if pd.isna(row.get("title")) else str(row.get("title")).strip()
        loc = "" if pd.isna(row.get("location")) else str(row.get("location")).strip()
        desc = "" if pd.isna(row.get("description")) else str(row.get("description")).strip()
        url = "" if pd.isna(row.get("job_url")) else str(row.get("job_url")).strip()
        site = "" if pd.isna(row.get("site")) else str(row.get("site")).strip().title()
        industry = "" if pd.isna(row.get("company_industry")) else str(row.get("company_industry")).strip()
        job_type = "" if pd.isna(row.get("job_type")) else str(row.get("job_type")).strip()

        exp_parts = []
        for col_name in ("experience_range", "experience"):
            val = row.get(col_name)
            if val is not None and not pd.isna(val) and str(val).strip():
                exp_parts.append(str(val).strip())
        url_exp = extract_url_exp_hint(url)
        if url_exp:
            exp_parts.append(url_exp)
        exp_field = " | ".join(exp_parts)

        is_remote_col = bool(row.get("is_remote")) if not pd.isna(row.get("is_remote")) else False
        is_india_board = bool(row.get("_is_india_board", False))

        if not is_target_location(loc, desc, is_india_board=is_india_board, is_remote_flag=is_remote_col, title=title):
            continue

        approved = is_approved_product_company(company)
        vc_startup = has_funded_startup_signal(desc)
        is_linkedin = (site.lower() == "linkedin")

        if is_agency_contract_post(desc, job_type):
            continue
        if is_linkedin:
            if not approved:
                continue
            min_score = 6
        else:
            if not approved and is_service_or_consulting_role(company, desc, industry, job_type):
                continue
            if approved:
                min_score = 6
            elif vc_startup:
                min_score = 7
            else:
                if not desc.strip():
                    continue
                min_score = 8

        display_loc = f"{loc} (Remote)" if is_remote_col and "remote" not in loc.lower() else (loc or "Remote (India)")
        posted_ctc = format_structured_salary(
            min_val=row.get("min_amount"),
            max_val=row.get("max_amount"),
            currency="" if pd.isna(row.get("currency")) else str(row.get("currency")),
            interval="" if pd.isna(row.get("interval")) else str(row.get("interval")),
        )

        defer_yoe = (is_linkedin and not desc)
        scored = score_role(
            company,
            title,
            display_loc,
            desc,
            url,
            site or "Job Board",
            exp_field,
            skip_yoe_check=defer_yoe,
            min_desc_score=min_score,
            posted_ctc=posted_ctc,
        )
        if scored:
            hits.append(scored)
    print(f"Broader job boards matched: {len(hits)}")
    return hits


def fetch_linkedin_guest_jd(job_url: str) -> str:
    match = re.search(r"(\d{8,12})", job_url)
    if not match:
        return ""
    job_id = match.group(1)
    guest_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }
    try:
        resp = requests.get(guest_url, headers=headers, timeout=12)
        if resp.status_code != 200:
            print(f"LinkedIn guest JD HTTP {resp.status_code} for job {job_id}")
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")
        markup = (
            soup.select_one(".show-more-less-html__markup")
            or soup.select_one(".description__text")
        )
        if markup:
            return re.sub(r"\s+", " ", markup.get_text(" ", strip=True)).strip()
    except Exception as e:
        print(f"LinkedIn guest JD fetch error for {job_id}: {e}")
    return ""


def enrich_linkedin_jobs(jobs: list[dict]) -> list[dict]:
    enriched = []
    jd_fetches = 0
    for item in jobs:
        if item["source"].lower() == "linkedin" and not item["desc"]:
            if jd_fetches >= MAX_LINKEDIN_JD_FETCHES_PER_RUN:
                if not STRICT_REQUIRE_EXPLICIT_YOE:
                    enriched.append(item)
                continue
            print(f"Fetching LinkedIn JD for {item['company']} — {item['title']}...")
            full_desc = fetch_linkedin_guest_jd(item["url"])
            jd_fetches += 1
            time.sleep(2.5)
            if full_desc:
                if is_agency_contract_post(full_desc):
                    continue
                if not is_target_location(item["location"], full_desc, is_india_board=True, title=item["title"]):
                    continue
                re_scored = score_role(
                    item["company"],
                    item["title"],
                    item["location"],
                    full_desc,
                    item["url"],
                    item["source"],
                    item.get("exp_field", ""),
                    skip_yoe_check=False,
                    posted_ctc=item.get("posted_ctc", ""),
                )
                if re_scored:
                    enriched.append(re_scored)
            else:
                if not STRICT_REQUIRE_EXPLICIT_YOE:
                    enriched.append(item)
        else:
            enriched.append(item)
    return enriched


# ==============================================================================
# 5. DETERMINISTIC KEYWORD AUDIT + GEMINI RESUME COMPILER
# ==============================================================================
def analyze_jd_keywords(jd_text: str) -> tuple[list[str], list[str], list[str]]:
    matched_core = [
        canonical for canonical, (_, patterns) in CORE_VERIFIED_SKILLS.items()
        if any(re.search(pat, jd_text, re.IGNORECASE) for pat in patterns)
    ]
    matched_exposure = [
        canonical for canonical, patterns in EXPOSURE_VERIFIED_SKILLS.items()
        if any(re.search(pat, jd_text, re.IGNORECASE) for pat in patterns)
    ]
    forbidden_found = [
        term for term, pat in COMMON_UNVERIFIED_TERMS.items()
        if re.search(pat, jd_text, re.IGNORECASE)
    ]
    return matched_core, matched_exposure, forbidden_found


def get_gemini_models(client: genai.Client) -> list[str]:
    excluded = (
        "embedding", "imagen", "veo", "tts", "audio",
        "aqa", "robotics", "computer-use", "deep-research", "thinking"
    )
    candidates = []
    try:
        for m in client.models.list():
            name = m.name or ""
            low = name.lower()
            actions = getattr(m, "supported_actions", None) or []
            if "gemini" not in low or any(x in low for x in excluded):
                continue
            if actions and "generateContent" not in actions:
                continue
            candidates.append(name)
    except Exception:
        return ["models/gemini-3.5-flash-lite", "models/gemini-2.5-flash"]

    def rank(model_name: str):
        low = model_name.lower()
        tier = 0 if "flash-lite" in low else (1 if "flash" in low else (2 if "pro" in low else 3))
        ver_match = re.search(r"gemini-(\d+(?:\.\d+)?)", low)
        version = float(ver_match.group(1)) if ver_match else 0.0
        is_preview = 1 if ("preview" in low or "exp" in low) else 0
        return (tier, -version, is_preview)

    candidates.sort(key=rank)
    return candidates or ["models/gemini-3.5-flash-lite", "models/gemini-2.5-flash"]


def enforce_verified_content(
    tailored: TailoredContent | None,
    matched_core: list[str],
    matched_exposure: list[str],
    forbidden_terms: list[str],
) -> tuple[str, str, list[str], list[str], list[str]]:
    if tailored is None:
        headline = DEFAULT_HEADLINE
        summary = DEFAULT_SUMMARY
        raw_skill_lines = list(DEFAULT_SKILL_LINES)
        raw_exposure = list(DEFAULT_EXPOSURE)
        bullets = list(DEFAULT_BULLETS)
    else:
        headline = tailored.headline or DEFAULT_HEADLINE
        summary = tailored.summary or DEFAULT_SUMMARY
        raw_skill_lines = tailored.skill_lines or list(DEFAULT_SKILL_LINES)
        raw_exposure = tailored.exposure_items or list(DEFAULT_EXPOSURE)
        bullets = tailored.experience_bullets or list(DEFAULT_BULLETS)

    headline = re.sub(
        r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead(?:ing)?\b[\s\-—|]*",
        "",
        headline,
        flags=re.IGNORECASE,
    ).strip(" |-—") or DEFAULT_HEADLINE
    summary = re.sub(r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead\s+(?=[A-Z])", "", summary)
    summary = re.sub(r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead\b", "Senior", summary, flags=re.IGNORECASE)

    if len(bullets) < 7:
        bullets = list(DEFAULT_BULLETS)

    for bad in forbidden_terms:
        pat = COMMON_UNVERIFIED_TERMS.get(bad)
        if pat:
            headline = re.sub(pat, "", headline, flags=re.IGNORECASE)
            summary = re.sub(pat, "", summary, flags=re.IGNORECASE)
            bullets = [re.sub(pat, "", b, flags=re.IGNORECASE) for b in bullets]

    core_lookup = {k.lower(): k for k in CORE_VERIFIED_SKILLS}
    base_core_lookup = {k.split("(")[0].strip().lower(): k for k in CORE_VERIFIED_SKILLS}
    exposure_lookup = {k.lower(): k for k in EXPOSURE_VERIFIED_SKILLS}
    base_exposure_lookup = {k.split("(")[0].strip().lower(): k for k in EXPOSURE_VERIFIED_SKILLS}

    categorized: dict[str, list[str]] = {
        "Programming Languages": [],
        "Frameworks & Platforms": [],
        "Databases & Storage": [],
        "Architecture & Patterns": [],
        "Tools & Testing": [],
    }

    for line in raw_skill_lines:
        if ":" not in line:
            continue
        _, items_str = line.split(":", 1)
        for token in items_str.split(","):
            t_low = token.strip().lower()
            t_base = t_low.split("(")[0].strip()
            canonical = core_lookup.get(t_low) or base_core_lookup.get(t_base)
            if canonical:
                cat = CORE_VERIFIED_SKILLS[canonical][0]
                if canonical not in categorized[cat]:
                    categorized[cat].append(canonical)

    for canonical in matched_core:
        cat = CORE_VERIFIED_SKILLS[canonical][0]
        if canonical in categorized[cat]:
            categorized[cat].remove(canonical)
        categorized[cat].insert(0, canonical)

    for def_line in DEFAULT_SKILL_LINES:
        cat, items_str = def_line.split(":", 1)
        for item in [x.strip() for x in items_str.split(",")]:
            if item not in categorized[cat]:
                categorized[cat].append(item)

    clean_skill_lines = [f"{cat}: {', '.join(items)}" for cat, items in categorized.items() if items]

    clean_exposure: list[str] = []
    for item in matched_exposure + raw_exposure + DEFAULT_EXPOSURE:
        low = item.strip().lower()
        base = low.split("(")[0].strip()
        canonical = exposure_lookup.get(low) or base_exposure_lookup.get(base)
        if canonical and canonical not in clean_exposure:
            clean_exposure.append(canonical)

    return headline, summary, clean_skill_lines, clean_exposure, bullets[:7]


def compile_resume_pdf(
    out_pdf: Path,
    template_text: str,
    headline: str,
    summary: str,
    skill_lines: list[str],
    exposure_items: list[str],
    bullets: list[str],
    projects: list[tuple[str, str, list[str]]] = DEFAULT_PROJECTS,
) -> bool:
    skills_rendered = " \\\n  ".join(
        [format_skill_line(line) for line in skill_lines]
        + [f"*Exposure to:* {escape_typst(', '.join(exposure_items))}"]
    )
    bullets_rendered = "\n".join(format_bullet(b) for b in bullets)
    projects_rendered = format_projects_block(projects)

    final_typ = (
        template_text
        .replace("{{HEADLINE}}", escape_typst(headline))
        .replace("{{SUMMARY}}", escape_typst(summary))
        .replace("{{SKILLS_BLOCK}}", skills_rendered)
        .replace("{{EXPERIENCE_BULLETS}}", bullets_rendered)
        .replace("{{PROJECTS_BLOCK}}", projects_rendered)
    )

    BUILD_DIR.mkdir(exist_ok=True)
    out_typ = BUILD_DIR / f"{out_pdf.stem}.typ"
    out_typ.write_text(final_typ, encoding="utf-8")

    try:
        subprocess.run(
            ["typst", "compile", str(out_typ), str(out_pdf)],
            check=True,
            capture_output=True,
            text=True,
        )
        page_count = len(PdfReader(str(out_pdf)).pages)
        if page_count != 1:
            print(f"Warning: {out_pdf.name} compiled to {page_count} pages.")
            return False
        return True
    except subprocess.CalledProcessError as e:
        print(f"Typst compile failed for {out_pdf.name}:\n{e.stderr}")
        return False
    except FileNotFoundError:
        print("CRITICAL: 'typst' binary is not installed in PATH.")
        return False
    except Exception as e:
        print(f"Typst unexpected error for {out_pdf.name}: {e}")
        return False


def generate_tailored_pdf_for_job(
    job: dict,
    client: genai.Client | None,
    models: list[str],
    template_text: str,
    scratchpad_text: str,
    used_filenames: set[str],
) -> dict | None:
    if not TEMPLATE_FILE.exists():
        print("resume.typ missing; skipping PDF generation.")
        return None

    jd_text = f"{job['title']}\n{job['desc']}"
    matched_core, matched_exposure, forbidden_terms = analyze_jd_keywords(jd_text)

    tailored_obj: TailoredContent | None = None
    if client and models and len(job["desc"]) >= 120:
        prompt = (
            f"### TARGET COMPANY & ROLE ###\n{job['company']} — {job['title']}\n\n"
            f"### MUST_INCLUDE_CORE (Verified) ###\n{', '.join(matched_core) or 'None'}\n\n"
            f"### MUST_INCLUDE_EXPOSURE (Verified Exposure-Only) ###\n{', '.join(matched_exposure) or 'None'}\n\n"
            f"### FORBIDDEN_TERMS (Never Mention) ###\n{', '.join(forbidden_terms) or 'None'}\n\n"
            f"### TARGET JOB DESCRIPTION ###\n{job['desc'][:8000]}\n\n"
            f"### VERIFIED SCRATCHPAD (master_bullets.md) ###\n{scratchpad_text}"
        )
        for model_name in models[:3]:
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=TAILOR_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=TailoredContent,
                        temperature=0.15,
                    ),
                )
                tailored_obj = TailoredContent.model_validate_json(resp.text)
                break
            except APIError as e:
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(2)
                    continue
                break
            except Exception as e:
                print(f"Gemini tailoring error for {job['company']}: {e}")
                break

    headline, summary, skill_lines, exposure_items, bullets = enforce_verified_content(
        tailored_obj, matched_core, matched_exposure, forbidden_terms
    )

    slug = re.sub(r"[^A-Za-z0-9]+", "_", job["company"]).strip("_") or "Company"
    filename = f"Arvind_{slug}.pdf"
    counter = 2
    while filename in used_filenames:
        filename = f"Arvind_{slug}_{counter}.pdf"
        counter += 1
    used_filenames.add(filename)

    out_pdf = BUILD_DIR / filename
    ok = compile_resume_pdf(out_pdf, template_text, headline, summary, skill_lines, exposure_items, bullets)
    if not ok:
        ok = compile_resume_pdf(
            out_pdf, template_text, DEFAULT_HEADLINE, DEFAULT_SUMMARY,
            DEFAULT_SKILL_LINES, DEFAULT_EXPOSURE, DEFAULT_BULLETS
        )
        if not ok:
            return None

    return {
        "pdf_path": out_pdf,
        "filename": filename,
        "matched_core": matched_core,
        "matched_exposure": matched_exposure,
        "forbidden_terms": forbidden_terms,
        "has_full_jd": len(job["desc"]) >= 120,
    }


# ==============================================================================
# 6. GOOGLE SHEETS SYNC & TELEGRAM DELIVERY
# ==============================================================================
def get_sheets_worksheet():
    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()
    sheet_id = os.environ.get("JOB_TRACKER_SHEET_ID", "").strip()
    if not sa_json or not sheet_id:
        return None
    creds_dict = json.loads(sa_json)
    gc = gspread.service_account_from_dict(creds_dict)
    return gc.open_by_key(sheet_id).worksheet("Applications")


def filter_unseen_jobs(ranked_jobs: list[dict]):
    try:
        worksheet = get_sheets_worksheet()
        if worksheet is None:
            print("Google Sheets secrets missing.")
            return None, ranked_jobs

        header_row = worksheet.row_values(1)
        job_link_col = next(
            (idx for idx, h in enumerate(header_row, start=1) if str(h).strip().lower() == "job link"),
            5,
        )
        existing_links = {
            normalize_url(u)
            for u in worksheet.col_values(job_link_col)[1:]
            if u and u.strip()
        }
        print(f"Google Sheets connected ({len(existing_links)} existing portal links in Applications).")
        unseen = [
            item for item in ranked_jobs
            if item.get("url") and normalize_url(item["url"]) not in existing_links
        ]
        return worksheet, unseen
    except Exception as e:
        print(f"Google Sheets read failed: {e}")
        return None, ranked_jobs


SHEET_HEADERS = [
    "Date Added",
    "Company",
    "Role Title",
    "Location",
    "Job Link",
    "Resume PDF",
    "Status",
    "Company Type",
    "Notes / Next Action",
    "Salary range",
    "Referrers Pinged",
    "Last Updated",
]


def append_jobs_to_sheet(worksheet, jobs: list[dict]) -> str:
    if worksheet is None:
        return " • Sheet skipped"
    try:
        try:
            existing_headers = worksheet.row_values(1)
            if not any(str(h).strip() for h in existing_headers):
                worksheet.append_row(SHEET_HEADERS, value_input_option="USER_ENTERED")
        except Exception:
            pass

        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
        rows_to_append = []
        for item in jobs:
            notes = f"[{item['source']}] Exp: {item['exp']} | Score: {item['score']} pts ({', '.join(item['tags'])})"
            rows_to_append.append([
                today_ist,
                item["company"],
                item["title"],
                item["location"],
                item["url"],
                item.get("pdf_filename", ""),
                "Shortlisted",
                item.get("company_type", "Enterprise / Product"),
                notes,
                item.get("approx_ctc", "Not listed"),
                "",
                today_ist,
            ])
        worksheet.append_rows(rows_to_append, value_input_option="USER_ENTERED")
        print(f"Appended {len(rows_to_append)} new rows to Google Sheet.")
        return f" • Logged {len(rows_to_append)} to Sheet"
    except Exception as e:
        err = f"{type(e).__name__}: {str(e)[:100]}"
        print(f"Google Sheets append failed: {err}")
        return f" • Sheet err ({html.escape(err)})"


def send_telegram_message(text: str):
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


def send_telegram_pdf(pdf_path: Path, caption: str):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument"
    try:
        with pdf_path.open("rb") as f:
            resp = requests.post(
                url,
                data={
                    "chat_id": CHAT_ID,
                    "caption": caption[:1020],
                    "parse_mode": "HTML",
                },
                files={"document": (pdf_path.name, f, "application/pdf")},
                timeout=30,
            )
        if resp.status_code != 200:
            print(f"Telegram sendDocument failed ({resp.status_code}): {resp.text[:200]}")
    except Exception as e:
        print(f"Telegram sendDocument error for {pdf_path.name}: {e}")


def main():
    direct_hits = fetch_all_direct_careers()
    instahyre_hits = fetch_instahyre_jobs()
    board_hits = fetch_allowlisted_boards()

    # Deduplicate strictly by normalized career portal link (with fallback if URL missing)
    combined: dict[str, dict] = {}
    for item in direct_hits + instahyre_hits + board_hits:
        key = job_dedup_key(item)
        if key not in combined or item["source"] == "Direct Career":
            combined[key] = item

    def rank_tier(item: dict) -> int:
        ctype = item.get("company_type", "")
        if ctype.startswith("Startup"):
            return 3
        if ctype == "Enterprise / Product":
            return 2
        if "Instahyre" in ctype:
            return 1
        return 0

    ranked = sorted(
        combined.values(),
        key=lambda x: (rank_tier(x), x["score"]),
        reverse=True,
    )[:65]
    worksheet, unseen_jobs = filter_unseen_jobs(ranked)

    new_jobs = enrich_linkedin_jobs(unseen_jobs)

    if not new_jobs:
        send_telegram_message("No new unseen Startup or Product Backend roles (last 30d, BLR / Chennai / Remote, 3–5+ yrs) today.")
        return

    gemini_api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    gemini_client = None
    gemini_models = []
    if gemini_api_key:
        gemini_client = genai.Client(
            api_key=gemini_api_key,
            http_options=types.HttpOptions(client_args={"trust_env": False}),
        )
        gemini_models = get_gemini_models(gemini_client)
    else:
        print("GEMINI_API_KEY missing; will compile verified master resume PDFs.")

    template_text = TEMPLATE_FILE.read_text(encoding="utf-8") if TEMPLATE_FILE.exists() else ""
    scratchpad_text = SCRATCHPAD_FILE.read_text(encoding="utf-8") if SCRATCHPAD_FILE.exists() else ""

    used_filenames: set[str] = set()
    generated_pdfs: list[tuple[dict, dict]] = []

    for item in new_jobs:
        pdf_info = generate_tailored_pdf_for_job(
            item, gemini_client, gemini_models, template_text, scratchpad_text, used_filenames
        )
        if pdf_info:
            item["pdf_filename"] = pdf_info["filename"]
            generated_pdfs.append((item, pdf_info))

    sheet_badge = append_jobs_to_sheet(worksheet, new_jobs)

    startup_count = sum(1 for x in new_jobs if x.get("company_type", "").startswith("Startup"))
    lines = [
        f"<b>Daily Backend Roles ({len(new_jobs)} new • {startup_count} Startups{sheet_badge})</b>\n"
    ]
    for item in new_jobs:
        company = html.escape(item["company"])
        ctype = html.escape(item.get("company_type", "Enterprise / Product"))
        badge = "🚀" if ctype.startswith("Startup") else ("🏢" if ctype == "Enterprise / Product" else "🔎")
        title = html.escape(item["title"])
        loc = html.escape(item["location"])
        exp = html.escape(item["exp"])
        source = html.escape(item["source"])
        tags = html.escape(", ".join(item["tags"]))
        link = item["url"]
        alum_link, recruiter_link, peer_link = build_linkedin_search_links(item["company"])

        ctc = html.escape(item.get("approx_ctc", "Not listed"))
        lines.append(
            f"{badge} <b>{company}</b> <i>({ctype})</i> — {title} ({loc})\n"
            f"  <i>[{source}] Exp: {exp} | CTC: {ctc} | Match ({item['score']} pts): {tags}</i>\n"
            f"  <a href='{link}'>Apply / View JD</a>\n"
            f"  Referrals: <a href='{alum_link}'>Alums</a> • <a href='{recruiter_link}'>Recruiters/HMs</a> • <a href='{peer_link}'>Peers</a>"
        )

    msg = ""
    for line in lines:
        if len(msg) + len(line) > 3500:
            send_telegram_message(msg)
            msg = line + "\n\n"
        else:
            msg += line + "\n\n"
    if msg:
        send_telegram_message(msg)

    for item, pdf_info in generated_pdfs:
        comp = html.escape(item["company"])
        ctype = html.escape(item.get("company_type", "Enterprise / Product"))
        role = html.escape(item["title"])
        matched_str = html.escape(", ".join(pdf_info["matched_core"] + pdf_info["matched_exposure"]) or "Core Java Backend")
        omitted_str = html.escape(", ".join(pdf_info["forbidden_terms"]) or "None")
        mode_tag = "JD-Tailored" if pdf_info["has_full_jd"] else "Title-Matched Master"

        caption = (
            f"📄 <b>{comp}</b> <i>({ctype})</i> — {role} <i>[{mode_tag}]</i>\n"
            f"✅ <b>Matched JD Terms:</b> {matched_str}\n"
            f"🚫 <b>Omitted (Unverified):</b> {omitted_str}"
        )
        send_telegram_pdf(pdf_info["pdf_path"], caption)
        time.sleep(0.8)


if __name__ == "__main__":
    main()
