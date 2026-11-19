from fastapi import FastAPI
from app.api.receipts import router as receipt_router

app = FastAPI(title="PayLense AI", version="0.1.0", description="EasyPay AI receipt extraction prototype")
app.include_router(receipt_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
