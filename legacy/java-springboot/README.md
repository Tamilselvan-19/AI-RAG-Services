# Legacy Java / Spring Boot implementation

This directory preserves the original Java RAG service as a reference. It is **not** used by the Python/FastAPI runtime at the repository root.

The Java implementation includes:

- Spring Boot REST controllers for auth, chat, ingestion, and queries
- JWT authentication and Spring Security configuration
- MySQL persistence with Spring Data JPA
- Kafka producers/consumers for document and query events
- Embedding and vector-store configuration
- The original static dashboard

It was exported unchanged from the original repository at commit
[`abc3c82`](https://github.com/Tamilselvan-19/AI-Powered-RAG-Microservices-Platform/commit/abc3c82),
except that secret-like placeholder values in
`src/main/resources/application.properties` were replaced with environment-variable placeholders.

The original repository was not modified, renamed, or deleted.

## Running the legacy service

The original stack expects MySQL, Redis, and Kafka. Configuration lives in
`src/main/resources/application.properties`; provide secrets through environment
variables such as `GROQ_API_KEY`, `MYSQL_PASSWORD`, and `JWT_SECRET`.

```bash
./mvnw spring-boot:run
```

For the maintained implementation, use the Python service at the repository root.
