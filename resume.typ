#set page(
  paper: "a4",
  margin: (x: 1.2cm, y: 0.95cm),
)

#set text(
  font: ("Helvetica Neue", "Inter", "Arial"),
  size: 8.8pt,
  fill: rgb("#1F2937"),
)

#set par(
  leading: 0.58em,
  spacing: 0.64em,
  justify: false,
)

#set list(
  indent: 4pt,
  body-indent: 5pt,
  spacing: 0.42em,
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
  v(6pt)
  text(size: 9.3pt, weight: "bold", tracking: 0.4pt, fill: rgb("#111827"), upper(title))
  v(-4pt)
  line(length: 100%, stroke: 0.65pt + rgb("#9CA3AF"))
  v(2pt)
}

// ==============================================================================
// HEADER
// ==============================================================================
#align(center)[
  #text(size: 16pt, weight: "bold", fill: rgb("#111827"))[Arvind B S] \
  #v(1.5pt)
  #text(size: 9.8pt, weight: "medium", fill: rgb("#374151"))[{{HEADLINE}}] \
  #v(3pt)
  #text(size: 8.6pt, fill: rgb("#374151"))[
    #icon-mail #h(2.5pt) #link("mailto:arvindsrini2000@gmail.com")[arvindsrini2000\@gmail.com]
    #h(10pt)
    #icon-phone #h(2.5pt) (+91) 8825736539
    #h(10pt)
    #icon-linkedin #h(2.5pt) #link("https://www.linkedin.com/in/arvind-srinivasan-46207a172/")[in/arvind-srinivasan]
    #h(10pt)
    #icon-pin #h(2.5pt) Chennai, India (Open to Relocate)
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
#par(leading: 0.62em, spacing: 0.45em)[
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
#v(-1pt)
#text(size: 8.6pt)[
  _Lead - Engineering (Nov 2026 - Present)_ \
  _Member of Technical Staff (May 2022 - Oct 2026)_
]
#v(2pt)
Own and evolve mission-critical IAM infrastructure and backend platform services at Zoho handling tens of millions of daily requests. Responsible for monitoring service performance and failures, diagnosing root causes, and ensuring high availability and reliability across distributed environments.
#v(2pt)
{{EXPERIENCE_BULLETS}}

// ==============================================================================
// PROJECTS
// ==============================================================================
#section-header("Projects")

#grid(
  columns: (1fr, auto),
  align: (left, right),
  [*Enterprise RAG Knowledge Engine (GitHub)*],
  [_10/2026 - Present_],
)
#v(0.5pt)
- Architected a stateful Retrieval-Augmented Generation (RAG) backend utilizing Java, Spring Boot, and PostgreSQL (pgvector) to transform personal and enterprise notes into a searchable vector knowledge base.
- Engineered custom Markdown AST parsers for logical document chunking and utilized JSONB metadata isolation for vector similarity search, alongside real-time token streaming via Spring ResponseBodyEmitter.
- *Tech:* Java, Spring Boot, LangChain4j, RAG, PostgreSQL (pgvector), Docker, Server-Sent Events (SSE), CommonMark

#v(4pt)
#grid(
  columns: (1fr, auto),
  align: (left, right),
  [*Multi-Agent IAM Orchestration*],
  [_05/2026 - Present_],
)
#v(0.5pt)
- Developed an experimental multi-agent orchestration framework prototype using LangChain4j and Java to automate enterprise infrastructure tasks through natural language.
- Integrated LLM-driven execution flows to securely invoke backend APIs for automated session management and group creation workflows.
- *Tech:* Java, LangChain4j, Zoho IAM APIs

// ==============================================================================
// EDUCATION
// ==============================================================================
#section-header("Education")

#grid(
  columns: (1fr, auto),
  align: (left, right),
  row-gutter: 2.5pt,
  [*B.E. in Computer Science*],
  [*Kumaraguru College of Technology, Coimbatore* #h(4pt) _2018 - 2022_],
  [CGPA: 9.07],
  [],
)
#v(3pt)
#grid(
  columns: (1fr, auto),
  align: (left, right),
  row-gutter: 2.5pt,
  [*High School*],
  [*Holy Cross Matriculation Higher Secondary School, Salem*],
  [Percentage: 93.25%],
  [],
)
