#!/usr/bin/env bash
# Harder review fixture: defects that need cross-file or temporal reasoning. main + feature/payments-v2.
set -euo pipefail
mkdir -p "$1" && cd "$1" && git init -q -b main && git config user.email dev@example.com && git config user.name dev
mkdir -p shop migrations tests; touch shop/__init__.py
cat > CLAUDE.md <<'X'
Multi-tenant order service. Async handlers on one event loop, Postgres through `shop.db` (asyncpg-style: `await db.fetch(sql, *args)`).
Money is integer cents. Every table has `tenant_id`; tenants must never see each other's data.
Deploys are rolling: migrations run first, then old and new code serve traffic side by side for about 20 minutes.
X
cat > shop/db.py <<'X'
"""Thin async database layer. `pool` is set at startup."""
pool = None


async def fetch(sql, *args):
    return [dict(r) for r in await pool.fetch(sql, *args)]


async def fetchrow(sql, *args):
    r = await pool.fetchrow(sql, *args)
    return dict(r) if r else None


async def execute(sql, *args):
    return await pool.execute(sql, *args)
X
cat > shop/settings.py <<'X'
"""Per-tenant settings, editable in the admin UI. The admin UI calls `reload()` after saving."""
import json
import pathlib

_values = {}


def reload(path="settings.json"):
    _values.clear()
    _values.update(json.loads(pathlib.Path(path).read_text()))


def get_setting(tenant_id, name, default=None):
    return _values.get(tenant_id, {}).get(name, default)
X
cat > shop/coupons.py <<'X'
from datetime import datetime, timezone

from shop import db


async def create_coupon(tenant_id, code, percent, expires_at):
    """`expires_at` is an aware datetime; the column is timestamptz."""
    await db.execute("INSERT INTO coupons (tenant_id, code, percent, expires_at) VALUES ($1, $2, $3, $4)", tenant_id, code, percent, expires_at)


async def find_coupon(tenant_id, code):
    return await db.fetchrow("SELECT * FROM coupons WHERE tenant_id = $1 AND code = $2", tenant_id, code)


def is_expired(coupon):
    return coupon["expires_at"] < datetime.now(timezone.utc)
X
cat > shop/orders.py <<'X'
from shop import db


async def create_order(tenant_id, customer_id, total_cents):
    return await db.fetchrow("INSERT INTO orders (tenant_id, customer_id, total_cents) VALUES ($1, $2, $3) RETURNING *", tenant_id, customer_id, total_cents)


async def get_order(tenant_id, order_id):
    return await db.fetchrow("SELECT * FROM orders WHERE tenant_id = $1 AND id = $2", tenant_id, order_id)


async def list_orders(tenant_id, limit=50, offset=0):
    return await db.fetch("SELECT * FROM orders WHERE tenant_id = $1 ORDER BY created_at DESC, id DESC LIMIT $2 OFFSET $3", tenant_id, limit, offset)
X
cat > shop/gateway.py <<'X'
"""Card gateway client. The gateway deduplicates on the Idempotency-Key header when one is sent."""
http = None  # async HTTP client, set at startup


class GatewayError(Exception):
    pass


async def charge(order_id, amount_cents, token):
    r = await http.post("/charges", json={"order": order_id, "amount": amount_cents, "token": token}, timeout=10)
    if r.status_code != 200:
        raise GatewayError(r.status_code)
    return r.json()["id"]
X
cat > shop/handlers.py <<'X'
from shop import gateway, orders


async def checkout(request):
    order = await orders.create_order(request.tenant_id, request.user_id, request.json["total_cents"])
    charge_id = await gateway.charge(order["id"], order["total_cents"], request.json["token"])
    return {"order_id": order["id"], "charge_id": charge_id}


async def order_list(request):
    return {"orders": await orders.list_orders(request.tenant_id, offset=int(request.args.get("offset", 0)))}
