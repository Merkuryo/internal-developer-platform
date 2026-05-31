# {{service_name}}

> Microservice owned by **{{team}}** | Scaffolded via IDP

## Quick Start

```bash
pip install -r requirements.txt
python main.py
```

## Docker

```bash
docker build -t {{service_name}}:latest .
docker run -p {{port}}:{{port}} {{service_name}}:latest
```

## Endpoints

- `GET /health` — Liveness probe
- `GET /` — Root endpoint
