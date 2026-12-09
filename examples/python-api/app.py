"""Inventory/order API demo. Integer prices are expressed in VND; SQLite owns transactions."""
from __future__ import annotations

import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi import Path as ApiPath
from pydantic import BaseModel, ConfigDict, Field

DB = Path(os.environ.get("DEMO_DB", "/tmp/inventory-demo.sqlite"))


@contextmanager
def database():
    connection = sqlite3.connect(DB, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


@asynccontextmanager
async def lifespan(_app):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
                price INTEGER NOT NULL CHECK(price > 0),
                stock INTEGER NOT NULL CHECK(stock >= 0)
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price INTEGER NOT NULL, total INTEGER NOT NULL,
                request_key TEXT NOT NULL UNIQUE
            );
        """)
    yield


app = FastAPI(title="Sandbox Inventory API", version="1.0.0", lifespan=lifespan)
PositiveId = Annotated[int, ApiPath(gt=0)]


class StrictBody(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class ProductCreate(StrictBody):
    sku: str = Field(min_length=1, max_length=40, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=1, max_length=100)
    price: int = Field(gt=0, le=100_000_000)
    stock: int = Field(ge=0, le=1_000_000)


class ProductPatch(StrictBody):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price: int | None = Field(default=None, gt=0, le=100_000_000)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)


class OrderCreate(StrictBody):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=1000)
    request_key: str = Field(min_length=8, max_length=64, pattern=r"^[a-zA-Z0-9-]+$")


def product_or_404(conn, product_id):
    row = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "product_not_found")
    return dict(row)


@app.get("/health")
def health():
    with database() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok", "service": "sandbox-inventory-api"}


@app.post("/api/products", status_code=201)
def create_product(body: ProductCreate, response: Response):
    with database() as conn:
        try:
            cursor = conn.execute("INSERT INTO products(sku,name,price,stock) VALUES(?,?,?,?)",
                                  (body.sku, body.name, body.price, body.stock))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "sku_exists") from exc
        product = product_or_404(conn, cursor.lastrowid)
    response.headers["Location"] = f"/api/products/{product['id']}"
    return product


@app.get("/api/products")
def list_products(q: str = Query(default="", max_length=100),
                  limit: int = Query(default=20, ge=1, le=100),
                  offset: int = Query(default=0, ge=0)):
    # instr treats wildcard/SQL characters as text, with bound parameters.
    with database() as conn:
        total = conn.execute("SELECT count(*) FROM products WHERE instr(lower(name),lower(?))>0",
                             (q,)).fetchone()[0]
        rows = conn.execute("SELECT * FROM products WHERE instr(lower(name),lower(?))>0 "
                            "ORDER BY id LIMIT ? OFFSET ?", (q, limit, offset)).fetchall()
    return {"items": [dict(row) for row in rows], "total": total, "limit": limit, "offset": offset}


@app.get("/api/products/{product_id}")
def get_product(product_id: PositiveId):
    with database() as conn:
        return product_or_404(conn, product_id)


@app.patch("/api/products/{product_id}")
def patch_product(product_id: PositiveId, body: ProductPatch):
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(400, "empty_update")
    if any(value is None for value in changes.values()):
        raise HTTPException(422, "null_not_allowed")
    # Keys can only be name/price/stock due to the strict Pydantic model.
    assignment = ",".join(f"{key}=?" for key in changes)
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        product_or_404(conn, product_id)
        conn.execute(f"UPDATE products SET {assignment} WHERE id=?", (*changes.values(), product_id))
        return product_or_404(conn, product_id)


@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(product_id: PositiveId):
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        product_or_404(conn, product_id)
        try:
            conn.execute("DELETE FROM products WHERE id=?", (product_id,))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(409, "product_has_orders") from exc
    return Response(status_code=204)


@app.post("/api/orders", status_code=201)
def create_order(body: OrderCreate, response: Response):
    with database() as conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT * FROM orders WHERE request_key=?", (body.request_key,)).fetchone()
        if old:
            if old["product_id"] != body.product_id or old["quantity"] != body.quantity:
                raise HTTPException(409, "request_key_conflict")
            response.status_code = 200
            return dict(old)
        product = product_or_404(conn, body.product_id)
        if product["stock"] < body.quantity:
            raise HTTPException(409, "insufficient_stock")
        conn.execute("UPDATE products SET stock=stock-? WHERE id=?", (body.quantity, body.product_id))
        cursor = conn.execute("INSERT INTO orders(product_id,quantity,unit_price,total,request_key) "
                              "VALUES(?,?,?,?,?)", (body.product_id, body.quantity, product["price"],
                              body.quantity * product["price"], body.request_key))
        order = dict(conn.execute("SELECT * FROM orders WHERE id=?", (cursor.lastrowid,)).fetchone())
    response.headers["Location"] = f"/api/orders/{order['id']}"
    return order


@app.get("/api/orders/{order_id}")
def get_order(order_id: PositiveId):
    with database() as conn:
        row = conn.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "order_not_found")
        return dict(row)


@app.get("/api/stats")
def stats():
    with database() as conn:
        conn.execute("BEGIN")
        products = conn.execute("SELECT count(*),coalesce(sum(stock),0) FROM products").fetchone()
        orders = conn.execute("SELECT count(*),coalesce(sum(total),0) FROM orders").fetchone()
    return {"products": products[0], "stock": products[1], "orders": orders[0], "revenue": orders[1]}
