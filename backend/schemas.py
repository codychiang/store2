from pydantic import BaseModel
from typing import Optional, List
from datetime import date
from decimal import Decimal


# --- Supplier ---
class SupplierBase(BaseModel):
    code: str
    name: str
    contact: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    address: Optional[str] = None
    payment_terms: Optional[str] = None
    status: Optional[str] = "active"
    created_at: Optional[date] = None


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(SupplierBase):
    pass


class SupplierOut(SupplierBase):
    id: int

    class Config:
        from_attributes = True


# --- Product ---
class ProductBase(BaseModel):
    code: str
    name: str
    category: Optional[str] = None
    unit: Optional[str] = "個"
    cost_price: Optional[Decimal] = 0
    sell_price: Optional[Decimal] = 0
    stock: Optional[int] = 0
    min_stock: Optional[int] = 0
    supplier_id: Optional[int] = None
    status: Optional[str] = "active"


class ProductCreate(ProductBase):
    pass


class ProductUpdate(ProductBase):
    pass


class ProductOut(ProductBase):
    id: int
    supplier: Optional[str] = None  # supplier name for frontend

    class Config:
        from_attributes = True


# --- Purchase Items ---
class PurchaseItemIn(BaseModel):
    product_id: Optional[int] = None
    product_name: str
    qty: int
    price: Decimal


class PurchaseItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product: str  # name for display
    qty: int
    price: Decimal

    class Config:
        from_attributes = True


# --- Purchase ---
class PurchaseCreate(BaseModel):
    supplier_id: Optional[int] = None
    supplier: Optional[str] = None
    date: date
    items: List[PurchaseItemIn]
    note: Optional[str] = ""
    status: Optional[str] = "pending"


class PurchaseStatusUpdate(BaseModel):
    status: str


class PurchaseOut(BaseModel):
    id: int
    order_no: str
    supplier_id: Optional[int] = None
    supplier: Optional[str] = None
    date: date
    total: Decimal
    status: str
    note: Optional[str] = ""
    items: List[PurchaseItemOut]

    class Config:
        from_attributes = True


# --- Sale Items ---
class SaleItemIn(BaseModel):
    product_id: Optional[int] = None
    product_name: str
    qty: int
    price: Decimal


class SaleItemOut(BaseModel):
    id: int
    product_id: Optional[int] = None
    product: str
    qty: int
    price: Decimal

    class Config:
        from_attributes = True


# --- Sale ---
class SaleCreate(BaseModel):
    customer: str
    date: date
    payment: Optional[str] = "cash"
    status: Optional[str] = "completed"
    items: List[SaleItemIn]


class SaleStatusUpdate(BaseModel):
    status: str


class SaleOut(BaseModel):
    id: int
    order_no: str
    customer: str
    date: date
    total: Decimal
    status: str
    payment: str
    items: List[SaleItemOut]

    class Config:
        from_attributes = True


# --- Dashboard ---
class DashboardStats(BaseModel):
    monthly_sales: Decimal
    monthly_purchases: Decimal
    total_products: int
    inventory_value: Decimal
    low_stock_count: int
    low_stock_products: List[dict]
    monthly_trend: dict
