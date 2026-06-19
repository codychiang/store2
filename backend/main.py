import os
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import products, suppliers, purchases, sales, dashboard

load_dotenv()

FRONTEND_PORT = os.getenv("FRONTEND_PORT", "5173")

app = FastAPI(title="進銷存系統 API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://localhost:{FRONTEND_PORT}",
        f"http://127.0.0.1:{FRONTEND_PORT}",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router)
app.include_router(suppliers.router)
app.include_router(purchases.router)
app.include_router(sales.router)
app.include_router(dashboard.router)


@app.get("/")
def root():
    return {"message": "進銷存系統 API 運行中", "docs": "/docs"}
