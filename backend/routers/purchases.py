from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date as date_type
from database import get_db
import models
import schemas

router = APIRouter(prefix="/purchases", tags=["purchases"])


def item_to_out(item: models.PurchaseItem) -> schemas.PurchaseItemOut:
    return schemas.PurchaseItemOut(
        id=item.id,
        product_id=item.product_id,
        product=item.product_name or (item.product.name if item.product else ""),
        qty=item.qty,
        price=item.price
    )


def purchase_to_out(p: models.Purchase) -> schemas.PurchaseOut:
    supplier_name = p.supplier_rel.name if p.supplier_rel else None
    return schemas.PurchaseOut(
        id=p.id, order_no=p.order_no,
        supplier_id=p.supplier_id, supplier=supplier_name,
        date=p.date, total=p.total, status=p.status, note=p.note or "",
        items=[item_to_out(i) for i in p.items]
    )


def next_order_no(db: Session, prefix: str) -> str:
    count = db.query(models.Purchase).count()
    return f"{prefix}{str(count + 1).zfill(3)}"


@router.get("", response_model=list[schemas.PurchaseOut])
def list_purchases(db: Session = Depends(get_db)):
    purchases = db.query(models.Purchase).order_by(models.Purchase.date.desc()).all()
    return [purchase_to_out(p) for p in purchases]


@router.post("", response_model=schemas.PurchaseOut, status_code=201)
def create_purchase(data: schemas.PurchaseCreate, db: Session = Depends(get_db)):
    year = data.date.year
    prefix = f"PO-{year}"
    order_no = next_order_no(db, prefix)

    total = sum(item.qty * item.price for item in data.items)

    # resolve supplier_id from name if not provided
    supplier_id = data.supplier_id
    if not supplier_id and data.supplier:
        s = db.query(models.Supplier).filter(models.Supplier.name == data.supplier).first()
        if s:
            supplier_id = s.id

    purchase = models.Purchase(
        order_no=order_no,
        supplier_id=supplier_id,
        date=data.date,
        total=total,
        status=data.status or "pending",
        note=data.note
    )
    db.add(purchase)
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

        item = models.PurchaseItem(
            purchase_id=purchase.id,
            product_id=product_id,
            product_name=product_name,
            qty=item_data.qty,
            price=item_data.price
        )
        db.add(item)

    db.commit()
    db.refresh(purchase)
    return purchase_to_out(purchase)


@router.put("/{purchase_id}/status", response_model=schemas.PurchaseOut)
def update_status(purchase_id: int, data: schemas.PurchaseStatusUpdate, db: Session = Depends(get_db)):
    purchase = db.query(models.Purchase).filter(models.Purchase.id == purchase_id).first()
    if not purchase:
        raise HTTPException(status_code=404, detail="Purchase not found")

    old_status = purchase.status
    purchase.status = data.status

    # When goods received, add to stock
    if data.status == "received" and old_status != "received":
        for item in purchase.items:
            if item.product_id:
                product = db.query(models.Product).filter(models.Product.id == item.product_id).first()
                if product:
                    product.stock += item.qty

    db.commit()
    db.refresh(purchase)
    return purchase_to_out(purchase)
