"""GET /api/stats — aggregated statistics for the dashboard."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from .. import schemas
from .. import models
from ..database import get_db

router = APIRouter(tags=["stats"])


def _get_summary(db: Session) -> tuple[int, float, float]:
    """Total invoices, total revenue and average value per invoice."""
    # Both aggregates in one query to reduce database round-trips
    total_invoices, total_revenue = (
        db.query(
            func.count(models.Invoice.invoice_no),
            func.coalesce(func.sum(models.Invoice.total_amount), 0),  # avoid None on an empty table
        ).one()
    )
    total_invoices = int(total_invoices or 0)
    revenue = round(float(total_revenue or 0), 2)
    avg = round(revenue / total_invoices, 2) if total_invoices else 0.0  # avoid divide-by-zero
    return total_invoices, revenue, avg


def _get_priority_distribution(
    db: Session, total_invoices: int
) -> list[schemas.PriorityCount]:
    """Counts and percentage distribution by priority (High, Medium, Low)."""
    # Turn the GROUP BY result into a dict for quick lookup per priority
    counts = dict(
        db.query(models.Invoice.priority, func.count(models.Invoice.invoice_no))
        .group_by(models.Invoice.priority)
        .all()
    )
    return [
        schemas.PriorityCount(
            priority=p,
            count=int(counts.get(p, 0)),
            percentage=(
                round(100 * counts.get(p, 0) / total_invoices, 2)
                if total_invoices
                else 0.0
            ),
        )
        for p in ("High", "Medium", "Low")
    ]


def _get_top_countries(db: Session, limit: int = 8) -> list[schemas.CountryStat]:
    """Top N countries by total revenue (default 8)."""
    # Keep the revenue aggregate in a variable to reuse in SELECT and ORDER BY
    revenue_expr = func.sum(models.Invoice.total_amount)
    rows = (
        db.query(
            models.Invoice.country,
            func.count(models.Invoice.invoice_no),
            revenue_expr,
        )
        .group_by(models.Invoice.country)
        .order_by(revenue_expr.desc())
        .limit(limit)
        .all()
    )
    return [
        schemas.CountryStat(country=c, invoices=int(n), revenue=round(float(r or 0), 2))
        for c, n, r in rows
    ]


def _get_monthly_revenue(db: Session) -> list[schemas.MonthStat]:
    """Revenue per month (YYYY-MM format, ascending)."""
    # to_char (PostgreSQL syntax) groups invoices by year-month
    month_col = func.to_char(models.Invoice.invoice_date, "YYYY-MM")
    rows = (
        db.query(month_col, func.sum(models.Invoice.total_amount))
        .group_by(month_col)
        .order_by(month_col)
        .all()
    )
    return [schemas.MonthStat(month=m, revenue=round(float(r or 0), 2)) for m, r in rows]


def _get_label_thresholds(db: Session) -> schemas.LabelThresholds:
    """p50/p90 label thresholds written to the label_thresholds table by the preprocessing pipeline."""
    row = db.execute(text("SELECT p50, p90 FROM label_thresholds LIMIT 1")).fetchone()
    # Default to 0.0 thresholds when the table has no rows yet
    if not row:
        return schemas.LabelThresholds(target="priority", low_max=0.0, medium_max=0.0)
    return schemas.LabelThresholds(
        target="priority",
        low_max=round(float(row[0]), 2),
        medium_max=round(float(row[1]), 2),
    )


@router.get("/stats", response_model=schemas.StatsOut)
def stats(db: Session = Depends(get_db)):
    """Aggregate all statistics and return them as StatsOut."""
    total_invoices, total_revenue, avg_invoice = _get_summary(db)

    return schemas.StatsOut(
        total_invoices=total_invoices,
        total_revenue=total_revenue,
        avg_invoice=avg_invoice,
        priority_distribution=_get_priority_distribution(db, total_invoices),
        top_countries=_get_top_countries(db),
        monthly_revenue=_get_monthly_revenue(db),
        label_thresholds=_get_label_thresholds(db),
    )
