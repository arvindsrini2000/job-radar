import os
import re
import sys
import time
import subprocess
from pathlib import Path

# Bypass shell/system HTTP proxies before initializing Google GenAI client
for proxy_var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(proxy_var, None)

from google import genai
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_FILE = BASE_DIR / "resume.typ"
SCRATCHPAD_FILE = BASE_DIR / "master_bullets.md"
BUILD_DIR = BASE_DIR / ".build"

SYSTEM_PROMPT = """
You are an expert ATS resume tailoring engine for a Lead Backend Engineer.
Given a target Job Description (JD) and a verified scratchpad (`master_bullets.md`), return tailored content fields to populate a locked 1-page Typst template.

STRICT RULES:
1. NEVER invent skills, tools, languages, job titles, employers, or inflate metrics.
2. Core verified skills ONLY: Java (Java 11, 17, 21), SQL, MySQL (InnoDB), Apache Spark, Apache Tomcat, Protocol Buffers, HDFS (ORC and MapFile), Redis, Git, Maven, Ant, TestNG, JEXL, Distributed Systems, RESTful APIs, Microservices, RBAC / IAM, Concurrency, High-Throughput Batch Processing, Zero-Downtime Migrations. Do NOT add Python, Scala, Parquet, Arrow, or any unverified skill to core lines.
3. The `Exposure to:` line must contain ONLY: Kafka, PostgreSQL (pgvector), Spring Boot, Retrieval-Augmented Generation (RAG), LangChain4j, Docker (you may reorder them to match JD priority, never add new ones).
4. `headline`: A crisp 4–7 word role subtitle matching the JD (e.g., "Lead Backend & Distributed Systems Engineer").
5. `summary`: A 3–4 line ATS-aligned summary tailored from `master_bullets.md`.
6. `skill_lines`: 5–6 categorized skill lines formatted as `Category: item1, item2, ...` (excluding `Exposure to:`, which is appended automatically).
7. `experience_bullets`: Exactly 5 strong Zoho impact bullets selected/tailored from `master_bullets.md`, each formatted as `Bold Lead-In: concise impact statement`.
8. Keep total word count tight so the compiled PDF stays strictly 1 single A4 page.
"""


class TailoredContent(BaseModel):
    company_slug: str
    headline: str
    summary: str
    skill_lines: list[str]
    exposure_items: list[str]
    experience_bullets: list[str]


def escape_typst(text: str) -> str:
    """Escapes special Typst characters in plain text fields."""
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


def get_clipboard() -> str:
    return subprocess.check_output(["pbpaste"], text=True).strip()


def get_candidate_models(client: genai.Client) -> list[str]:
    """Auto-discover available Gemini models on this API key, prioritizing flash-lite."""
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
    except Exception as e:
        print(f"Could not fetch model list ({e}), using fallback list...")
        return [
            "models/gemini-2.5-flash-lite",
            "models/gemini-2.5-flash",
            "models/gemini-3.8-flash-lite",
        ]

    def rank(model_name: str):
        low = model_name.lower()
        if "flash-lite" in low:
            tier = 0
        elif "flash" in low:
            tier = 1
        elif "pro" in low:
            tier = 2
        else:
            tier = 3

        ver_match = re.search(r"gemini-(\d+(?:\.\d+)?)", low)
        version = float(ver_match.group(1)) if ver_match else 0.0
        is_preview = 1 if ("preview" in low or "exp" in low) else 0
        return (tier, -version, is_preview)

    candidates.sort(key=rank)
    return candidates or ["models/gemini-2.5-flash-lite", "models/gemini-2.5-flash"]


