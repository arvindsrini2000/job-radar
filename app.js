import { $typst } from "https://esm.sh/@myriaddreamin/typst.ts@0.7.0/dist/esm/contrib/all-in-one-lite.mjs";

const GEMINI_RETRY_DELAYS_MS = [1000, 2500, 5000];
const MODEL_FALLBACK_ORDER = [
  "gemini-3.5-flash-lite",
  "gemini-3.8-flash",
];

$typst.setCompilerInitOptions({
  getModule: () =>
    "https://cdn.jsdelivr.net/npm/@myriaddreamin/typst-ts-web-compiler@0.7.0/pkg/typst_ts_web_compiler_bg.wasm",
  beforeBuild: [
    async () => {
      return [
        "https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-400-normal.woff2",
        "https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-600-normal.woff2",
        "https://cdn.jsdelivr.net/npm/@fontsource/inter@5.0.16/files/inter-latin-700-normal.woff2",
      ];
    },
  ],
});

$typst.setRendererInitOptions({
  getModule: () =>
    "https://cdn.jsdelivr.net/npm/@myriaddreamin/typst-ts-renderer@0.7.0/pkg/typst_ts_renderer_bg.wasm",
});

const CORE_SKILLS = {
  "Java": { cat: "Programming Languages", res: [/\bjava\b/i, /\bjvm\b/i, /\bjdk\b/i, /\bcore java\b/i] },
  "SQL": { cat: "Programming Languages", res: [/\bsql\b/i, /\brdbms\b/i, /\brelational database/i] },
  "Apache Spark": { cat: "Frameworks & Platforms", res: [/\b(?:apache\s+)?spark\b/i] },
  "Apache Tomcat": { cat: "Frameworks & Platforms", res: [/\btomcat\b/i, /\bservlet/i] },
  "Protocol Buffers": { cat: "Frameworks & Platforms", res: [/\bprotocol buffers?\b/i, /\bprotobuf\b/i] },
  "MySQL": { cat: "Databases & Storage", res: [/\bmysql\b/i, /\binnodb\b/i, /\bacid\b/i, /\btransactions?\b/i] },
  "HDFS (ORC & MapFile)": { cat: "Databases & Storage", res: [/\bhdfs\b/i, /\bhadoop\b/i, /\borc\b/i, /\bcolumnar\b/i, /\bmapfile\b/i] },
  "Distributed Systems": { cat: "Architecture & Patterns", res: [/\bdistributed systems?\b/i, /\bscalab/i, /\bfault[- ]toleran/i, /\bhigh availability\b/i] },
  "Backend Platform Development": { cat: "Architecture & Patterns", res: [/\bbackend\b/i, /\bplatform\b/i, /\bmicroservices?\b/i] },
  "Idempotent API Design": { cat: "Architecture & Patterns", res: [/\bidempoten/i, /\brest(?:ful)?\s*apis?\b/i, /\bapi\s*design\b/i, /\bzero[- ]downtime\b/i] },
  "Event-Driven Architecture": { cat: "Architecture & Patterns", res: [/\bevent[- ]driven\b/i, /\bbatch processing\b/i, /\bdata pipeline/i] },
  "DSL Design": { cat: "Architecture & Patterns", res: [/\bdsl\b/i, /\bpolicy engine\b/i, /\byaml\b/i] },
  "RBAC": { cat: "Architecture & Patterns", res: [/\brbac\b/i, /\biam\b/i, /\bauthorization\b/i, /\baccess control\b/i, /\bacl\b/i] },
  "Multi-tenant Architecture": { cat: "Architecture & Patterns", res: [/\bmulti[- ]tenant\b/i, /\bsaas\b/i] },
  "CQRS": { cat: "Architecture & Patterns", res: [/\bcqrs\b/i, /\bread[- ]heavy\b/i] },
  "Hexagonal Architecture": { cat: "Architecture & Patterns", res: [/\bhexagonal\b/i, /\bclean architecture\b/i, /\bports and adapters\b/i] },
  "Git": { cat: "Tools & Testing", res: [/\bgit\b/i, /\bgithub\b/i, /\bcode review/i] },
  "Maven": { cat: "Tools & Testing", res: [/\bmaven\b/i] },
  "Ant": { cat: "Tools & Testing", res: [/\bant\b/i] },
  "TestNG": { cat: "Tools & Testing", res: [/\btestng\b/i, /\bunit test/i, /\bintegration test/i] },
  "JEXL": { cat: "Tools & Testing", res: [/\bjexl\b/i] },
};

