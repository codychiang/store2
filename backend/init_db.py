"""建立資料表並寫入初始 seed 資料"""
from database import engine, SessionLocal
import models
from datetime import date

models.Base.metadata.create_all(bind=engine)

db = SessionLocal()

# 只在資料庫是空的時候才 seed
if db.query(models.Supplier).count() > 0:
    print("資料庫已有資料，跳過 seed。")
    db.close()
    exit()

# === Suppliers ===
suppliers_data = [
    dict(code="S001", name="蘋果代理商", contact="王大明", phone="02-2345-6789",
         email="apple@supplier.tw", address="台北市信義區", payment_terms="月結30天",
         status="active", created_at=date(2024, 1, 15)),
    dict(code="S002", name="三星代理商", contact="李小華", phone="02-3456-7890",
         email="samsung@supplier.tw", address="台北市中山區", payment_terms="月結45天",
         status="active", created_at=date(2024, 2, 1)),
    dict(code="S003", name="Sony 台灣", contact="陳美玲", phone="02-4567-8901",
         email="sony@supplier.tw", address="新北市板橋區", payment_terms="月結30天",
         status="active", created_at=date(2024, 1, 20)),
    dict(code="S004", name="ASUS 台灣", contact="張志遠", phone="02-5678-9012",
         email="asus@supplier.tw", address="台北市內湖區", payment_terms="月結60天",
         status="active", created_at=date(2024, 3, 1)),
    dict(code="S005", name="羅技代理商", contact="林雅婷", phone="02-6789-0123",
         email="logitech@supplier.tw", address="台中市西區", payment_terms="月結30天",
         status="active", created_at=date(2024, 2, 15)),
    dict(code="S006", name="LG 台灣", contact="黃建宏", phone="02-7890-1234",
         email="lg@supplier.tw", address="台北市大安區", payment_terms="月結45天",
         status="inactive", created_at=date(2024, 1, 10)),
]
supplier_objs = []
for s in suppliers_data:
    obj = models.Supplier(**s)
    db.add(obj)
    supplier_objs.append(obj)
db.flush()

supplier_map = {s.name: s.id for s in supplier_objs}

# === Products ===
products_data = [
    dict(code="P001", name='蘋果 MacBook Pro 14"', category="電腦", unit="台",
         cost_price=45000, sell_price=55000, stock=25, min_stock=5,
         supplier_id=supplier_map["蘋果代理商"], status="active"),
    dict(code="P002", name="iPhone 15 Pro", category="手機", unit="支",
         cost_price=28000, sell_price=35000, stock=42, min_stock=10,
         supplier_id=supplier_map["蘋果代理商"], status="active"),
    dict(code="P003", name="Samsung Galaxy S24", category="手機", unit="支",
         cost_price=22000, sell_price=28000, stock=3, min_stock=8,
         supplier_id=supplier_map["三星代理商"], status="active"),
    dict(code="P004", name="Sony WH-1000XM5 耳機", category="配件", unit="個",
         cost_price=6500, sell_price=8990, stock=18, min_stock=5,
         supplier_id=supplier_map["Sony 台灣"], status="active"),
    dict(code="P005", name='iPad Pro 12.9"', category="平板", unit="台",
         cost_price=30000, sell_price=38000, stock=12, min_stock=5,
         supplier_id=supplier_map["蘋果代理商"], status="active"),
    dict(code="P006", name="ASUS ROG 電競筆電", category="電腦", unit="台",
         cost_price=38000, sell_price=47000, stock=7, min_stock=3,
         supplier_id=supplier_map["ASUS 台灣"], status="active"),
    dict(code="P007", name="Logitech MX Keys 鍵盤", category="配件", unit="個",
         cost_price=2800, sell_price=3990, stock=30, min_stock=10,
         supplier_id=supplier_map["羅技代理商"], status="active"),
    dict(code="P008", name='LG 27" 4K 顯示器', category="顯示器", unit="台",
         cost_price=12000, sell_price=15900, stock=2, min_stock=3,
         supplier_id=supplier_map["LG 台灣"], status="inactive"),
]
product_objs = []
for p in products_data:
    obj = models.Product(**p)
    db.add(obj)
    product_objs.append(obj)
db.flush()

product_map = {p.name: p.id for p in product_objs}

