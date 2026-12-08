"""GET /api/invoices — invoice list and detail."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from .. import schemas
from .. import models
from ..database import engine, get_db

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("", response_model=schemas.InvoicePage)
def list_invoices(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    priority: Optional[str] = Query(None, pattern="^(High|Medium|Low)$"),
    country: Optional[str] = Query(None, min_length=1, max_length=100),
    db: Session = Depends(get_db),
):
    """Invoice list, paginated, optional filter by priority / country."""
    q = db.query(models.Invoice)
    if priority:
        q = q.filter(models.Invoice.priority == priority)
    if country:
        q = q.filter(models.Invoice.country == country)

    total = q.count()
    items = (q.order_by(models.Invoice.invoice_date.desc())
              .offset((page - 1) * limit)
              .limit(limit)
              .all())
    return schemas.InvoicePage(
        items=[schemas.InvoiceOut.model_validate(i) for i in items],
        total=total,
        page=page,
        limit=limit,
    )


@router.get("/{invoice_no}", response_model=schemas.InvoiceDetail)
def invoice_detail(invoice_no: str, db: Session = Depends(get_db)):
    """One invoice + its raw line items (from the raw_orders table)."""
    inv = (db.query(models.Invoice)
           .filter(models.Invoice.invoice_no == invoice_no)
           .first())
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found")

    with engine.connect() as conn:
        rows = conn.exec_driver_sql(
            "SELECT stock_code, description, quantity, unit_price "
            "FROM raw_orders WHERE invoice_no = %s",
            (invoice_no,),
        ).fetchall()

    # Skip lines whose quantity / price are not valid numbers
    lines = []
    for stock_code, description, quantity, unit_price in rows:
        try:
            lines.append(schemas.LineOut(
                stock_code=stock_code or "",
                description=description or "",
                quantity=int(float(quantity)),
                unit_price=float(unit_price),
            ))
        except (TypeError, ValueError):
            continue

    detail = schemas.InvoiceDetail.model_validate(inv)
    detail.lines = lines
    return detail
