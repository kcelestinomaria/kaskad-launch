import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.api.account import router as account
from app.api.routes import api
from app.core.config import settings
from app.core.security import Guard

logging.basicConfig(level=logging.INFO)
app = FastAPI(title="KASKAD", version="0.1.0", description="Evidence-linked digital resilience intelligence.", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(GZipMiddleware, minimum_size=1200)
app.add_middleware(Guard)
app.add_middleware(CORSMiddleware, allow_origins=settings().cors_origins.split(","), allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                   allow_headers=["Content-Type", "X-Workspace-Key", "Authorization"])
app.include_router(api)
app.include_router(account)
