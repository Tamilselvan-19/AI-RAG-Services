# Legacy Java / Spring Boot implementation

The original AI RAG service was built with Java and Spring Boot. Its source is
preserved in the original repository's history at commit
[`abc3c82`](https://github.com/Tamilselvan-19/AI-Powered-RAG-Microservices-Platform/commit/abc3c82).

A reference copy is included under
[`legacy/java-springboot/`](../legacy/java-springboot/) so the new repository has
the complete RAG implementation history in one place. It is not part of the
Python runtime.

## What the legacy implementation contains

- Spring Boot REST controllers for authentication, chat, ingestion, and queries
- JWT authentication and Spring Security filters
- MySQL persistence with Spring Data JPA
- Kafka producers, consumers, and topic configuration
- Embedding and vector-store configuration
- The original static dashboard
- A Maven wrapper and Docker Compose stack for MySQL, Redis, Kafka, and Zookeeper

## Preservation guarantee

The original repository — `Tamilselvan-19/AI-Powered-RAG-Microservices-Platform` —
was not renamed, deleted, force-pushed, or rewritten during this reorganization.
Its branches, commits, and Java-era history remain intact.

The Java reference copy contains only one change: secret-like placeholder values
in `application.properties` were converted to environment-variable placeholders
so the new public repository cannot accidentally expose credentials.

## Which implementation should I use?

Use the Python/FastAPI service at the repository root for the maintained
implementation and the live Render deployment. The Java/Spring Boot directory is
kept for reference and for the original Kafka/embedding architecture.