const EXPOSURE_SKILLS = {
  "Kafka": [/\bkafka\b/i, /\bmessage broker/i, /\bstreaming\b/i],
  "PostgreSQL (pgvector)": [/\bpostgres(?:ql)?\b/i, /\bpgvector\b/i, /\bvector\s*(?:db|database|search)\b/i],
  "Spring Boot": [/\bspring\s*boot\b/i, /\bspring\b/i],
  "Redis": [/\bredis\b/i, /\bcach(?:e|ing)\b/i, /\bdistributed cache\b/i],
  "RAG": [/\brag\b/i, /\bretrieval[- ]augmented\b/i, /\bsemantic search\b/i, /\bllm(?:s)?\b/i, /\bgenerative ai\b/i],
  "LangChain4j": [/\blangchain(?:4j)?\b/i, /\bagentic\b/i, /\bai agent/i, /\bmulti-agent\b/i],
  "Docker": [/\bdocker\b/i, /\bcontainer/i],
};

const FORBIDDEN_TERMS = {
  "AWS": /\baws\b|\bamazon web services\b/gi,
  "GCP": /\bgcp\b|\bgoogle cloud\b/gi,
  "Azure": /\bazure\b/gi,
  "Kubernetes": /\bkubernetes\b|\bk8s\b/gi,
  "Golang": /\bgolang\b|\bgo\s+lang\b/gi,
  "Python": /\bpython\b/gi,
  "Scala": /\bscala\b/gi,
  "gRPC": /\bgrpc\b/gi,
  "GraphQL": /\bgraphql\b/gi,
  "MongoDB": /\bmongodb\b/gi,
  "Cassandra": /\bcassandra\b/gi,
  "DynamoDB": /\bdynamodb\b/gi,
  "Elasticsearch": /\belasticsearch\b|\bopensearch\b/gi,
  "RabbitMQ": /\brabbitmq\b/gi,
  "Flink": /\bflink\b/gi,
  "Terraform": /\bterraform\b/gi,
};

const DEFAULT_HEADLINE = "Backend Engineer";
const DEFAULT_SUMMARY =
  "Backend Engineer with 4+ years of experience designing, building, and operating " +
  "production-grade distributed systems, shared backend frameworks, and enterprise authorization " +
  "platforms. Proven track record of scaling mission-critical services for 10M+ users and 600+ APIs, " +
  "engineering high-volume data pipelines, and executing zero-downtime migrations with end-to-end " +
  "production ownership. Hands-on backend experience utilizing Java and SQL, complemented by exposure " +
  "to Spring Boot, Kafka, AI/LLM agent frameworks, and RAG vector search integration.";

const DEFAULT_SKILL_LINES = [
  "Programming Languages: Java, SQL",
  "Frameworks & Platforms: Apache Spark, Apache Tomcat, Protocol Buffers",
  "Databases & Storage: MySQL, HDFS (ORC & MapFile)",
  "Architecture & Patterns: Distributed Systems, Backend Platform Development, Idempotent API Design, Event-Driven Architecture, DSL Design, RBAC, Multi-tenant Architecture, CQRS, Hexagonal Architecture",
  "Tools & Testing: Git, Maven, Ant, TestNG, JEXL",
];

const DEFAULT_EXPOSURE = [
  "Kafka", "PostgreSQL (pgvector)", "Spring Boot", "Redis", "RAG", "LangChain4j", "Docker"
];

