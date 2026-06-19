from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from datetime import date
from database import get_db
import models
import schemas

router = APIRouter(prefix="/suppliers", tags=["suppliers"])


def supplier_to_out(s: models.Supplier) -> schemas.SupplierOut:
    return schemas.SupplierOut(
        id=s.id, code=s.code, name=s.name, contact=s.contact,
        phone=s.phone, email=s.email, address=s.address,
        payment_terms=s.payment_terms, status=s.status,
        created_at=s.created_at
    )


@router.get("", response_model=list[schemas.SupplierOut])
def list_suppliers(db: Session = Depends(get_db)):
    return [supplier_to_out(s) for s in db.query(models.Supplier).all()]


@router.post("", response_model=schemas.SupplierOut, status_code=201)
def create_supplier(data: schemas.SupplierCreate, db: Session = Depends(get_db)):
    supplier = models.Supplier(**data.model_dump())
    if not supplier.created_at:
        supplier.created_at = date.today()
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier_to_out(supplier)


@router.put("/{supplier_id}", response_model=schemas.SupplierOut)
def update_supplier(supplier_id: int, data: schemas.SupplierUpdate, db: Session = Depends(get_db)):
    supplier = db.query(models.Supplier).filter(models.Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(supplier, k, v)
    db.commit()
    db.refresh(supplier)
    return supplier_to_out(supplier)


@router.delete("/{supplier_id}", status_code=204)
def delete_supplier(supplier_id: int, db: Session = Depends(get_db)):
    supplier = db.query(models.Supplier).filter(models.Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found")
    db.delete(supplier)
    db.commit()
