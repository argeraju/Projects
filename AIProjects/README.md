# AI Projects

These applications demonstrate modular FastAPI services for RAG, code review,
customer support, multi-agent workflows, and SQL assistance.

## Shared production practices

- Environment-based configuration and secrets in `.env.example`
- Versioned prompt modules with explicit prompt-injection defenses
- Pydantic or Pydantic-backed structured outputs
- Input and file upload limits
- Read-only SQL enforcement and explicit ticket confirmation
- Request IDs and latency/status logging
- Configurable model timeouts and retries
- Evaluation datasets under each project's `evaluations/` directory
- Dockerfiles for API deployment
- GitHub Actions CI for all project test suites

Never commit `.env`, API keys, private documents, resumes, or production databases.