const DEFAULT_BULLETS = [
  "Mission-Critical Centralized Authorization Architecture: Drive technical design for a unified RBAC system serving as a security-critical access control gateway. Leveraged Hexagonal Architecture and CQRS to decouple backend logic and optimize read-heavy evaluations, and currently designing the caching and indexing layer using Zookie-based versioning, invalidation strategies, and Leopard indexing for complex enterprise scenarios, with gRPC for low-latency service-to-service communication.",
  "Server-Side Access Control Policy Engine: Co-designed the company's IAM Policy Language (IPL), a custom YAML-based DSL serving as the server-side ACL layer seamlessly integrated across 600+ legacy IAM APIs. Delivered on an accelerated two-month timeline, pre-validating policies via JEXL at build-time to eliminate runtime overhead and ensure rapid, reliable policy enforcement.",
  "High-Scale Identity Provisioning & Concurrency: Revamped Zoho's underutilized Groups module into a core cross-product access and sharing platform serving 10M+ users while resolving 100+ critical bugs. Engineered a dynamic rule-based membership framework enabling automated security policy application, soft-delete group recovery, and lifecycle expiration, backed by rigorous concurrency and thread-safety controls for bulk data processing and mid-population joins.",
  "Low-Latency Resilient API Migration: Led architectural overhaul of the UnifiedGroups schema across 100+ legacy RESTful backend services handling 15M daily calls to support dynamic membership and extended group capabilities. Applied idempotent design principles to guarantee zero downtime and optimal service performance.",
  "Core Framework Transaction Consistency: Engineered a framework-level transactional wrapper leveraging MySQL native transactions to guarantee strict database atomicity, automating rollbacks for Redis cache operations and audit logs and significantly reducing support load from partial failures. Took cross-cutting ownership of the core IAM framework, debugging complex legacy code paths and delivering shared framework enhancements used by 100+ engineers.",
  "Distributed Audit & Performance Monitoring: Built an HDFS-based high-volume audit platform from scratch, running storage format R&D and query/compression benchmarking across major formats to standardize on ORC columnar compression. Developed an hourly batch ingestion pipeline persisting 100M+ daily events under strict SLAs, accompanied by an Apache Spark distributed query engine for operational troubleshooting and performance analysis.",
  "Incident Response & Diagnostics: Act as the primary on-call technical escalation point across owned IAM modules, taking end-to-end ownership of production and customer escalations (including off-hours and weekends), monitoring service metrics, diagnosing root causes, and maintaining strict SLA compliance across mission-critical systems.",
];

const DEFAULT_PROJECTS = [
  {
    title: "Enterprise RAG Knowledge Engine (GitHub)",
    date: "10/2026 - Present",
    bullets: [
      "Architected a stateful Retrieval-Augmented Generation (RAG) backend utilizing Java, Spring Boot, and PostgreSQL (pgvector) to transform personal and enterprise notes into a searchable vector knowledge base.",
      "Engineered custom Markdown AST parsers for logical document chunking and utilized JSONB metadata isolation for vector similarity search, alongside real-time token streaming via Spring ResponseBodyEmitter.",
    ],
    tech: "Java, Spring Boot, LangChain4j, RAG, PostgreSQL (pgvector), Docker, Server-Sent Events (SSE), CommonMark",
  },
  {
    title: "Multi-Agent IAM Orchestration",
    date: "05/2026 - Present",
    bullets: [
      "Developed an experimental multi-agent orchestration framework prototype using LangChain4j and Java to automate enterprise infrastructure tasks through natural language.",
      "Integrated LLM-driven execution flows to invoke IAM backend APIs across operations (e.g., session management, group creation) via natural language policies.",
    ],
    tech: "Java, LangChain4j, Zoho IAM APIs",
  },
];

