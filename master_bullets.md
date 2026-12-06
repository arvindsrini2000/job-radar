# Verified Master Scratchpad — Arvind B S

## Summary Variants
- **Default / General Backend:** Backend Engineer with 4+ years of experience designing, building, and operating production-grade distributed systems, backend platform services, and enterprise authorization frameworks. Proven track record of scaling mission-critical platforms for 10M+ users, monitoring performance and diagnostic metrics, and executing zero-downtime migrations. Hands-on backend experience utilizing Java and SQL, complemented by exposure to Spring Boot, Kafka, AI/LLM agent frameworks, and RAG vector search integration.
- **Data Platform & High-Throughput:** Backend & Data Platform Engineer with 4+ years of experience building HDFS-based high-volume audit platforms with ORC columnar compression, hourly batch ingestion pipelines persisting 100M+ daily events under strict SLAs, and Apache Spark distributed query engines, alongside zero-downtime REST API migrations and MySQL transactional wrappers.
- **Platform Architecture & Security:** Backend Engineer specializing in Hexagonal Architecture, CQRS, unified RBAC gateways, custom YAML/JEXL policy DSLs, and thread-safe rule-based membership frameworks serving 10M+ users and 15M daily API calls.

## Verified Core Skills (Exact Categories)
- **Programming Languages:** Java, SQL
- **Frameworks & Platforms:** Apache Spark, Apache Tomcat, Protocol Buffers
- **Databases & Storage:** MySQL, HDFS (ORC & MapFile)
- **Architecture & Patterns:** Distributed Systems, Backend Platform Development, Idempotent API Design, Event-Driven Architecture, DSL Design, RBAC, Multi-tenant Architecture, CQRS, Hexagonal Architecture
- **Tools & Testing:** Git, Maven, Ant, TestNG, JEXL
- **Exposure to (Strictly Limited):** Kafka, PostgreSQL (pgvector), Spring Boot, Redis, RAG, LangChain4j, Docker

## Zoho Corporation Pvt Ltd — Verified Experience Bullets (ALL 7 MUST BE PRESERVED)
- **Mission-Critical Centralized Authorization Architecture:** Drive technical design for a unified RBAC system serving as a security-critical access control gateway. Leveraged Hexagonal Architecture and CQRS to decouple backend logic and optimize read-heavy evaluations for complex enterprise scenarios.
- **Server-Side Access Control Policy Engine:** Co-designed the company's IAM Policy Language (IPL), a custom YAML-based DSL serving as the server-side ACL layer across backend APIs. Pre-validated policies via JEXL at build-time to eliminate runtime overhead and ensure rapid, reliable policy enforcement.
- **High-Scale Identity Provisioning & Concurrency:** Revamped Zoho's core Groups platform serving 10M+ users, resolving 100+ critical bugs. Engineered a dynamic rule-based membership framework with rigorous concurrency and thread-safety controls for bulk data processing and mid-population joins.
- **Low-Latency Resilient API Migration:** Led architectural overhaul of the UnifiedGroups schema across 100+ legacy RESTful backend services handling 15M daily calls. Applied idempotent design principles to guarantee zero downtime and optimal service performance.
- **Core Framework Transaction Consistency:** Engineered a framework-level transactional wrapper leveraging MySQL native transactions. Enabled strict database atomicity, ensuring automated rollbacks for Redis cache operations and audit logs during downstream failures.
- **Distributed Audit & Performance Monitoring:** Built an HDFS-based high-volume audit platform with ORC columnar compression. Developed an hourly batch ingestion pipeline persisting 100M+ daily events under strict SLAs, accompanied by an Apache Spark distributed query engine for operational troubleshooting and performance analysis.
- **Incident Response & Diagnostics:** Act as the primary on-call technical escalation point, monitoring service metrics and failures to rapidly diagnose root causes and maintain strict SLA compliance across mission-critical systems.

## Verified Projects
- **Enterprise RAG Knowledge Engine (GitHub) (10/2026 - Present):** Architected a stateful Retrieval-Augmented Generation (RAG) backend utilizing Java, Spring Boot, and PostgreSQL (pgvector) to transform personal and enterprise notes into a searchable vector knowledge base. Engineered custom Markdown AST parsers for logical document chunking and utilized JSONB metadata isolation for vector similarity search, alongside real-time token streaming via Spring ResponseBodyEmitter. Tech: Java, Spring Boot, LangChain4j, RAG, PostgreSQL (pgvector), Docker, Server-Sent Events (SSE), CommonMark.
- **Multi-Agent IAM Orchestration (05/2026 - Present):** Developed an experimental multi-agent orchestration framework prototype using LangChain4j and Java to automate enterprise infrastructure tasks through natural language. Integrated LLM-driven execution flows to securely invoke backend APIs for automated session management and group creation workflows. Tech: Java, LangChain4j, Zoho IAM APIs.
