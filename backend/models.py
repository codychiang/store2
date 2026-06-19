from sqlalchemy import Column, Integer, String, Numeric, ForeignKey, Date, Text, Enum
from sqlalchemy.orm import relationship
from database import Base
import enum


class ProductStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"


class SupplierStatus(str, enum.Enum):
    active = "active"
    inactive = "inactive"


class PurchaseStatus(str, enum.Enum):
    pending = "pending"
    ordered = "ordered"
    received = "received"
    cancelled = "cancelled"


class SaleStatus(str, enum.Enum):
    pending = "pending"
    completed = "completed"
    cancelled = "cancelled"


class PaymentMethod(str, enum.Enum):
    cash = "cash"
    transfer = "transfer"
    credit = "credit"


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(100), nullable=False)
    contact = Column(String(50))
    phone = Column(String(30))
    email = Column(String(100))
    address = Column(String(200))
    payment_terms = Column(String(50))
    status = Column(String(20), default="active")
    created_at = Column(Date)

    products = relationship("Product", back_populates="supplier_rel")
    purchases = relationship("Purchase", back_populates="supplier_rel")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False)
    name = Column(String(200), nullable=False)
    category = Column(String(50))
    unit = Column(String(10))
    cost_price = Column(Numeric(12, 2), default=0)
    sell_price = Column(Numeric(12, 2), default=0)
    stock = Column(Integer, default=0)
    min_stock = Column(Integer, default=0)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    status = Column(String(20), default="active")

    supplier_rel = relationship("Supplier", back_populates="products")
    purchase_items = relationship("PurchaseItem", back_populates="product")
    sale_items = relationship("SaleItem", back_populates="product")


class Purchase(Base):
    __tablename__ = "purchases"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(30), unique=True, nullable=False)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    date = Column(Date)
    total = Column(Numeric(14, 2), default=0)
    status = Column(String(20), default="pending")
    note = Column(Text)

    supplier_rel = relationship("Supplier", back_populates="purchases")
    items = relationship("PurchaseItem", back_populates="purchase", cascade="all, delete-orphan")


class PurchaseItem(Base):
    __tablename__ = "purchase_items"

    id = Column(Integer, primary_key=True, index=True)
    purchase_id = Column(Integer, ForeignKey("purchases.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    product_name = Column(String(200))
    qty = Column(Integer, default=1)
    price = Column(Numeric(12, 2), default=0)

    purchase = relationship("Purchase", back_populates="items")
    product = relationship("Product", back_populates="purchase_items")


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(30), unique=True, nullable=False)
    customer = Column(String(100))
    date = Column(Date)
    total = Column(Numeric(14, 2), default=0)
    status = Column(String(20), default="pending")
    payment = Column(String(20), default="cash")

    items = relationship("SaleItem", back_populates="sale", cascade="all, delete-orphan")


class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True, index=True)
    sale_id = Column(Integer, ForeignKey("sales.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=True)
    product_name = Column(String(200))
    qty = Column(Integer, default=1)
    price = Column(Numeric(12, 2), default=0)

    sale = relationship("Sale", back_populates="items")
    product = relationship("Product", back_populates="sale_items")
