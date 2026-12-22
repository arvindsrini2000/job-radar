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
STRICT_REQUIRE_EXPLICIT_YOE = True
MAX_LINKEDIN_JD_FETCHES_PER_RUN = 18

# ==============================================================================
# 1. DIRECT CAREER SITE SLUGS (Greenhouse, Lever, Ashby, SmartRecruiters, Workday)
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

APPROVED_PRODUCT_COMPANIES = {
    # Big Tech, Cloud, Hardware & Enterprise Product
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
    "hotstar", "media.net", "directi", "bookmyshow",
    # FinTech, Banking & Quant
    "paypal", "intuit", "stripe", "phonepe", "razorpay", "cred", "groww",
    "zerodha", "visa", "mastercard", "american express", "goldman sachs",
    "morgan stanley", "jpmorgan", "jpmorganchase", "wells fargo", "fidelity",
    "bank of america", "barclays", "bny mellon", "bny", "citi", "citibank",
    "societe generale", "ubs", "deutsche bank", "standard chartered", "hsbc",
    "transunion", "experian", "equifax", "d.e. shaw", "de shaw", "arcesium",
    "tower research", "worldquant", "aqr", "aqr capital", "plaid", "wise",
    "revolut", "billdesk", "juspay", "cashfree", "setu", "smallcase", "slice",
    "jupiter", "fi money", "bharatpe", "paytm", "pine labs", "toast",
    "coinbase", "robinhood", "apexx", "youtrip", "zeta", "perfios", "navis",
    "wayfair",
    # Consumer Internet & E-Commerce
    "flipkart", "myntra", "swiggy", "zomato", "zepto", "blinkit", "meesho",
    "grab", "gojek", "ola", "makemytrip", "booking.com", "expedia", "agoda",
    "coupang", "airbnb", "walmart", "walmart global tech", "target", "tesco",
    "lowe's", "lowes", "udaan", "porter", "rapido", "ather energy",
    "urban company", "lenskart", "nykaa", "sharechat", "inmobi", "glance",
    "dailyhunt", "dream11", "games24x7", "skillz",
    # SaaS, Data, Security & AI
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
    "global solutions", "global services",
    # Service-based, IT outsourcing & consulting firms omitted
    "tcs", "infosys", "wipro", "cognizant", "accenture", "capgemini", "hcl",
    "deloitte", "ey", "pwc", "kpmg", "mindtree", "lti", "ltimindtree",
    "tech mahindra", "genpact", "mphasis", "birlasoft", "happiest minds",
    "ntt data", "luxoft", "dxc", "csc", "zs associates", "sapient",
    "publicis sapient", "amdocs", "capco", "impetus", "aon", "thoughtworks",
    "ibm", "mckinsey", "bcg", "bain",
]

SKIP_TITLE_TERMS = [
    # Junior / Entry
    "intern", "internship", "fresher", "trainee", "junior", "entry level",
    "new grad", "graduate engineer", "associate software", "sde-1", "sde 1",
    "sde i ", "swe-1", "swe 1", "swe i ", "engineer 1", "engineer i ",
    # Over-senior (7+ yrs typically)
    "staff", "senior staff", "principal", "distinguished", "fellow",
    "architect", "director", "vp ", "vice president", "head of",
    "engineering manager", "tech lead", "team lead", "lead engineer",
    "lead software engineer", "lead developer",
    "sde-4", "sde 4", "sde iv", "swe iv", "swe 4", "mts 3", "mts iii",
    "smts", "lmts", "pmts",
    # Non-backend / wrong stack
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
    "firmware", "embedded", "hardware", "asic", "fpga",
]

TARGET_LOCATIONS = ("bengaluru", "bangalore", "chennai")

SEARCHES = [
    ("SDE 2 Backend Java", "Bengaluru"),
    ("SDE 2 Backend Java", "Chennai"),
    ("Software Engineer II Backend", "Bengaluru"),
    ("Software Engineer II Backend", "Chennai"),
    ("Senior Software Engineer Backend Java", "Bengaluru"),
    ("Senior Software Engineer Backend Java", "Chennai"),
    ("Backend Engineer 3 to 6 years Java", "Bengaluru"),
    ("Java Spring Boot Microservices", "Bengaluru"),
    ("AI Platform Engineer Java", "Bengaluru"),
]