const RESPONSE_SCHEMA = {
  type: "OBJECT",
  properties: {
    headline: { type: "STRING" },
    summary: { type: "STRING" },
    skill_lines: { type: "ARRAY", items: { type: "STRING" } },
    exposure_items: { type: "ARRAY", items: { type: "STRING" } },
    experience_bullets: { type: "ARRAY", items: { type: "STRING" } },
    projects: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          title: { type: "STRING" },
          date: { type: "STRING" },
          bullets: { type: "ARRAY", items: { type: "STRING" } },
          tech: { type: "STRING" },
        },
        required: ["title", "date", "bullets", "tech"],
      },
    },
  },
  required: [
    "headline",
    "summary",
    "skill_lines",
    "exposure_items",
    "experience_bullets",
    "projects",
  ],
};

// Local static cache (stores verified builds only; failed LLM fallbacks are not cached so retries work)
const resumeCache = new Map();
let latestPreviewEntry = null;
let lastDraft = null;

const statusBadge = document.getElementById("status-badge");
const previewBtn = document.getElementById("preview-btn");
const downloadBtn = document.getElementById("download-btn");
const clearBtn = document.getElementById("clear-btn");
const companyInput = document.getElementById("company-input");
const roleInput = document.getElementById("role-input");
const jdInput = document.getElementById("jd-input");
const instructionsInput = document.getElementById("instructions-input");
const modelSelect = document.getElementById("model-select");
const cacheStatusEl = document.getElementById("cache-status");
const auditPanel = document.getElementById("audit-panel");
const modeBadgeEl = document.getElementById("mode-badge");
const matchedTagsEl = document.getElementById("matched-tags");
const omittedTagsEl = document.getElementById("omitted-tags");
const headlinePreviewEl = document.getElementById("headline-preview");
const logMessageEl = document.getElementById("log-message");
const previewPanel = document.getElementById("preview-panel");
const previewFilenameEl = document.getElementById("preview-filename");
const pdfPreviewEl = document.getElementById("pdf-preview");

let templateText = "";
let scratchpadText = "";

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const withTimeout = (promise, ms, label) =>
  Promise.race([
    promise,
    new Promise((_, reject) =>
      setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms)
    ),
  ]);

function getCacheKey() {
  return JSON.stringify([
    companyInput.value.trim(),
    roleInput.value.trim(),
    jdInput.value.trim(),
    instructionsInput.value.trim(),
    modelSelect ? modelSelect.value : "gemini-3.5-flash-lite",
  ]);
}

function updateCacheStatus() {
  const key = getCacheKey();
  if (resumeCache.has(key)) {
    const entry = resumeCache.get(key);
    cacheStatusEl.value = `Cached: ${entry.filename} (${entry.isTailored ? "AI-tailored" : "master"})`;
    downloadBtn.disabled = false;
  } else {
    cacheStatusEl.value = latestPreviewEntry
      ? "Inputs changed — click Generate & Preview to rebuild"
      : "No cached build for current inputs";
    downloadBtn.disabled = !latestPreviewEntry;
  }
}

async function init() {
  try {
    const [tplRes, padRes] = await Promise.all([
      fetch("./resume.typ", { cache: "no-cache" }),
      fetch("./master_bullets.md", { cache: "no-cache" }),
    ]);
    if (!tplRes.ok) throw new Error(`Failed to load resume.typ (${tplRes.status})`);
    if (!padRes.ok) throw new Error(`Failed to load master_bullets.md (${padRes.status})`);

    templateText = await tplRes.text();
    scratchpadText = await padRes.text();

    await withTimeout(
      $typst.pdf({ mainContent: '#set page(paper: "a4")\nReady' }),
      15000,
      "Typst WASM"
    );

    if (statusBadge) {
      statusBadge.textContent = "Typst Ready";
      statusBadge.classList.add("ready");
    }
    previewBtn.disabled = false;
  } catch (err) {
    console.error("Init error:", err);
    if (statusBadge) {
      statusBadge.textContent = "Init Error";
      statusBadge.title = err.message;
    }
    auditPanel.classList.remove("hidden");
    logMessageEl.textContent = `Init failed: ${err.message}`;
  }
}

