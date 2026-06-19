from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from datetime import date
from database import get_db
import models
import schemas
from decimal import Decimal

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=schemas.DashboardStats)
def get_stats(db: Session = Depends(get_db)):
    today = date.today()
    month = today.month
    year = today.year

    # Monthly sales (completed)
    monthly_sales = db.query(func.coalesce(func.sum(models.Sale.total), 0)).filter(
        models.Sale.status == "completed",
        extract("month", models.Sale.date) == month,
        extract("year", models.Sale.date) == year
    ).scalar() or Decimal(0)

    # Monthly purchases (received)
    monthly_purchases = db.query(func.coalesce(func.sum(models.Purchase.total), 0)).filter(
        models.Purchase.status == "received",
        extract("month", models.Purchase.date) == month,
        extract("year", models.Purchase.date) == year
    ).scalar() or Decimal(0)

    # Product stats
    total_products = db.query(func.count(models.Product.id)).scalar()

    inventory_value = db.query(
        func.coalesce(func.sum(models.Product.stock * models.Product.cost_price), 0)
    ).scalar() or Decimal(0)

    # Low stock
    low_stock = db.query(models.Product).filter(
        models.Product.stock <= models.Product.min_stock,
        models.Product.status == "active"
    ).all()

    # Monthly trend (last 6 months)
    months_labels = []
    sales_trend = []
    purchase_trend = []
    for i in range(5, -1, -1):
        m = month - i
        y = year
        while m <= 0:
            m += 12
            y -= 1
        months_labels.append(f"{m}月")

        s = db.query(func.coalesce(func.sum(models.Sale.total), 0)).filter(
            models.Sale.status == "completed",
            extract("month", models.Sale.date) == m,
            extract("year", models.Sale.date) == y
        ).scalar() or 0

        p = db.query(func.coalesce(func.sum(models.Purchase.total), 0)).filter(
            models.Purchase.status == "received",
            extract("month", models.Purchase.date) == m,
            extract("year", models.Purchase.date) == y
        ).scalar() or 0

        sales_trend.append(float(s))
        purchase_trend.append(float(p))

    return schemas.DashboardStats(
        monthly_sales=monthly_sales,
        monthly_purchases=monthly_purchases,
        total_products=total_products,
        inventory_value=inventory_value,
        low_stock_count=len(low_stock),
        low_stock_products=[
            {"id": p.id, "code": p.code, "name": p.name, "stock": p.stock, "min_stock": p.min_stock}
            for p in low_stock
        ],
        monthly_trend={
            "months": months_labels,
            "sales": sales_trend,
            "purchases": purchase_trend
        }
    )