CORE_BACKEND_RE = re.compile(
    r"\b(?:java|backend|back-end|microservices|restful|grpc|spring boot|distributed systems|ai platform|agentic|llm infrastructure|data pipeline)\b",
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

# Strip common non-requirement phrases like "20+ years in business" or "10 years ago"
NOISE_YOE_RE = re.compile(
    r"\b\d{1,2}\s*\+?\s*(?:years?|yrs?)\s+(?:ago\b|(?:of\s+)?(?:history|experience in business|in the industry|serving|operating|strong track record)\b)",
    re.IGNORECASE,
)

# Matches: "3-5 years", "4 to 6 yrs", "3–6+ years"
RANGE_EXP_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|–|—|to)\s*(\d{1,2})\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)

# Matches: "4+ years", "minimum 5 years", "at least 6 yrs", "5 years of experience"
SINGLE_EXP_RE = re.compile(
    r"\b(?:"
    r"(?:minimum|min\.?|at least|requires?|requiring|with|have)\s+(\d{1,2})\s*\+?\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*\+\s*(?:years?|yrs?)"
    r"|(\d{1,2})\s*(?:years?|yrs?)\s+(?:of\s+)?(?:professional|software|backend|relevant|hands-on|industry)?\s*(?:experience|exp)"
    r")\b",
    re.IGNORECASE,
)

# Catch phrasings like "8 years building", "7 years designing", "10 years leading"
LOOSE_SENIOR_RE = re.compile(
    r"\b([7-9]|[1-2]\d)\s*\+?\s*(?:years?|yrs?)\b",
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
    return (url or "").split("?")[0].rstrip("/").strip()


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


def build_linkedin_search_links(company: str) -> tuple[str, str, str]:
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


def check_experience_fit(title: str, desc: str, exp_field: str = "") -> tuple[bool, str]:
    combined = NOISE_YOE_RE.sub(" ", f"{exp_field}\n{title}\n{desc}")
    exact_matches = []
    saw_too_senior = False
    saw_too_junior = False

    # 1. Explicit ranges (e.g., "3-5 yrs", "4-6 yrs")
    for low_s, high_s in RANGE_EXP_RE.findall(combined):
        low, high = int(low_s), int(high_s)
        if low >= 7 or high >= 10:
            saw_too_senior = True
        elif high <= 2:
            saw_too_junior = True
        elif 3 <= low <= 6 and 3 <= high <= 7:
            exact_matches.append(f"{low}-{high} yrs")

    # 2. Single-bound requirements (e.g., "4+ years", "at least 5 yrs")
    for g1, g2, g3 in SINGLE_EXP_RE.findall(combined):
        val = int(g1 or g2 or g3)
        if val >= 7:
            saw_too_senior = True
        elif val <= 2:
            saw_too_junior = True
        elif 3 <= val <= 6:
            exact_matches.append(f"{val}+ yrs")

    # Hard reject if the JD asks for 7+ years anywhere outside already-evaluated ranges
    combined_no_ranges = RANGE_EXP_RE.sub(" ", combined)
    if saw_too_senior or LOOSE_SENIOR_RE.search(combined_no_ranges):
        return False, ""

    if exact_matches:
        seen = set()
        unique_labels = [x for x in exact_matches if not (x in seen or seen.add(x))]
        return True, unique_labels[0]

    # Reject if only junior ranges (0-2 yrs) were found
    if saw_too_junior:
        return False, ""

    # Fallback when no YoE is written anywhere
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
        if score < 6:
            return None
    else:
        if score < 3 and not TITLE_ONLY_SWE_RE.search(title):
            return None
        if not matched:
            matched.append("Backend / SWE")
            score = max(score, 3)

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
        "desc": desc.strip(),
        "exp_field": exp_field,
    }


