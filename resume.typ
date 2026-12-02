#set page(
  paper: "a4",
  margin: (x: 1.25cm, y: 1.05cm),
)

#set text(
  font: ("Helvetica Neue", "Inter", "Arial"),
  size: 9.2pt,
  fill: rgb("#1F2937"),
)

#set par(
  leading: 0.62em,
  spacing: 0.72em,
  justify: false,
)

#set list(
  indent: 4pt,
  body-indent: 5pt,
  spacing: 0.52em,
)

// Pure Typst Vector Icons
#let icon-mail = box(width: 9pt, height: 6.5pt, baseline: 1.1pt, {
  rect(width: 9pt, height: 6.5pt, radius: 1pt, stroke: 0.75pt + rgb("#374151"))
  place(top + left, line(start: (0.4pt, 0.5pt), end: (4.5pt, 3.6pt), stroke: 0.75pt + rgb("#374151")))
  place(top + left, line(start: (8.6pt, 0.5pt), end: (4.5pt, 3.6pt), stroke: 0.75pt + rgb("#374151")))
})

#let icon-phone = box(width: 6pt, height: 8.5pt, baseline: 1.4pt, {
  rect(width: 6pt, height: 8.5pt, radius: 1.1pt, stroke: 0.75pt + rgb("#374151"))
  place(top + center, dy: 1.2pt, line(length: 2pt, stroke: 0.65pt + rgb("#374151")))
  place(bottom + center, dy: -1.1pt, circle(radius: 0.55pt, fill: rgb("#374151")))
})

#let icon-linkedin = box(
  width: 8.2pt,
  height: 8.2pt,
  baseline: 1.3pt,
  fill: rgb("#0A66C2"),
  radius: 1.3pt,
  align(center + horizon, move(dy: -0.45pt, text(fill: white, weight: "bold", size: 6.2pt, "in")))
)

#let icon-pin = box(width: 7pt, height: 8.5pt, baseline: 1.4pt, {
  place(top + left, dx: 0.9pt, dy: 0.2pt, circle(radius: 2.6pt, fill: rgb("#374151")))
  place(top + left, dx: 1.22pt, dy: 4.05pt, polygon(
    fill: rgb("#374151"),
    (0pt, 0pt),
    (4.56pt, 0pt),
    (2.28pt, 4.15pt),
  ))
  place(top + left, dx: 2.5pt, dy: 1.8pt, circle(radius: 1.0pt, fill: white))
})

#let section-header(title) = {
  v(7pt)
  text(size: 9.6pt, weight: "bold", tracking: 0.4pt, fill: rgb("#111827"), upper(title))
  v(-5pt)
  line(length: 100%, stroke: 0.65pt + rgb("#9CA3AF"))
  v(2pt)
}

// ==============================================================================
// HEADER
// ==============================================================================
#align(center)[
  #text(size: 16.5pt, weight: "bold", fill: rgb("#111827"))[Arvind B S] \
  #v(2pt)
  #text(size: 10pt, weight: "medium", fill: rgb("#374151"))[{{HEADLINE}}] \
  #v(4pt)
  #text(size: 8.8pt, fill: rgb("#374151"))[
    #icon-mail #h(2.5pt) #link("mailto:arvindsrini2000@gmail.com")[arvindsrini2000\@gmail.com]
    #h(11pt)
    #icon-phone #h(2.5pt) (+91) 8825736539
    #h(11pt)
    #icon-linkedin #h(2.5pt) #link("https://www.linkedin.com/in/arvind-srinivasan-46207a172/")[in/arvind-srinivasan]
    #h(11pt)
    #icon-pin #h(2.5pt) Chennai, Tamil Nadu, India
  ]
]

// ==============================================================================
// SUMMARY
// ==============================================================================
#section-header("Summary")
{{SUMMARY}}

// ==============================================================================
// SKILLS
// ==============================================================================
#section-header("Skills")
#par(leading: 0.68em, spacing: 0.55em)[
  {{SKILLS_BLOCK}}
]

// ==============================================================================
// WORK EXPERIENCE
// ==============================================================================
#section-header("Work Experience")

#grid(
  columns: (1fr, auto),
  align: (left, right),
  [*Zoho Corporation Pvt Ltd*],
  [_Chennai, Tamil Nadu, India_],
)
#v(-3pt)
#text(size: 9pt)[
  _Lead - Engineering (Nov 2026 - Present)_ \
  _Member of Technical Staff (Including Training) (Aug 2021 - Oct 2026)_
]
#v(1pt)
Promoted to Lead - Engineering. Own and evolve critical backend and data platform infrastructure for 10M+ users. Take complete accountability for operational health, observability, and SLA compliance across systems handling tens of millions of daily requests. Directly mentor 3 junior engineers.
#v(1pt)
{{EXPERIENCE_BULLETS}}

// ==============================================================================
// PROJECTS
// ==============================================================================
#section-header("Projects")

#grid(
  columns: (1fr, auto),
  align: (left, right),
  [*Multi-Agent IAM Orchestration*],
  [_05/2026 - Present_],
)
#v(-2pt)
- Built a multi-agent orchestration prototype using Java and LangChain to delegate Zoho IAM API operations through natural-language workflows.
- Designed task-routing agents for group provisioning and user session management with structured validation against backend APIs.

#v(3pt)
#grid(
  columns: (1fr, auto),
  align: (left, right),
  [*Second Brain RAG — Note-Taking Knowledge Engine (GitHub)*],
  [_10/2026 - Present_],
)
#v(-2pt)
- Built a note-taking application enabling automated semantic search over past Markdown and PDF notes using Java, Spring Boot, LangChain4j, and PostgreSQL (pgvector).
- Implemented CommonMark AST chunking and Server-Sent Events (SSE) streaming to deliver low-latency, context-grounded retrieval over personal knowledge bases.

// ==============================================================================
// EDUCATION
// ==============================================================================
#section-header("Education")

#grid(
  columns: (1fr, auto),
  align: (left, right),
  row-gutter: 3.5pt,
  [*B.E. in Computer Science*],
  [*Kumaraguru College of Technology, Coimbatore* #h(4pt) _2018 - 2022_],
  [CGPA: 9.07],
  [],
  [*High School*],
  [*Holy Cross Matriculation Higher Secondary School, Salem*],
  [Percentage: 93.25%],
  [],
)