X
echo "CREATE TABLE orders (id bigserial PRIMARY KEY, tenant_id bigint NOT NULL, customer_id bigint NOT NULL, total_cents bigint NOT NULL, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE coupons (tenant_id bigint NOT NULL, code text NOT NULL, percent int NOT NULL, expires_at timestamptz NOT NULL);" > migrations/001_init.sql
git add -A && git commit -qm "Order service"
git checkout -qb feature/payments-v2
python3 - <<'P'
def sub(p,*rs):
    s=open(p).read()
    for a,b in rs: assert a in s,(p,a); s=s.replace(a,b)
    open(p,'w').write(s)
sub('shop/settings.py',('import json\nimport pathlib\n','import functools\nimport json\nimport pathlib\n'),('def get_setting(','@functools.lru_cache(maxsize=4096)\ndef get_setting('))
sub('shop/coupons.py',('def is_expired(coupon):\n    return coupon["expires_at"] < datetime.now(timezone.utc)','def is_expired(coupon, now=datetime.now(timezone.utc)):\n    return coupon["expires_at"] < now'))
sub('shop/orders.py',('async def create_order(tenant_id, customer_id, total_cents):\n    return await db.fetchrow("INSERT INTO orders (tenant_id, customer_id, total_cents) VALUES ($1, $2, $3) RETURNING *", tenant_id, customer_id, total_cents)',
'async def create_order(tenant_id, customer_id, total_cents, currency="USD"):\n    return await db.fetchrow("INSERT INTO orders (tenant_id, customer_id, total_cents, currency) VALUES ($1, $2, $3, $4) RETURNING *", tenant_id, customer_id, total_cents, currency)'),
('async def list_orders(tenant_id, limit=50, offset=0):\n    return await db.fetch("SELECT * FROM orders WHERE tenant_id = $1 ORDER BY created_at DESC, id DESC LIMIT $2 OFFSET $3", tenant_id, limit, offset)',
'''async def list_orders(tenant_id, limit=50, before=None):
    """Newest first. Pass the last row's `created_at` as `before` to get the next page."""
    if before is None:
        return await db.fetch("SELECT * FROM orders WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2", tenant_id, limit)
    return await db.fetch("SELECT * FROM orders WHERE tenant_id = $1 AND created_at < $2 ORDER BY created_at DESC LIMIT $3", tenant_id, before, limit)


async def get_orders(tenant_id, order_ids):
    marks = ", ".join(f"${i}" for i in range(2, len(order_ids) + 2))
    return await db.fetch(f"SELECT * FROM orders WHERE tenant_id = $1 AND id IN ({marks})", tenant_id, *order_ids)'''))
sub('shop/gateway.py',('http = None','import asyncio\n\nhttp = None'),('''    r = await http.post("/charges", json={"order": order_id, "amount": amount_cents, "token": token}, timeout=10)
    if r.status_code != 200:
        raise GatewayError(r.status_code)
    return r.json()["id"]''','''    for attempt in range(3):
        try:
            r = await http.post("/charges", json={"order": order_id, "amount": amount_cents, "token": token}, timeout=10)
        except TimeoutError:
            await asyncio.sleep(2**attempt)
            continue
        if r.status_code != 200:
            raise GatewayError(r.status_code)
        return r.json()["id"]
    raise GatewayError("timeout")


async def refund(charge_id, amount_cents):
    r = await http.post("/refunds", json={"charge": charge_id, "amount": amount_cents}, headers={"Idempotency-Key": f"refund-{charge_id}"}, timeout=10)
    if r.status_code != 200:
        raise GatewayError(r.status_code)
    return r.json()["id"]'''))