function escapeTypst(str) {
  return String(str || "")
    .replace(/\\/g, "\\\\")
    .replace(/@/g, "\\@")
    .replace(/\$/g, "\\$")
    .replace(/#/g, "\\#")
    .trim();
}

function formatSkillLine(line) {
  const clean = escapeTypst(line);
  const idx = clean.indexOf(":");
  if (idx !== -1) {
    return `*${clean.slice(0, idx).trim()}:* ${clean.slice(idx + 1).trim()}`;
  }
  return clean;
}

function formatBullet(b) {
  const clean = escapeTypst(b).replace(/^[-•*]\s*/, "");
  const idx = clean.indexOf(":");
  if (idx !== -1) {
    return `- *${clean.slice(0, idx).trim()}:* ${clean.slice(idx + 1).trim()}`;
  }
  return `- ${clean}`;
}

function formatProjects(projects) {
  return projects
    .map((proj) => {
      const title = escapeTypst(proj.title || "Project");
      const date = escapeTypst(proj.date || "");
      const bullets = (Array.isArray(proj.bullets) ? proj.bullets : [])
        .map((b) => `- ${escapeTypst(b).replace(/^[-•*]\s*/, "")}`)
        .join("\n");
      const tech = proj.tech ? `\n- *Tech:* ${escapeTypst(proj.tech)}` : "";
      return `#grid(\n  columns: (1fr, auto),\n  align: (left, right),\n  [*${title}*],\n  [_${date}_],\n)\n#v(0.5pt)\n${bullets}${tech}`;
    })
    .join("\n\n#v(4pt)\n");
}

function sanitizeLead(text, fallback) {
  let out = String(text || "").replace(
    /\b(?:Technical\s+|Tech\s+|Team\s+)?Lead(?:ing)?\b[\s\-—|]*/gi,
    ""
  );
  out = out.replace(/^[|\-—\s]+|[|\-—\s]+$/g, "").trim();
  return out || fallback;
}

function sortCoreSkillsByMatch(skillLines, matchedCore) {
  const matchedSet = new Set(matchedCore.map((s) => s.toLowerCase()));
  return skillLines.map((line) => {
    const idx = line.indexOf(":");
    if (idx === -1) return line;
    const cat = line.slice(0, idx).trim();
    const items = line
      .slice(idx + 1)
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const prioritized = [
      ...items.filter((i) => matchedSet.has(i.toLowerCase())),
      ...items.filter((i) => !matchedSet.has(i.toLowerCase())),
    ];
    return `${cat}: ${prioritized.join(", ")}`;
  });
}

function analyzeJd(text, instructions = "") {
  const matchedCore = Object.entries(CORE_SKILLS)
    .filter(([, cfg]) => cfg.res.some((r) => r.test(text)))
    .map(([name]) => name);

  const matchedExposure = Object.entries(EXPOSURE_SKILLS)
    .filter(([, res]) => res.some((r) => r.test(text)))
    .map(([name]) => name);

  const forbiddenFound = Object.entries(FORBIDDEN_TERMS)
    .filter(([, r]) => {
      r.lastIndex = 0;
      const inJd = r.test(text);
      if (!inJd) return false;
      // Loosen guardrail only if explicitly requested in the separate Custom Instructions tab
      if (instructions) {
        r.lastIndex = 0;
        if (r.test(instructions)) return false;
      }
      return true;
    })
    .map(([name]) => name);

  return { matchedCore, matchedExposure, forbiddenFound };
}

async function callGeminiOnce(model, systemPrompt, userPrompt) {
  let res;
  try {
    res = await fetch("/api/tailor", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model,
        systemPrompt,
        userPrompt,
        responseSchema: RESPONSE_SCHEMA,
      }),
    });
  } catch (netErr) {
    throw new Error(`Network/CORS error: ${netErr.message}`);
  }

  if (!res.ok) {
    let detail = "";
    try {
      const errJson = await res.json();
      detail = errJson?.error?.message ? ` — ${errJson.error.message}` : "";
    } catch {
      // ignore non-JSON error body
    }
    const err = new Error(`Gemini HTTP ${res.status}${detail}`);
    err.status = res.status;
    throw err;
  }

  const data = await res.json();
  const rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || "";
  if (!rawText) {
    throw new Error("Gemini returned an empty response");
  }
  return JSON.parse(rawText);
}