# ==============================================================================
# 4. DIRECT ATS & JOB BOARD FETCHERS + TARGETED LINKEDIN GUEST JD FETCHER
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
            scored = score_role(
                company,
                job.get("title", ""),
                loc,
                strip_html(job.get("content", "")),
                job.get("absolute_url", ""),
                "Direct Career",
            )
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
            scored = score_role(
                company,
                job.get("text", ""),
                loc,
                strip_html(job.get("descriptionPlain") or job.get("description", "")),
                job.get("hostedUrl", ""),
                "Direct Career",
            )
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
            scored = score_role(
                company,
                job.get("title", ""),
                loc,
                strip_html(job.get("descriptionPlain") or job.get("descriptionHtml", "")),
                job.get("jobUrl", ""),
                "Direct Career",
            )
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
            loc_obj = job.get("location") or {}
            loc = f"{loc_obj.get('city', '')}, {loc_obj.get('country', '')}".strip(", ")
            if not is_target_location(loc):
                continue
            released = job.get("releasedDate")
            if released:
                dt = datetime.fromisoformat(released.replace("Z", "+00:00"))
                if dt < cutoff:
                    continue
            posting_id = job.get("id", "")
            title = job.get("name", "")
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
            scored = score_role(company, title, loc, desc, job_url, "Direct Career")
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
                loc = job.get("locationsText", "") or ""
                if not is_target_location(loc):
                    continue
                posted = (job.get("postedOn") or "").lower()
                if "30+" in posted or "month" in posted:
                    continue
                seen_paths.add(ext_path)

                title = job.get("title", "")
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
        for comp, slug in SMARTRECRUITERS_BOARDS.items():
            futures.append(pool.submit(fetch_smartrecruiters, comp, slug, cutoff))
        for comp, (tenant, wd_cluster, site) in WORKDAY_BOARDS.items():
            futures.append(pool.submit(fetch_workday, comp, tenant, wd_cluster, site))

        for fut in as_completed(futures):
            results.extend(fut.result())
    print(f"Direct career portals matched: {len(results)}")
    return results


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
                    results_wanted=35,
                    hours_old=72,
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

    jobs = pd.concat(frames, ignore_index=True).drop_duplicates(subset=["job_url"])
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

        # Defer strict YoE check on LinkedIn hits until full JD is fetched
        defer_yoe = (site.lower() == "linkedin" and not desc)
        scored = score_role(
            company, title, loc, desc, url, site or "Job Board", exp_field, skip_yoe_check=defer_yoe
        )
        if scored:
            hits.append(scored)
    print(f"Allowlisted job boards matched: {len(hits)}")
    return hits


