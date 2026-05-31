"""{{service_name}} — Python microservice scaffolded by the IDP."""

import logging
import os

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="{{service_name}}",
    description="Microservice owned by team: {{team}}",
    version="0.1.0",
)


class HealthResponse(BaseModel):
    status: str
    service: str


@app.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(status="ok", service="{{service_name}}")


@app.get("/")
async def root():
    return {"message": "Hello from {{service_name}}"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "{{port}}"))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