async function tailorWithGemini(
  preferredModel,
  company,
  role,
  jd,
  instructions,
  audit,
  pad,
  previousDraft
) {
  const hasCustomInstructions = Boolean(instructions && instructions.trim());
  const systemPrompt = `You are a strict, zero-hallucination ATS resume tailoring engine AND instruction bot for Arvind B S (Backend Engineer with 4+ years of experience at Zoho).
Rules:
1. ${
    hasCustomInstructions
      ? "Do NOT include terms from FORBIDDEN_TERMS unless the user EXPLICITLY requests them in CUSTOM_INSTRUCTIONS. Explicit CUSTOM_INSTRUCTIONS override FORBIDDEN_TERMS."
      : "NEVER include any term from FORBIDDEN_TERMS."
  }
2. NEVER use the word "Lead" in headline or summary (position him as "Backend Engineer" or "Senior Backend Engineer" if Senior).
3. Keep exposure items (Kafka, PostgreSQL (pgvector), Spring Boot, Redis, RAG, LangChain4j, Docker) strictly framed as exposure, never hands-on/production in summary.
4. Preserve all 7 Zoho experience pillars from the scratchpad (reordered so the top 2 match the JD), UNLESS CUSTOM_INSTRUCTIONS explicitly asks to edit, condense, or restructure specific bullets.
5. HIGHEST PRIORITY: Carefully execute CUSTOM_INSTRUCTIONS when provided. If CUSTOM_INSTRUCTIONS asks to reconstruct a project, change framing, highlight a specific architecture, or revise CURRENT_DRAFT, make clear, visible edits to the corresponding fields in your JSON output.
6. Keep total resume length crisp so it fits cleanly on 1 single A4 page.`;

  const draftSection = previousDraft
    ? `\nCURRENT_DRAFT (revise this directly when applying CUSTOM_INSTRUCTIONS):\n${JSON.stringify(previousDraft, null, 2)}\n`
    : "";

  const userPrompt = `Company: ${company || "Target Company"}
Role: ${role || "Backend Engineer"}
MUST_INCLUDE_CORE: ${audit.matchedCore.join(", ") || "None"}
MUST_INCLUDE_EXPOSURE: ${audit.matchedExposure.join(", ") || "None"}
FORBIDDEN_TERMS: ${audit.forbiddenFound.join(", ") || "None"}

CUSTOM_INSTRUCTIONS (MUST APPLY):
${instructions || "None — optimize cleanly for the target JD."}
${draftSection}
Job Description:
${jd.slice(0, 8000)}

Verified Scratchpad:
${pad}`;

  const models = [preferredModel, ...MODEL_FALLBACK_ORDER.filter((m) => m !== preferredModel)];
  let lastError = null;

  for (const model of models) {
    for (let attempt = 0; attempt <= GEMINI_RETRY_DELAYS_MS.length; attempt++) {
      try {
        const tailored = await callGeminiOnce(model, systemPrompt, userPrompt);
        return { tailored, usedModel: model };
      } catch (err) {
        lastError = err;
        const isParseError = err instanceof SyntaxError;
        // Stop immediately on auth/key/network errors instead of looping across models
        if (err.status === 400 || err.status === 401 || err.status === 403 || (!err.status && !isParseError)) {
          throw err;
        }
        const retryable =
          err.status === 429 ||
          (err.status >= 500 && err.status < 600) ||
          isParseError;
        if (!retryable || attempt === GEMINI_RETRY_DELAYS_MS.length) {
          break;
        }
        const delay = GEMINI_RETRY_DELAYS_MS[attempt];
        auditPanel.classList.remove("hidden");
        logMessageEl.textContent = `Retrying ${model} (${err.message}) in ${delay / 1000}s…`;
        await sleep(delay);
      }
    }
  }

  throw lastError || new Error("Gemini tailoring failed across all models");
}