def fetch_linkedin_guest_jd(job_url: str) -> str:
    """Fetches full JD for an individual surviving LinkedIn posting without triggering search rate limits."""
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
    """Fetches full JDs only for unseen LinkedIn hits and re-validates against strict 3-6 yr & backend gates."""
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
                re_scored = score_role(
                    item["company"],
                    item["title"],
                    item["location"],
                    full_desc,
                    item["url"],
                    item["source"],
                    item.get("exp_field", ""),
                    skip_yoe_check=False,
                )
                if not re_scored:
                    print(f"Dropped after full LinkedIn JD check: {item['company']} — {item['title']}")
                    continue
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
    """Maps JD terms strictly to Arvind's verified core skills, exposure-only skills, and forbidden gaps."""
    matched_core = []
    for canonical, (_, patterns) in CORE_VERIFIED_SKILLS.items():
        if any(re.search(pat, jd_text, re.IGNORECASE) for pat in patterns):
            matched_core.append(canonical)

    matched_exposure = []
    for canonical, patterns in EXPOSURE_VERIFIED_SKILLS.items():
        if any(re.search(pat, jd_text, re.IGNORECASE) for pat in patterns):
            matched_exposure.append(canonical)

    forbidden_found = []
    for term, pat in COMMON_UNVERIFIED_TERMS.items():
        if re.search(pat, jd_text, re.IGNORECASE):
            forbidden_found.append(term)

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
    """Audits LLM output against verified skills, preserves all 7 Zoho bullets, and strips Lead/hallucinations."""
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

    # Strip any "Lead" / "Tech Lead" phrasing from headline and summary
    headline = re.sub(
        r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead(?:ing)?\b[\s\-—|]*",
        "",
        headline,
        flags=re.IGNORECASE,
    ).strip(" |-—") or DEFAULT_HEADLINE
    summary = re.sub(r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead\s+(?=[A-Z])", "", summary)
    summary = re.sub(r"\b(?:Technical\s+|Tech\s+|Team\s+)?Lead\b", "Senior", summary, flags=re.IGNORECASE)

    # Guardrail: if the LLM dropped any of the 7 pillars, fall back to the full 7 verified bullets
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

    # Guarantee every matched JD core skill is placed at the front of its category
    for canonical in matched_core:
        cat = CORE_VERIFIED_SKILLS[canonical][0]
        if canonical in categorized[cat]:
            categorized[cat].remove(canonical)
        categorized[cat].insert(0, canonical)

    # Preserve every verified skill from your defaults so nothing is silently dropped
    for def_line in DEFAULT_SKILL_LINES:
        cat, items_str = def_line.split(":", 1)
        for item in [x.strip() for x in items_str.split(",")]:
            if item not in categorized[cat]:
                categorized[cat].append(item)

    clean_skill_lines = [
        f"{cat}: {', '.join(items)}"
        for cat, items in categorized.items()
        if items
    ]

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
) -> bool:
    skills_rendered = " \\\n  ".join(
        [format_skill_line(line) for line in skill_lines]
        + [f"*Exposure to:* {escape_typst(', '.join(exposure_items))}"]
    )
    bullets_rendered = "\n".join(format_bullet(b) for b in bullets)

    final_typ = (
        template_text
        .replace("{{HEADLINE}}", escape_typst(headline))
        .replace("{{SUMMARY}}", escape_typst(summary))
        .replace("{{SKILLS_BLOCK}}", skills_rendered)
        .replace("{{EXPERIENCE_BULLETS}}", bullets_rendered)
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

        existing_links = {
            normalize_url(u)
            for u in worksheet.col_values(5)[1:]
            if u and u.strip()
        }
        print(f"Google Sheets connected ({len(existing_links)} existing rows in Applications).")
        unseen = [
            item for item in ranked_jobs
            if item["url"] and item["url"] not in existing_links
        ]
        return worksheet, unseen
    except Exception as e:
        print(f"Google Sheets read failed: {e}")
        return None, ranked_jobs


def append_jobs_to_sheet(worksheet, jobs: list[dict]) -> str:
    if worksheet is None:
        return " • Sheet skipped"
    try:
        today_ist = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
        rows_to_append = []
        for item in jobs:
            notes = f"[{item['source']}] Exp: {item['exp']} | Score: {item['score']} pts ({', '.join(item['tags'])})"
            rows_to_append.append([
                today_ist,                    # Date Added
                item["company"],              # Company
                item["title"],                # Role Title
                item["location"],             # Location
                item["url"],                  # Job Link
                item.get("pdf_filename", ""), # Resume PDF
                "",                           # Referrers Pinged
                "Shortlisted",                # Status
                today_ist,                    # Last Updated
                notes,                        # Notes / Next Action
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
    board_hits = fetch_allowlisted_boards()

    combined = {}
    for item in direct_hits + board_hits:
        key = (item["company"].lower(), item["title"].lower())
        if key not in combined or item["source"] == "Direct Career":
            combined[key] = item

    ranked = sorted(combined.values(), key=lambda x: x["score"], reverse=True)[:45]
    worksheet, unseen_jobs = filter_unseen_jobs(ranked)

    # Enrich unseen LinkedIn jobs with full JDs before final scoring & PDF generation
    new_jobs = enrich_linkedin_jobs(unseen_jobs)

    if not new_jobs:
        send_telegram_message("No new unseen product backend roles (₹25L+ tier, 3–6 yrs) today.")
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

    # 1. Send the summary digest with 1-click Apply + Alumni/Recruiter/Peer links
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
            send_telegram_message(msg)
            msg = line + "\n\n"
        else:
            msg += line + "\n\n"
    if msg:
        send_telegram_message(msg)

    # 2. Send each tailored 1-page PDF attachment right beneath the digest
    for item, pdf_info in generated_pdfs:
        comp = html.escape(item["company"])
        role = html.escape(item["title"])
        matched_str = html.escape(", ".join(pdf_info["matched_core"] + pdf_info["matched_exposure"]) or "Core Java Backend")
        omitted_str = html.escape(", ".join(pdf_info["forbidden_terms"]) or "None")
        mode_tag = "JD-Tailored" if pdf_info["has_full_jd"] else "Title-Matched Master"

        caption = (
            f"📄 <b>{comp}</b> — {role} <i>[{mode_tag}]</i>\n"
            f"✅ <b>Matched JD Terms:</b> {matched_str}\n"
            f"🚫 <b>Omitted (Unverified):</b> {omitted_str}"
        )
        send_telegram_pdf(pdf_info["pdf_path"], caption)
        time.sleep(0.8)


if __name__ == "__main__":
    main()