# === Purchases ===
purchases_seed = [
    dict(order_no="PO-2026001", supplier="蘋果代理商", date=date(2026, 6, 1),
         status="received", note="",
         items=[
             dict(name='蘋果 MacBook Pro 14"', qty=5, price=45000),
             dict(name="iPhone 15 Pro", qty=10, price=28000),
         ]),
    dict(order_no="PO-2026002", supplier="三星代理商", date=date(2026, 6, 3),
         status="received", note="",
         items=[dict(name="Samsung Galaxy S24", qty=8, price=22000)]),
    dict(order_no="PO-2026003", supplier="Sony 台灣", date=date(2026, 6, 5),
         status="pending", note="急單",
         items=[dict(name="Sony WH-1000XM5 耳機", qty=12, price=6500)]),
    dict(order_no="PO-2026004", supplier="ASUS 台灣", date=date(2026, 6, 8),
         status="ordered", note="",
         items=[dict(name="ASUS ROG 電競筆電", qty=3, price=38000)]),
    dict(order_no="PO-2026005", supplier="羅技代理商", date=date(2026, 6, 10),
         status="received", note="",
         items=[dict(name="Logitech MX Keys 鍵盤", qty=20, price=2800)]),
    dict(order_no="PO-2026006", supplier="蘋果代理商", date=date(2026, 6, 12),
         status="received", note="",
         items=[dict(name='iPad Pro 12.9"', qty=6, price=30000)]),
]
for p in purchases_seed:
    total = sum(i["qty"] * i["price"] for i in p["items"])
    purchase = models.Purchase(
        order_no=p["order_no"],
        supplier_id=supplier_map.get(p["supplier"]),
        date=p["date"], total=total, status=p["status"], note=p["note"]
    )
    db.add(purchase)
    db.flush()
    for i in p["items"]:
        pid = product_map.get(i["name"])
        db.add(models.PurchaseItem(
            purchase_id=purchase.id, product_id=pid,
            product_name=i["name"], qty=i["qty"], price=i["price"]
        ))

# === Sales ===
sales_seed = [
    dict(order_no="SO-2026001", customer="科技有限公司", date=date(2026, 6, 1),
         status="completed", payment="transfer",
         items=[dict(name='蘋果 MacBook Pro 14"', qty=2, price=55000)]),
    dict(order_no="SO-2026002", customer="王大明", date=date(2026, 6, 2),
         status="completed", payment="cash",
         items=[dict(name="iPhone 15 Pro", qty=1, price=35000)]),
    dict(order_no="SO-2026003", customer="創意設計工作室", date=date(2026, 6, 4),
         status="completed", payment="transfer",
         items=[dict(name='iPad Pro 12.9"', qty=3, price=38000)]),
    dict(order_no="SO-2026004", customer="李小華", date=date(2026, 6, 6),
         status="pending", payment="credit",
         items=[dict(name="Sony WH-1000XM5 耳機", qty=2, price=8990)]),
    dict(order_no="SO-2026005", customer="電商物流公司", date=date(2026, 6, 9),
         status="completed", payment="transfer",
         items=[dict(name="ASUS ROG 電競筆電", qty=2, price=47000)]),
    dict(order_no="SO-2026006", customer="陳美玲", date=date(2026, 6, 11),
         status="completed", payment="cash",
         items=[dict(name="Samsung Galaxy S24", qty=1, price=28000)]),
    dict(order_no="SO-2026007", customer="未來科技股份有限公司", date=date(2026, 6, 13),
         status="pending", payment="transfer",
         items=[dict(name="Logitech MX Keys 鍵盤", qty=10, price=3990)]),
    dict(order_no="SO-2026008", customer="林雅婷", date=date(2026, 6, 14),
         status="cancelled", payment="cash",
         items=[dict(name='LG 27" 4K 顯示器', qty=1, price=15900)]),
]
for s in sales_seed:
    total = sum(i["qty"] * i["price"] for i in s["items"])
    sale = models.Sale(
        order_no=s["order_no"], customer=s["customer"],
        date=s["date"], total=total, status=s["status"], payment=s["payment"]
    )
    db.add(sale)
    db.flush()
    for i in s["items"]:
        pid = product_map.get(i["name"])
        db.add(models.SaleItem(
            sale_id=sale.id, product_id=pid,
            product_name=i["name"], qty=i["qty"], price=i["price"]
        ))

db.commit()
db.close()
print("DB initialized OK")