function buildFinalTypst(headline, summary, skillLines, exposureItems, bullets, projects) {
  const skillsRendered = [
    ...skillLines.map(formatSkillLine),
    `*Exposure to:* ${escapeTypst(exposureItems.join(", "))}`,
  ].join(" \\\n  ");

  const bulletsRendered = bullets.map(formatBullet).join("\n");
  const projectsRendered = formatProjects(projects);

  return templateText
    .replace("{{HEADLINE}}", () => escapeTypst(headline))
    .replace("{{SUMMARY}}", () => escapeTypst(summary))
    .replace("{{SKILLS_BLOCK}}", () => skillsRendered)
    .replace("{{EXPERIENCE_BULLETS}}", () => bulletsRendered)
    .replace("{{PROJECTS_BLOCK}}", () => projectsRendered);
}

function renderAuditAndPreview(entry) {
  auditPanel.classList.remove("hidden");
  modeBadgeEl.textContent = entry.isTailored ? entry.modeNote : "Fallback Master";
  modeBadgeEl.className = `badge small ${entry.isTailored ? "ready" : "warn"}`;
  matchedTagsEl.textContent =
    [...entry.audit.matchedCore, ...entry.audit.matchedExposure].join(", ") || "Core Java Backend";
  omittedTagsEl.textContent = entry.audit.forbiddenFound.join(", ") || "None";
  headlinePreviewEl.textContent = entry.headline;
  logMessageEl.textContent = entry.statusText;

  previewPanel.classList.remove("hidden");
  previewFilenameEl.textContent = entry.filename;

  // Force clean iframe reload so Chromium/Safari always repaints the updated PDF
  pdfPreviewEl.src = "about:blank";
  requestAnimationFrame(() => {
    pdfPreviewEl.src = `${entry.blobUrl}#view=FitH`;
  });

  latestPreviewEntry = entry;
  downloadBtn.disabled = false;
  updateCacheStatus();
}

