<h1 align="center">Safe Production Data Access Architecture</h1>

<p align="center">
  <a href="README.md">Overview</a> |
  <a href="docs/SETUP_GUIDE.md">Setup Guide</a> |
  <a href="docs/USER_GUIDE.md">User Guide</a> |
  <a href="docs/TROUBLESHOOTING_GUIDE.md">Troubleshooting Guide</a>
</p>

## Project overview

Safe AI Data Architecture is an IT capstone project exploring how AI reporting agents can interact with enterprise-style databases without being granted direct access to sensitive production data. It combines a natural-language web interface, a FastAPI backend, a LangChain/Ollama SQL-generating agent, a deterministic security proxy and separate PostgreSQL replicas.

The application is designed around three security principles: minimize the data exposed to the AI system, enforce access controls at the proxy and database layers, and record user and system activity for monitoring and auditing.

### Architecture

![Safe AI Data Architecture — reporting workflow and security controls](Misc/safe-ai-architecture.png)

The diagram illustrates the reporting workflow: a user submits a natural-language question; the backend authenticates the request, asks the AI agent to generate SQL, and sends that SQL through the security proxy. The proxy validates the query and runs allowed read-only operations against a replicated database, not the production-style source. Data replication and masking prepare separate full and masked reporting replicas, while role-based routing determines which replica an authorized application user can access. The system also records activity in its audit and monitoring layer.

**Key components:** FastAPI, PostgreSQL, Docker Compose, Ollama, LangChain, a SQLGlot-based validation proxy, database replication and masking, a browser-based interface, and SQLite-backed application account/audit storage.

**Roles:** Administrators can manage accounts and view logs; managers have reporting and dashboard access; regular users have reporting-focused access to the masked replica. AI-generated SQL remains subject to proxy validation for every role.

---
