"""Monthly spending summaries use confirmed, normalized records only."""
import re
from datetime import date
from decimal import Decimal
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query
from app.api.auth import current_user
from app.core.database import db

router = APIRouter(prefix="/v1/reports", tags=["reports"])


@router.get("/monthly")
def monthly_report(
    user_id: Annotated[int, Depends(current_user)],
    month: str | None = Query(default=None, description="YYYY-MM (defaults to current month)"),
):
    month = month or date.today().strftime("%Y-%m")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(422, "month must be YYYY-MM")
    with db() as connection:
        rows = connection.execute(
            """SELECT r.reporting_amount, r.review_status, r.document_type, c.id AS category_id,
                      c.name AS category_name
               FROM receipts AS r
               LEFT JOIN categories AS c ON c.id=r.category_id AND c.user_id=r.user_id
               WHERE r.user_id=? AND substr(r.receipt_date,1,7)=?""",
            (user_id, month),
        ).fetchall()

    category_totals: dict[int, dict] = {}
    excluded: dict[str, int] = {}
    total = Decimal("0")
    for row in rows:
        if row["review_status"] != "confirmed" or row["reporting_amount"] is None:
            status = row["review_status"]
            excluded[status] = excluded.get(status, 0) + 1
            continue
        value = Decimal(row["reporting_amount"])
        total += value
        key = row["category_id"]
        if key not in category_totals:
            category_totals[key] = {"category_id": key, "category": row["category_name"], "amount": Decimal("0"), "count": 0}
        category_totals[key]["amount"] += value
        category_totals[key]["count"] += 1
    by_category = [
        {**v, "amount": str(v["amount"].quantize(Decimal("0.01")))}
        for v in sorted(category_totals.values(), key=lambda item: -item["amount"])
    ]
    return {
        "month": month, "currency": "EGP", "total_spent": str(total.quantize(Decimal("0.01"))),
        "by_category": by_category, "excluded_receipts": excluded,
        "included_count": sum(item["count"] for item in by_category),
    }