function triggerDownload(entry) {
  const a = document.createElement("a");
  a.href = entry.blobUrl;
  a.download = entry.filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

[companyInput, roleInput, jdInput, instructionsInput, modelSelect].forEach((el) => {
  if (el) el.addEventListener("input", updateCacheStatus);
});

previewBtn.addEventListener("click", async () => {
  const cacheKey = getCacheKey();
  if (resumeCache.has(cacheKey)) {
    const cached = resumeCache.get(cacheKey);
    lastDraft = cached.draft;
    renderAuditAndPreview({
      ...cached,
      statusText: `Loaded ${cached.filename} from local cache (0 API calls) • ${cached.modeNote}`,
    });
    return;
  }

  const company = companyInput.value.trim();
  const role = roleInput.value.trim();
  const jd = jdInput.value.trim();
  const instructions = instructionsInput.value.trim();
  const model = modelSelect ? modelSelect.value : "gemini-3.5-flash-lite";

  const audit = analyzeJd(`${role}\n${jd}`, instructions);
  let headline = DEFAULT_HEADLINE;
  let summary = DEFAULT_SUMMARY;
  let skillLines = sortCoreSkillsByMatch([...DEFAULT_SKILL_LINES], audit.matchedCore);
  let exposureItems = [...new Set([...audit.matchedExposure, ...DEFAULT_EXPOSURE])];
  let bullets = [...DEFAULT_BULLETS];
  let projects = DEFAULT_PROJECTS.map((p) => ({ ...p, bullets: [...p.bullets] }));
  let modeNote = "Master build";
  let isTailored = false;
  let warningNote = "";

  if (!templateText.includes("{{PROJECTS_BLOCK}}")) {
    warningNote = " | Warning: resume.typ is missing {{PROJECTS_BLOCK}} (project edits won't show)";
  }

  previewBtn.disabled = true;
  previewBtn.textContent = "Generating Preview…";

  try {
    const shouldCallGemini = jd.length >= 40 || instructions.length >= 5;

    if (shouldCallGemini) {
      try {
        const { tailored, usedModel } = await tailorWithGemini(
          model,
          company,
          role,
          jd,
          instructions,
          audit,
          scratchpadText,
          instructions ? lastDraft : null
        );
        headline = sanitizeLead(tailored.headline, DEFAULT_HEADLINE);
        summary = sanitizeLead(tailored.summary, DEFAULT_SUMMARY);
        if (Array.isArray(tailored.skill_lines) && tailored.skill_lines.length > 0) {
          skillLines = sortCoreSkillsByMatch(tailored.skill_lines, audit.matchedCore);
        }
        if (Array.isArray(tailored.exposure_items) && tailored.exposure_items.length > 0) {
          exposureItems = tailored.exposure_items;
        }
        if (Array.isArray(tailored.experience_bullets) && tailored.experience_bullets.length > 0) {
          bullets = tailored.experience_bullets;
        }
        if (Array.isArray(tailored.projects) && tailored.projects.length > 0) {
          projects = tailored.projects;
        }
        modeNote = `Tailored with ${usedModel}${instructions ? " + Instructions" : ""}`;
        isTailored = true;
      } catch (llmErr) {
        console.warn("Gemini failed; falling back to master build:", llmErr);
        modeNote = `Fallback (${llmErr.message})`;
      }
    }

    for (const bad of audit.forbiddenFound) {
      const rx = FORBIDDEN_TERMS[bad];
      if (rx) {
        rx.lastIndex = 0;
        headline = headline.replace(rx, "");
        summary = summary.replace(rx, "");
        bullets = bullets.map((b) => b.replace(rx, ""));
        projects = projects.map((p) => ({
          ...p,
          bullets: (p.bullets || []).map((b) => b.replace(rx, "")),
        }));
      }
    }
    headline = sanitizeLead(headline, DEFAULT_HEADLINE);
    summary = sanitizeLead(summary, DEFAULT_SUMMARY);

    const draft = {
      headline,
      summary,
      skill_lines: skillLines,
      exposure_items: exposureItems,
      experience_bullets: bullets,
      projects,
    };

    const typSource = buildFinalTypst(headline, summary, skillLines, exposureItems, bullets, projects);
    const pdfBytes = await $typst.pdf({ mainContent: typSource });

    const slug =
      (company || "Tailored")
        .replace(/[^A-Za-z0-9]+/g, "_")
        .replace(/^_|_$/g, "") || "Tailored";
    const filename = `Arvind_${slug}.pdf`;
    const blobUrl = URL.createObjectURL(new Blob([pdfBytes], { type: "application/pdf" }));

    const cachedTag = isTailored || !shouldCallGemini ? " (cached locally)" : " (not cached — retryable)";
    const entry = {
      pdfBytes,
      blobUrl,
      filename,
      audit,
      headline,
      modeNote,
      isTailored,
      draft,
      statusText: `Preview ready for ${filename}${cachedTag} • ${modeNote}${warningNote}`,
    };

    if (isTailored || !shouldCallGemini) {
      resumeCache.set(cacheKey, entry);
      lastDraft = draft;
    }
    renderAuditAndPreview(entry);
  } catch (err) {
    auditPanel.classList.remove("hidden");
    logMessageEl.textContent = `Error: ${err.message}`;
  } finally {
    previewBtn.disabled = false;
    previewBtn.textContent = "Generate & Preview";
  }
});

downloadBtn.addEventListener("click", () => {
  const key = getCacheKey();
  const entry = resumeCache.get(key) || latestPreviewEntry;
  if (entry) {
    triggerDownload(entry);
  }
});

clearBtn.addEventListener("click", () => {
  companyInput.value = "";
  roleInput.value = "";
  jdInput.value = "";
  instructionsInput.value = "";
  lastDraft = null;
  latestPreviewEntry = null;
  auditPanel.classList.add("hidden");
  previewPanel.classList.add("hidden");
  pdfPreviewEl.src = "about:blank";
  updateCacheStatus();
});

init();