def generate_with_retry(client: genai.Client, prompt: str) -> str:
    models = get_candidate_models(client)
    last_error = None

    for model_name in models:
        short_name = model_name.removeprefix("models/")
        for attempt in range(1, 3):
            try:
                print(f"Tailoring with {short_name} (attempt {attempt}/2)...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=TailoredContent,
                        temperature=0.2,
                    ),
                )
                return response.text
            except APIError as e:
                last_error = e
                if e.code in (400, 404):
                    print(f"{short_name} unsupported on this key, skipping...")
                    break
                if e.code in (429, 500, 502, 503, 504):
                    if attempt < 2:
                        print(f"Server busy ({e.code}). Retrying in 2s...")
                        time.sleep(2)
                    else:
                        print(f"{short_name} busy, trying next model...")
                else:
                    raise
            except Exception as e:
                if "ProxyError" in type(e).__name__ or "ConnectError" in type(e).__name__:
                    sys.exit(
                        f"Network/Proxy error reaching Gemini API ({e}). "
                        "Disconnect corporate VPN/proxy or switch to personal hotspot and retry."
                    )
                raise

    sys.exit(f"All available models failed. Last error: {last_error}")


def main():
    if not os.environ.get("GEMINI_API_KEY"):
        sys.exit("Error: GEMINI_API_KEY is not set in your environment.")

    # Ignore macOS system proxies so direct internet access works cleanly
    client = genai.Client(http_options=types.HttpOptions(client_args={"trust_env": False}))

    if len(sys.argv) > 1 and sys.argv[1] == "--models":
        for m in get_candidate_models(client):
            print(m.removeprefix("models/"))
        return

    jd_text = get_clipboard()
    if len(jd_text) < 50:
        sys.exit("Error: Clipboard doesn't look like a JD. Copy the JD text first (Cmd+C).")

    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    scratchpad = SCRATCHPAD_FILE.read_text(encoding="utf-8")

    prompt = (
        f"### TARGET JOB DESCRIPTION ###\n{jd_text}\n\n"
        f"### VERIFIED SCRATCHPAD (master_bullets.md) ###\n{scratchpad}"
    )

    raw_json = generate_with_retry(client, prompt)
    result = TailoredContent.model_validate_json(raw_json)

    allowed_exposure = {
        "kafka", "postgresql (pgvector)", "spring boot",
        "retrieval-augmented generation (rag)", "langchain4j", "docker"
    }
    clean_exposure = [
        item.strip() for item in result.exposure_items
        if item.strip().lower() in allowed_exposure
    ]
    if not clean_exposure:
        clean_exposure = [
            "Kafka", "PostgreSQL (pgvector)", "Spring Boot",
            "Retrieval-Augmented Generation (RAG)", "LangChain4j", "Docker"
        ]

    skills_rendered = " \\\n  ".join(
        [format_skill_line(line) for line in result.skill_lines[:6]]
        + [f"*Exposure to:* {escape_typst(', '.join(clean_exposure))}"]
    )
    bullets_rendered = "\n".join(
        format_bullet(b) for b in result.experience_bullets[:5]
    )

    final_typ = (
        template
        .replace("{{HEADLINE}}", escape_typst(result.headline))
        .replace("{{SUMMARY}}", escape_typst(result.summary))
        .replace("{{SKILLS_BLOCK}}", skills_rendered)
        .replace("{{EXPERIENCE_BULLETS}}", bullets_rendered)
    )

    raw_name = sys.argv[1] if len(sys.argv) > 1 else result.company_slug
    clean_name = re.sub(r"[^A-Za-z0-9_-]", "", raw_name) or "Tailored"

    BUILD_DIR.mkdir(exist_ok=True)
    out_typ = BUILD_DIR / f"Arvind_{clean_name}.typ"
    out_pdf = BASE_DIR / f"Arvind_{clean_name}.pdf"

    out_typ.write_text(final_typ, encoding="utf-8")

    try:
        subprocess.run(
            ["typst", "compile", str(out_typ), str(out_pdf)],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as e:
        print(f"Typst compilation failed. Inspect {out_typ}:\n{e.stderr}")
        sys.exit(1)

    print(f"Generated: {out_pdf.name}")
    subprocess.run(["open", str(out_pdf)])


if __name__ == "__main__":
    main()
