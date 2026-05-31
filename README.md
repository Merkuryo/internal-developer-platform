# Internal Developer Platform (IDP)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?logo=fastapi)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?logo=postgresql)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis)
![License](https://img.shields.io/badge/License-MIT-green)

> A lightweight **Internal Developer Platform** built with FastAPI + PostgreSQL + Redis, featuring a service catalog, golden-path templates, and deployment pipeline simulation — all behind a professional dark-themed web UI.

## What is an IDP?

An Internal Developer Platform (IDP) is a self-service layer that **abstracts platform complexity** from application developers. Instead of requiring teams to understand Kubernetes, Terraform, and CI/CD pipelines, an IDP provides:

- 📦 **Service Catalog** — a single source of truth for all services (ownership, tech stack, health, docs)
- 🏗️ **Golden Path Templates** — opinionated, pre-configured project scaffolds to get teams started quickly
- 🚀 **Self-Service Deployments** — push-button deploys without needing to understand the pipeline
- 📊 **Visibility** — who owns what, what's deployed where, and its health status

Famous real-world examples: Spotify's [Backstage](https://backstage.io/), Uber's [Runway](https://eng.uber.com/runway/), and Netflix's [Paved Road](https://netflixtechblog.com/how-we-build-code-at-netflix-c5d9bd727f15).

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Browser (port 3000)                           │
│               Vanilla JS Single-Page App                         │
│         ┌────────────────────────────────────┐                  │
│         │   Service Catalog | Templates | Jobs│                  │
│         └──────────────┬─────────────────────┘                  │
└──────────────────────  │  ──────────────────────────────────────┘
                         │ HTTP / REST
┌────────────────────────▼────────────────────────────────────────┐
│                    nginx (port 3000)                              │
│             Static files + API proxy /api/ → :8000               │
└────────────────────────┬────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────────┐
│                 FastAPI API (port 8000)                           │
│                                                                   │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐     │
│  │   /services  │  │  /templates  │  │ /scaffold (→ .zip) │     │
│  │   CRUD +     │  │  + /scaffold │  │                    │     │
│  │   /deploy    │  └──────────────┘  └────────────────────┘     │
│  └──────┬───────┘                                                │
│         │                                                         │
│  ┌──────▼──────┐          ┌─────────────────────────────┐       │
│  │  SQLAlchemy │          │  Background Deploy Simulator  │       │
│  │  (async)    │          │  PENDING → RUNNING → SUCCESS  │       │
│  └──────┬──────┘          └──────────┬──────────────────┘       │
└─────────┼──────────────────────────── │ ──────────────────────┘
          │                             │
┌─────────▼──────┐         ┌────────────▼────────┐
│  PostgreSQL:5432│         │    Redis:6379         │
│  service catalog│         │   deploy job state   │
└─────────────────┘         └─────────────────────┘
```

## Features

| Feature | Description |
|---------|-------------|
| 📦 Service Catalog | Register, list, update, delete services with full metadata |
| 🔍 Search & Filter | Filter by team, health status, or free-text search |
| 📊 Health Dashboard | Real-time stats: healthy/degraded/down counts |
| 🚀 Mock Deployments | Trigger deployments, poll job status, live log streaming |
| 🏗️ Template Gallery | 3 golden-path templates: Python, Node.js, Terraform |
| ⬇️ Scaffold ZIP | Download a ready-to-use scaffolded project as a .zip |
| 🌙 Dark UI | Professional dark-themed SPA with zero external dependencies |
| 📖 OpenAPI Docs | Auto-generated at `/docs` and `/redoc` |

## Quick Start

### Prerequisites

- Docker & Docker Compose
- (Optional) Python 3.12+ for local development

### Start the full stack

```bash
git clone https://github.com/yourorg/internal-developer-platform.git
cd internal-developer-platform
docker compose up -d
```

### Seed with example data

```bash
# Wait for services to be healthy, then seed
docker compose exec api python /scripts/seed.py

# Or run directly if running locally
pip install -r requirements.txt
DATABASE_URL="postgresql+asyncpg://idp:idppassword@localhost:5432/idpdb" python scripts/seed.py
```

### Access the platform

| Service | URL |
|---------|-----|
| 🌐 Web UI | http://localhost:3000 |
| 📖 API Docs (Swagger) | http://localhost:8000/docs |
| 📖 API Docs (ReDoc) | http://localhost:8000/redoc |
| 🔌 API directly | http://localhost:8000 |

## API Reference

### Service Catalog

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/services` | List all services (`?team=platform&limit=50`) |
| `POST` | `/services` | Register a new service |
| `GET` | `/services/{name}` | Get service details |
| `PUT` | `/services/{name}` | Update service metadata |
| `DELETE` | `/services/{name}` | Remove a service |

### Deployments

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/services/{name}/deploy` | Trigger a deployment → returns `job_id` |
| `GET` | `/jobs/{job_id}` | Poll deployment status + logs |

### Templates & Scaffolding

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/templates` | List available templates |
| `POST` | `/scaffold` | Scaffold a new service → returns `.zip` |

### Example API calls

```bash
# Register a service
curl -X POST http://localhost:8000/services \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "my-service",
    "description": "My awesome service",
    "team": "platform",
    "tech_stack": ["python", "fastapi"],
    "repo_url": "https://github.com/org/my-service"
  }'

# Trigger a deployment
curl -X POST http://localhost:8000/services/my-service/deploy \
  -H 'Content-Type: application/json' \
  -d '{"image_tag": "v1.2.3", "environment": "staging"}'

# Scaffold a new Python microservice
curl -X POST http://localhost:8000/scaffold \
  -H 'Content-Type: application/json' \
  -d '{
    "template_id": "python-microservice",
    "service_name": "order-service",
    "team": "commerce",
    "variables": {"port": "8080", "python_version": "3.12"}
  }' --output order-service.zip
```

## Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Start postgres and redis only
docker compose up -d postgres redis

# Run API in hot-reload mode
DATABASE_URL="postgresql+asyncpg://idp:idppassword@localhost:5432/idpdb" \
REDIS_URL="redis://localhost:6379/0" \
uvicorn api.main:app --reload --port 8000

# Seed the database
python scripts/seed.py
```

## Project Structure

```
internal-developer-platform/
├── api/
│   ├── main.py          # FastAPI app, all routes
│   ├── models.py        # Pydantic models (Service, Template, DeployJob)
│   ├── catalog.py       # SQLAlchemy CRUD for service catalog
│   └── templates/       # Golden-path template files
│       ├── python-microservice/
│       ├── node-microservice/
│       └── terraform-module/
├── ui/
│   ├── index.html       # Single-page dashboard
│   └── styles.css       # Dark theme CSS
├── scripts/
│   └── seed.py          # Seed DB with example services
├── docker-compose.yml   # Full stack: api + ui + postgres + redis
├── Dockerfile.api       # API container image
├── nginx.conf           # nginx config for UI
├── requirements.txt     # Python dependencies
└── .github/
    └── workflows/
        └── ci.yml       # Build + integration tests
```

## Golden Path Templates

### Python Microservice
FastAPI service with health check, structured logging, Dockerfile, and GitHub Actions CI. Variables: `service_name`, `team`, `port`, `python_version`.

### Node.js Microservice
Express.js service with TypeScript, Jest tests, Dockerfile. Variables: `service_name`, `team`, `port`, `node_version`.

### Terraform Module
Reusable Terraform module skeleton with variables, outputs, and examples. Variables: `module_name`, `team`, `cloud_provider`, `terraform_version`.

## Technology Choices

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| API | FastAPI + Python 3.12 | Async, type-safe, auto OpenAPI docs |
| ORM | SQLAlchemy 2.0 (async) | Production-grade, async support |
| Database | PostgreSQL 16 | ACID compliance, JSON columns |
| Cache/Jobs | Redis 7 | Fast, TTL-based job state storage |
| UI | Vanilla JS | Zero build step, no framework dependency |
| Container | Docker Compose | Simple local + CI stack |

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Ensure `ruff check api/` passes
4. Open a pull request

## License

MIT © 2024
