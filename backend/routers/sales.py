from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
import models
import schemas

router = APIRouter(prefix="/sales", tags=["sales"])


def item_to_out(item: models.SaleItem) -> schemas.SaleItemOut:
    return schemas.SaleItemOut(
        id=item.id,
        product_id=item.product_id,
        product=item.product_name or (item.product.name if item.product else ""),
        qty=item.qty,
        price=item.price
    )


def sale_to_out(s: models.Sale) -> schemas.SaleOut:
    return schemas.SaleOut(
        id=s.id, order_no=s.order_no, customer=s.customer,
        date=s.date, total=s.total, status=s.status, payment=s.payment,
        items=[item_to_out(i) for i in s.items]
    )


def next_order_no(db: Session, prefix: str) -> str:
    count = db.query(models.Sale).count()
    return f"{prefix}{str(count + 1).zfill(3)}"


@router.get("", response_model=list[schemas.SaleOut])
def list_sales(db: Session = Depends(get_db)):
    sales = db.query(models.Sale).order_by(models.Sale.date.desc()).all()
    return [sale_to_out(s) for s in sales]


@router.post("", response_model=schemas.SaleOut, status_code=201)
def create_sale(data: schemas.SaleCreate, db: Session = Depends(get_db)):
    year = data.date.year
    prefix = f"SO-{year}"
    order_no = next_order_no(db, prefix)

    total = sum(item.qty * item.price for item in data.items)

    sale = models.Sale(
        order_no=order_no,
        customer=data.customer,
        date=data.date,
        total=total,
        status=data.status or "completed",
        payment=data.payment or "cash"
    )
    db.add(sale)
    db.flush()

    for item_data in data.items:
        product_id = item_data.product_id
        product_name = item_data.product_name

        if product_id:
            p = db.query(models.Product).filter(models.Product.id == product_id).first()
            if p:
                product_name = p.name
        elif product_name:
            p = db.query(models.Product).filter(models.Product.name == product_name).first()
            if p:
                product_id = p.id

        item = models.SaleItem(
            sale_id=sale.id,
            product_id=product_id,
            product_name=product_name,
            qty=item_data.qty,
            price=item_data.price
        )
        db.add(item)

        # Deduct stock on completed sale
        if data.status == "completed" and product_id:
            product = db.query(models.Product).filter(models.Product.id == product_id).first()
            if product:
                product.stock = max(0, product.stock - item_data.qty)

    db.commit()
    db.refresh(sale)
    return sale_to_out(sale)


@router.put("/{sale_id}/status", response_model=schemas.SaleOut)
def update_status(sale_id: int, data: schemas.SaleStatusUpdate, db: Session = Depends(get_db)):
    sale = db.query(models.Sale).filter(models.Sale.id == sale_id).first()
    if not sale:
        raise HTTPException(status_code=404, detail="Sale not found")

    old_status = sale.status
    sale.status = data.status

    # Deduct stock when completing a pending sale
    if data.status == "completed" and old_status != "completed":
        for item in sale.items:
            if item.product_id:
                product = db.query(models.Product).filter(models.Product.id == item.product_id).first()
                if product:
                    product.stock = max(0, product.stock - item.qty)

    db.commit()
    db.refresh(sale)
    return sale_to_out(sale)
