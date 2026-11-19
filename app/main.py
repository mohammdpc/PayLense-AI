"""Single-app Pay-Lens HTTP API."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.database import initialize_database
from app.api.auth import router as auth_router
from app.api.categories import router as category_router
from app.api.receipts import router as receipt_router
from app.api.reports import router as report_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="Pay-Lens", version="1.0.0",
    description="Receipt intelligence, user categories, validated expenses and monthly reports",
    lifespan=lifespan,
)
app.include_router(auth_router)
app.include_router(category_router)
app.include_router(receipt_router)
app.include_router(report_router)


@app.get("/")
def root():
    return {"app": "Pay-Lens", "docs": "/docs"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