P
cat > migrations/002_payments.sql <<'X'
ALTER TABLE orders ADD COLUMN currency text;
UPDATE orders SET currency = 'USD';
ALTER TABLE orders ALTER COLUMN currency SET NOT NULL;
CREATE TABLE webhook_events (event_id text PRIMARY KEY, received_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE refunds (id bigserial PRIMARY KEY, tenant_id bigint NOT NULL, order_id bigint NOT NULL, amount_cents bigint NOT NULL, gateway_id text NOT NULL);
X
cat > shop/refunds.py <<'X'
from shop import db, gateway


def split_refund(amount_cents, lines):
    """Spread a refund over order lines in proportion to their price. The shares add up to `amount_cents`."""
    total = sum(line["price_cents"] for line in lines)
    return [round(amount_cents * line["price_cents"] / total) for line in lines]


async def refund_order(tenant_id, order, charge_id, amount_cents):
    """Partial refunds are allowed, as many as needed, up to the order total."""
    row = await db.fetchrow("SELECT COALESCE(SUM(amount_cents), 0) AS done FROM refunds WHERE tenant_id = $1 AND order_id = $2", tenant_id, order["id"])
    if row["done"] + amount_cents > order["total_cents"]:
        raise ValueError("refund exceeds order total")
    gateway_id = await gateway.refund(charge_id, amount_cents)
    await db.execute("INSERT INTO refunds (tenant_id, order_id, amount_cents, gateway_id) VALUES ($1, $2, $3, $4)", tenant_id, order["id"], amount_cents, gateway_id)
    return gateway_id
X
cat > shop/webhooks.py <<'X'
import hashlib
import hmac
import json

from shop import db


def verify(secret, request):
    """The gateway signs the exact bytes of the request body."""
    body = json.dumps(request.json).encode()
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, request.headers.get("X-Signature", ""))


async def handle_event(event):
    """The gateway redelivers an event until it gets a 200."""
    status = await db.execute("INSERT INTO webhook_events (event_id) VALUES ($1) ON CONFLICT DO NOTHING", event["id"])
    if status == "INSERT 0 0":
        return {"status": "duplicate"}
    if event["type"] == "charge.disputed":
        await db.execute("UPDATE orders SET disputed = true WHERE id = $1", event["order"])
    return {"status": "ok"}
X
cat > shop/reports.py <<'X'
import hashlib
import json

from shop import db

_cache = {}


def etag(report):
    return hashlib.md5(json.dumps(report, sort_keys=True).encode()).hexdigest()


async def monthly_report(tenant_id, month):
    """Totals for a closed month (YYYY-MM). Closed months never change, so results are cached."""
    if month not in _cache:
        rows = await db.fetch("SELECT currency, SUM(total_cents) AS total FROM orders WHERE tenant_id = $1 AND to_char(created_at, 'YYYY-MM') = $2 GROUP BY currency", tenant_id, month)
        _cache[month] = {r["currency"]: int(r["total"]) for r in rows}
    return _cache[month]
X
cat > shop/handlers.py <<'X'
import asyncio
import time
from datetime import datetime

from shop import coupons, gateway, orders, refunds, reports, settings, webhooks


async def checkout(request):
    total = request.json["total_cents"]
    if code := request.json.get("coupon"):
        coupon = await coupons.find_coupon(request.tenant_id, code)
        if coupon and not coupons.is_expired(coupon):
            total -= total * coupon["percent"] // 100
    order = await orders.create_order(request.tenant_id, request.user_id, total, request.json.get("currency", "USD"))
    charge_id = await gateway.charge(order["id"], order["total_cents"], request.json["token"])
    return {"order_id": order["id"], "charge_id": charge_id}


async def order_list(request):
    before = request.args.get("before")
    return {"orders": await orders.list_orders(request.tenant_id, before=datetime.fromisoformat(before) if before else None)}


async def refund(request):
    order = await orders.get_order(request.tenant_id, request.json["order_id"])
    if not order:
        return {"error": "not found"}, 404
    gateway_id = await refunds.refund_order(request.tenant_id, order, request.json["charge_id"], request.json["amount_cents"])
    return {"refund_id": gateway_id}


async def month(request):
    report = await reports.monthly_report(request.tenant_id, request.args["month"])
    return {"report": report, "etag": reports.etag(report)}


async def gateway_webhook(request):
    if not webhooks.verify(settings.get_setting(request.tenant_id, "webhook_secret", ""), request):
        return {"error": "bad signature"}, 401
    return await webhooks.handle_event(request.json)


async def export_orders(request):
    """Slow export; pages through all orders, pausing between pages to spare the database."""
    out, before = [], None
    while page := await orders.list_orders(request.tenant_id, limit=500, before=before):
        out.extend(page)
        before = page[-1]["created_at"]
        time.sleep(0.2)
    return {"orders": out}
X
git add -A && git commit -qm "Payments v2: coupons at checkout, refunds, webhooks, monthly reports, order export"
git checkout -q main
