"""Real HTTP tests against a separate Python server process, with JSON request evidence."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SCENARIOS = []
REQUESTS = []
RESULTS = []
LOCK = threading.Lock()
CURRENT = "startup"
BASE = ""
PORT = 8080
PROCESS = None
RUN_ID = uuid.uuid4().hex[:12]


def scenario(group, name):
    def register(fn):
        SCENARIOS.append((group, name, fn))
        return fn
    return register


def request(method, path, body=None, expected=200, raw=False, json_response=True):
    encoded = None if body is None else (body if raw else json.dumps(body)).encode()
    req = Request(BASE + path, data=encoded, method=method,
                  headers={} if body is None else {"Content-Type": "application/json"})
    started = datetime.now(UTC).isoformat()
    tick = time.monotonic()
    try:
        response = urlopen(req, timeout=20)
    except HTTPError as exc:
        response = exc
    with response:
        text = response.read().decode()
        headers = {key.lower(): value for key, value in response.headers.items()}
        value = json.loads(text) if text and json_response else text or None
        entry = {"case": CURRENT, "started_at": started, "method": method, "path": path,
                 "request_body": body, "expected_status": expected, "status": response.status,
                 "response": value, "duration_ms": round((time.monotonic() - tick) * 1000, 3)}
    with LOCK:
        REQUESTS.append(entry)
    assert response.status == expected, f"{method} {path}: expected {expected}, got {response.status}: {value}"
    return value, headers


def good_product(**overrides):
    body = {"sku": "P-" + uuid.uuid4().hex[:12].upper(), "name": "Sandbox product", "price": 25000, "stock": 10}
    body.update(overrides)
    return body


def create(**overrides):
    return request("POST", "/api/products", good_product(**overrides), expected=201)[0]


def get(product):
    return request("GET", f"/api/products/{product['id']}")[0]


def order(product, quantity=1, key=None, expected=201):
    return request("POST", "/api/orders", {"product_id": product["id"], "quantity": quantity,
                   "request_key": key or str(uuid.uuid4())}, expected=expected)[0]


def start_server():
    global PROCESS
    env = dict(os.environ, DEMO_DB=f"/tmp/skc-inventory/{RUN_ID}.sqlite", PYTHONUNBUFFERED="1")
    with Path("api-server.log").open("a") as log:
        PROCESS = subprocess.Popen([sys.executable, "serve.py", "--port", str(PORT)],
                                   env=env, stdout=log, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if PROCESS.poll() is not None:
            raise RuntimeError(f"API process exited {PROCESS.returncode}; see api-server.log")
        try:
            with urlopen(BASE + "/health", timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            time.sleep(0.05)
    raise TimeoutError("API did not become ready")


def stop_server():
    if PROCESS is not None and PROCESS.poll() is None:
        PROCESS.terminate()
        try:
            PROCESS.wait(timeout=10)
        except subprocess.TimeoutExpired:
            PROCESS.kill()
            PROCESS.wait(timeout=5)


@scenario("Service", "Health checks server and SQLite")
def health():
    data, headers = request("GET", "/health")
    assert data == {"status": "ok", "service": "sandbox-inventory-api"}
    assert "application/json" in headers["content-type"]


@scenario("Service", "Initial inventory and orders are empty")
def initial_stats():
    assert request("GET", "/api/stats")[0] == {"products": 0, "stock": 0, "orders": 0, "revenue": 0}
    assert request("GET", "/api/products")[0]["items"] == []


@scenario("Service", "OpenAPI lists product and order contracts")
def openapi():
    doc = request("GET", "/openapi.json")[0]
    assert doc["info"]["title"] == "Sandbox Inventory API"
    assert "post" in doc["paths"]["/api/products"]
    assert "patch" in doc["paths"]["/api/products/{product_id}"]
    assert "post" in doc["paths"]["/api/orders"]


@scenario("Service", "Swagger documentation is served")
def docs():
    assert "swagger-ui" in request("GET", "/docs", json_response=False)[0]


@scenario("Service", "Unknown route returns 404")
def unknown():
    assert request("GET", "/not-found", expected=404)[0]["detail"] == "Not Found"


@scenario("Service", "Unsupported method returns 405")
def method():
    request("PUT", "/api/products", {}, expected=405)


@scenario("Validation", "Malformed JSON is rejected")
def malformed_json():
    request("POST", "/api/products", '{"broken":', expected=422, raw=True)


@scenario("Validation", "Array instead of object is rejected")
def array_body():
    request("POST", "/api/products", [], expected=422)


@scenario("Product CRUD", "Create returns 201, trimmed name and Location")
def create_valid():
    data, headers = request("POST", "/api/products", good_product(name="  Bàn phím cơ  "), expected=201)
    assert data["name"] == "Bàn phím cơ" and data["stock"] == 10 and data["price"] == 25000
    assert headers["location"] == f"/api/products/{data['id']}"
    assert get(data) == data


@scenario("Product CRUD", "Minimum price and zero stock are accepted")
def minimum():
    data = create(price=1, stock=0)
    assert get(data)["stock"] == 0 and data["price"] == 1


@scenario("Product CRUD", "Maximum allowed field values are accepted")
def maximum():
    data = create(name="N" * 100, sku="M" * 40, price=100_000_000, stock=1_000_000)
    assert get(data) == data


@scenario("Product CRUD", "Duplicate SKU returns 409 without replacing data")
def duplicate_sku():
    data = create(name="Original")
    body = good_product(sku=data["sku"], name="Replacement")
    assert request("POST", "/api/products", body, expected=409)[0]["detail"] == "sku_exists"
    assert get(data)["name"] == "Original"


INVALID_PRODUCT_FIELDS = [
    ("name", "", "empty name"), ("name", "   ", "whitespace name"),
    ("name", "x" * 101, "name longer than 100"), ("name", 123, "numeric name"),
    ("name", None, "null name"), ("sku", "lowercase", "lowercase SKU"),
    ("sku", "BAD/SKU", "SKU with slash"), ("sku", "X" * 41, "SKU longer than 40"),
    ("sku", "", "empty SKU"), ("sku", None, "null SKU"),
    ("price", 0, "zero price"), ("price", -1, "negative price"),
    ("price", 2.5, "float price"), ("price", "500", "string price"),
    ("price", True, "boolean price"), ("price", 100_000_001, "price above maximum"),
    ("stock", -1, "negative stock"), ("stock", 1.5, "float stock"),
    ("stock", "10", "string stock"), ("stock", False, "boolean stock"),
    ("stock", 1_000_001, "stock above maximum"), ("unexpected", "x", "extra field"),
]


def invalid_product_case(field, value):
    def check():
        before = request("GET", "/api/stats")[0]
        request("POST", "/api/products", good_product(**{field: value}), expected=422)
        assert request("GET", "/api/stats")[0] == before
    return check


for field, value, label in INVALID_PRODUCT_FIELDS:
    scenario("Validation", f"Reject product: {label}; database unchanged")(invalid_product_case(field, value))


def missing_field_case(field):
    def check():
        data = good_product()
        del data[field]
        request("POST", "/api/products", data, expected=422)
    return check


for field in ["sku", "name", "price", "stock"]:
    scenario("Validation", f"Reject product missing {field}")(missing_field_case(field))


def invalid_id_case(value):
    def check():
        request("GET", f"/api/products/{value}", expected=422)
    return check


for value in ["abc", "0", "-1", "1.5"]:
    scenario("Validation", f"Reject invalid product ID: {value}")(invalid_id_case(value))


@scenario("Product CRUD", "Unknown product ID returns 404")
def unknown_product():
    assert request("GET", "/api/products/999999999", expected=404)[0]["detail"] == "product_not_found"


@scenario("Product CRUD", "Patch updates only requested fields")
def patch_one():
    data = create()
    new = request("PATCH", f"/api/products/{data['id']}", {"name": "Updated"})[0]
    assert new == {**data, "name": "Updated"}
    assert get(data) == new


@scenario("Product CRUD", "Patch updates price and stock together")
def patch_many():
    data = create()
    new = request("PATCH", f"/api/products/{data['id']}", {"price": 99000, "stock": 0})[0]
    assert new == {**data, "price": 99000, "stock": 0}


def invalid_patch_case(body, code):
    def check():
        data = create()
        request("PATCH", f"/api/products/{data['id']}", body, expected=code)
        assert get(data) == data
    return check


for body, code, label in [
    ({}, 400, "empty patch"), ({"name": None}, 422, "explicit null"),
    ({"stock": -1}, 422, "negative stock"), ({"stock": True}, 422, "boolean stock"),
    ({"price": 0}, 422, "zero price"), ({"name": " "}, 422, "blank name"),
    ({"sku": "RENAME"}, 422, "attempt to change immutable SKU"),
    ({"price": 123, "extra": 1}, 422, "valid and unknown field together"),
]:
    scenario("Validation", f"Reject {label}; product unchanged")(invalid_patch_case(body, code))


@scenario("Product CRUD", "Patch unknown product returns 404")
def patch_unknown():
    request("PATCH", "/api/products/999999999", {"stock": 1}, expected=404)


@scenario("Search/pagination", "Search is case-insensitive for ASCII names")
def search():
    tag = uuid.uuid4().hex
    data = create(name=f"Unique-{tag}-Laptop")
    found = request("GET", "/api/products?" + urlencode({"q": f"unique-{tag}-laptop"}))[0]
    assert found["items"] == [data] and found["total"] == 1


@scenario("Search/pagination", "Percent wildcard is treated as literal text")
def wildcard():
    data = create(name="Discount 50%")
    assert request("GET", "/api/products?" + urlencode({"q": "%"}))[0]["items"] == [data]


@scenario("Search/pagination", "SQL-looking search cannot change query or data")
def sql_search():
    before = request("GET", "/api/stats")[0]
    found = request("GET", "/api/products?" + urlencode({"q": "' OR 1=1 --"}))[0]
    assert found["items"] == [] and found["total"] == 0
    assert request("GET", "/api/stats")[0] == before


@scenario("Search/pagination", "Two pages are ordered, complete and non-overlapping")
def pagination():
    tag = f"Page-{uuid.uuid4().hex}"
    expected = [create(name=f"{tag}-{n}") for n in range(5)]
    first = request("GET", "/api/products?" + urlencode({"q": tag, "limit": 2, "offset": 0}))[0]
    second = request("GET", "/api/products?" + urlencode({"q": tag, "limit": 3, "offset": 2}))[0]
    assert first["total"] == second["total"] == 5
    assert first["items"] + second["items"] == expected


@scenario("Search/pagination", "Offset beyond results returns an empty page")
def past_end():
    data = request("GET", "/api/products?offset=999999")[0]
    assert data["items"] == [] and data["total"] > 0


def invalid_query_case(query):
    def check():
        request("GET", "/api/products?" + query, expected=422)
    return check


for query in ["limit=0", "limit=101", "limit=text", "offset=-1", "offset=1.5"]:
    scenario("Validation", f"Reject query {query}")(invalid_query_case(query))


@scenario("Orders", "Order calculates total, reduces stock and returns Location")
def create_order():
    data = create(price=35000, stock=10)
    before = request("GET", "/api/stats")[0]
    saved, headers = request("POST", "/api/orders", {"product_id": data["id"], "quantity": 3,
                            "request_key": str(uuid.uuid4())}, expected=201)
    assert saved["unit_price"] == 35000 and saved["total"] == 105000
    assert saved["quantity"] == 3 and get(data)["stock"] == 7
    assert headers["location"] == f"/api/orders/{saved['id']}"
    assert request("GET", f"/api/orders/{saved['id']}")[0] == saved
    after = request("GET", "/api/stats")[0]
    assert after["orders"] == before["orders"] + 1 and after["revenue"] == before["revenue"] + 105000


@scenario("Orders", "Insufficient stock returns 409 with no order or stock change")
def insufficient():
    data = create(stock=2)
    before = request("GET", "/api/stats")[0]
    assert order(data, 3, expected=409)["detail"] == "insufficient_stock"
    assert get(data)["stock"] == 2 and request("GET", "/api/stats")[0] == before


@scenario("Orders", "Retry same request key returns same order without decrementing twice")
def retry():
    data = create(stock=10)
    key = str(uuid.uuid4())
    first = order(data, 2, key)
    assert order(data, 2, key, expected=200) == first
    assert get(data)["stock"] == 8


@scenario("Orders", "Reusing request key with a different quantity returns 409")
def key_conflict():
    data = create(stock=10)
    key = str(uuid.uuid4())
    order(data, 2, key)
    assert order(data, 3, key, expected=409)["detail"] == "request_key_conflict"
    assert get(data)["stock"] == 8


@scenario("Orders", "Order retains original price after product price changes")
def price_snapshot():
    data = create(price=1000)
    saved = order(data, 2)
    request("PATCH", f"/api/products/{data['id']}", {"price": 9999})
    assert request("GET", f"/api/orders/{saved['id']}")[0]["total"] == 2000


@scenario("Orders", "Delete a product referenced by orders returns 409")
def delete_ordered():
    data = create()
    order(data)
    assert request("DELETE", f"/api/products/{data['id']}", expected=409)[0]["detail"] == "product_has_orders"
    assert get(data)["stock"] == 9


@scenario("Orders", "Unknown product in order returns 404")
def missing_order_product():
    order({"id": 999999999}, expected=404)


@scenario("Orders", "Unknown order returns 404")
def missing_order():
    assert request("GET", "/api/orders/999999999", expected=404)[0]["detail"] == "order_not_found"


def bad_order_case(field, value):
    def check():
        data = create()
        before = request("GET", "/api/stats")[0]
        body = {"product_id": data["id"], "quantity": 1, "request_key": str(uuid.uuid4())}
        body[field] = value
        request("POST", "/api/orders", body, expected=422)
        assert get(data) == data and request("GET", "/api/stats")[0] == before
    return check


for field, value, label in [
    ("quantity", 0, "zero quantity"), ("quantity", -1, "negative quantity"),
    ("quantity", 1.5, "float quantity"), ("quantity", "1", "string quantity"),
    ("quantity", True, "boolean quantity"), ("quantity", 1001, "quantity over 1000"),
    ("product_id", 0, "zero product ID"), ("product_id", True, "boolean product ID"),
    ("request_key", "short", "short request key"), ("request_key", "x" * 65, "long request key"),
    ("request_key", "bad key!", "invalid request key"), ("extra", True, "unknown order field"),
]:
    scenario("Validation", f"Reject order {label}; database unchanged")(bad_order_case(field, value))


@scenario("Concurrency", "15 simultaneous purchases for stock 5: exactly 5 orders, no overselling")
def concurrent_orders():
    data = create(stock=5, price=1234)
    before = request("GET", "/api/stats")[0]

    def buy(n):
        key = f"concurrent-{n}-{uuid.uuid4()}"
        req = Request(BASE + "/api/orders", data=json.dumps({"product_id": data["id"],
                      "quantity": 1, "request_key": key}).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
        tick = time.monotonic()
        started = datetime.now(UTC).isoformat()
        try:
            response = urlopen(req, timeout=20)
        except HTTPError as exc:
            response = exc
        with response:
            value = json.loads(response.read())
            code = response.status
        with LOCK:
            REQUESTS.append({"case": CURRENT, "started_at": started, "method": "POST", "path": "/api/orders",
                             "request_body": {"product_id": data["id"], "quantity": 1, "request_key": key},
                             "expected_status": [201, 409], "status": code, "response": value,
                             "duration_ms": round((time.monotonic() - tick) * 1000, 3)})
        assert code in (201, 409), value
        if code == 409:
            assert value["detail"] == "insufficient_stock"
        return code

    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = list(pool.map(buy, range(15)))
    assert Counter(codes) == {201: 5, 409: 10}, codes
    assert get(data)["stock"] == 0
    after = request("GET", "/api/stats")[0]
    assert after["orders"] == before["orders"] + 5
    assert after["revenue"] == before["revenue"] + 5 * 1234


@scenario("Concurrency", "10 concurrent retries with one key create only one order")
def concurrent_retry():
    data = create(stock=10)
    before = request("GET", "/api/stats")[0]
    key = str(uuid.uuid4())

    def retry_request(_):
        body = {"product_id": data["id"], "quantity": 2, "request_key": key}
        req = Request(BASE + "/api/orders", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"}, method="POST")
        tick = time.monotonic()
        started = datetime.now(UTC).isoformat()
        with urlopen(req, timeout=20) as response:
            code, value = response.status, json.loads(response.read())
        with LOCK:
            REQUESTS.append({"case": CURRENT, "started_at": started, "method": "POST", "path": "/api/orders",
                             "request_body": body, "expected_status": [200, 201], "status": code,
                             "response": value, "duration_ms": round((time.monotonic() - tick) * 1000, 3)})
        return code, value["id"]

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(retry_request, range(10)))
    assert Counter(code for code, _ in results) == {201: 1, 200: 9}, results
    assert len({order_id for _, order_id in results}) == 1
    assert get(data)["stock"] == 8
    assert request("GET", "/api/stats")[0]["orders"] == before["orders"] + 1


@scenario("Product CRUD", "Delete returns 204; subsequent read and delete return 404")
def delete_product():
    data = create()
    assert request("DELETE", f"/api/products/{data['id']}", expected=204)[0] is None
    request("GET", f"/api/products/{data['id']}", expected=404)
    request("DELETE", f"/api/products/{data['id']}", expected=404)


@scenario("Persistence", "Restart Python server preserves product, order and inventory totals")
def restart():
    data = create(name="Survive restart", stock=10)
    saved = order(data, 2)
    before = request("GET", "/api/stats")[0]
    old_pid = PROCESS.pid
    stop_server()
    start_server()
    assert PROCESS.pid != old_pid
    assert request("GET", "/api/stats")[0] == before
    assert get(data)["stock"] == 8
    assert request("GET", f"/api/orders/{saved['id']}")[0] == saved


def main():
    global BASE, PORT, CURRENT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--keep-running", action="store_true")
    args = parser.parse_args()
    PORT = args.port
    BASE = f"http://127.0.0.1:{PORT}"
    started = time.monotonic()
    fatal = None
    try:
        start_server()
        for group, name, fn in SCENARIOS:
            CURRENT = name
            tick = time.monotonic()
            before = len(REQUESTS)
            status, error = "PASS", None
            try:
                fn()
            except Exception as exc:  # noqa: BLE001 — continue collecting independent scenario results
                status, error = "FAIL", f"{type(exc).__name__}: {exc}"
            RESULTS.append({"group": group, "name": name, "status": status, "error": error,
                            "http_requests": len(REQUESTS) - before,
                            "duration_ms": round((time.monotonic() - tick) * 1000, 3)})
            print(f"{len(RESULTS):02d} {status} [{group}] {name}", flush=True)
    except Exception:  # noqa: BLE001 — retain startup failure evidence
        fatal = traceback.format_exc()
    finally:
        failed = sum(item["status"] == "FAIL" for item in RESULTS)
        success = len(RESULTS) == len(SCENARIOS) and failed == 0 and not fatal
        keep = args.keep_running and success
        if not keep:
            stop_server()
        report = {"status": "PASS" if success else "FAIL", "run_id": RUN_ID,
                  "total": len(RESULTS), "passed": len(RESULTS) - failed, "failed": failed,
                  "skipped": 0, "planned": len(SCENARIOS), "http_requests": len(REQUESTS),
                  "duration_ms": round((time.monotonic() - started) * 1000, 3),
                  "runtime": {"python": sys.version, "fastapi": importlib.metadata.version("fastapi"),
                              "uvicorn": importlib.metadata.version("uvicorn"), "hostname": socket.gethostname(),
                              "docker": Path("/.dockerenv").exists(), "cwd": str(Path.cwd())},
                  "server": {"pid": PROCESS.pid if PROCESS else None, "url": BASE, "running": keep},
                  "fatal_error": fatal, "cases": RESULTS, "requests": REQUESTS}
        Path("test-results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
        Path("runtime.json").write_text(json.dumps(report["server"], indent=2))
        print(f"RESULT: {report['status']} {report['passed']}/{report['total']}; HTTP={len(REQUESTS)}", flush=True)
        if fatal:
            print(fatal, file=sys.stderr)
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
