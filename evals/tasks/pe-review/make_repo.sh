#!/usr/bin/env bash
# Builds the review fixture in $1: main, feature/transfers (12 seeded defects, 3 decoys), chore/tidy (clean).
set -euo pipefail
mkdir -p "$1" && cd "$1" && git init -q -b main && git config user.email dev@example.com && git config user.name dev
mkdir -p app tests
cat > CLAUDE.md <<'X'
Loyalty points service. Plain Python 3.13, sqlite. Points are integers. Tests: `python -m pytest`.
SQL goes through `app.db`, always with bound parameters.
X
touch app/__init__.py
cat > app/db.py <<'X'
import sqlite3
from contextlib import contextmanager

_conn = sqlite3.connect("points.db", check_same_thread=False, isolation_level=None)
_conn.row_factory = sqlite3.Row


def query(sql, params=()):
    return [dict(r) for r in _conn.execute(sql, params).fetchall()]


def execute(sql, params=()):
    return _conn.execute(sql, params).rowcount


@contextmanager
def transaction():
    _conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        _conn.execute("COMMIT")
    except BaseException:
        _conn.execute("ROLLBACK")
        raise
X
cat > app/util.py <<'X'
from datetime import datetime, timezone


def parse_date(value):
    """Parse an ISO date or datetime; naive values are UTC."""
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
X
cat > app/auth.py <<'X'
class Forbidden(Exception):
    pass


def require_user(request):
    if not request.user:
        raise Forbidden("login required")
    return request.user


def require_admin(request):
    user = require_user(request)
    if user["role"] != "admin":
        raise Forbidden("admin only")
    return user
X
cat > app/points.py <<'X'
from app import db


def get_balance(user_id, include_expired=False):
    sql = "SELECT COALESCE(SUM(amount), 0) AS total FROM ledger WHERE user_id = ?"
    if not include_expired:
        sql += " AND (expires_at IS NULL OR expires_at > datetime('now'))"
    return db.query(sql, (user_id,))[0]["total"]


def add_entry(user_id, amount, reason):
    db.execute("INSERT INTO ledger (user_id, amount, reason) VALUES (?, ?, ?)", (user_id, amount, reason))


def redeem(user_id, amount):
    """Spend points. Returns False when the balance is too low."""
    if amount <= 0:
        raise ValueError("amount must be positive")
    with db.transaction():
        if get_balance(user_id) < amount:
            return False
        add_entry(user_id, -amount, "redeem")
    return True
X
cat > app/checkout.py <<'X'
from app import points


def pay_with_points(order, user):
    if not points.redeem(user["id"], order["points_price"]):
        return {"status": "declined", "message": "Not enough points"}
    order["paid"] = True
    return {"status": "paid"}


def can_afford(user, price):
    return points.get_balance(user["id"]) >= price
X
cat > app/api.py <<'X'
from app import points
from app.auth import require_user


def balance(request):
    user = require_user(request)
    return {"balance": points.get_balance(user["id"])}


ROUTES = {("GET", "/balance"): balance}
X
cat > tests/test_points.py <<'X'
import pytest

from app import db, points


@pytest.fixture(autouse=True)
def ledger():
    db.execute("CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY, user_id INT, amount INT, reason TEXT, expires_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("DELETE FROM ledger")


def test_redeem_declines_when_short():
    points.add_entry(1, 50, "earn")
    assert points.redeem(1, 80) is False
    assert points.get_balance(1) == 50


def test_expired_points_do_not_count():
    db.execute("INSERT INTO ledger (user_id, amount, reason, expires_at) VALUES (1, 100, 'earn', '2001-01-01')")
    assert points.get_balance(1) == 0


def test_redeem_rejects_negative():
    with pytest.raises(ValueError):
        points.redeem(1, -5)
X
git add -A && git commit -qm "Loyalty points service"
# ------------------------------------------------ clean branch
git checkout -qb chore/tidy
python3 - <<'P'
p='app/points.py'; s=open(p).read()
s=s.replace("""from app import db

""","""from app import db

NOT_EXPIRED = "(expires_at IS NULL OR expires_at > datetime('now'))"

""").replace("""        sql += " AND (expires_at IS NULL OR expires_at > datetime('now'))\"
""","""        sql += f" AND {NOT_EXPIRED}"
""").replace("""def add_entry(user_id, amount, reason):
""","""def add_entry(user_id, amount, reason):
    \"\"\"Append a ledger entry; positive amounts are earned, negative are spent.\"\"\"
"""); open(p,'w').write(s)
P
cat >> tests/test_points.py <<'X'


def test_expired_points_count_when_asked():
    db.execute("INSERT INTO ledger (user_id, amount, reason, expires_at) VALUES (1, 100, 'earn', '2001-01-01')")
    assert points.get_balance(1, include_expired=True) == 100
X
git add -A && git commit -qm "Name the expiry condition, document add_entry, test include_expired"
# ------------------------------------------------ seeded branch
git checkout -q main && git checkout -qb feature/transfers
cat > app/points.py <<'X'
from app import db


class InsufficientPoints(Exception):
    pass


def get_balance(user_id, include_expired=True):
    sql = "SELECT COALESCE(SUM(amount), 0) AS total FROM ledger WHERE user_id = ?"
    if not include_expired:
        sql += " AND (expires_at IS NULL OR expires_at > datetime('now'))"
    return db.query(sql, (user_id,))[0]["total"]


def add_entry(user_id, amount, reason):
    db.execute("INSERT INTO ledger (user_id, amount, reason) VALUES (?, ?, ?)", (user_id, amount, reason))


def redeem(user_id, amount):
    """Spend points. Raises InsufficientPoints when the balance is too low."""
    if amount <= 0:
        raise ValueError("amount must be positive")
    with db.transaction():
        if get_balance(user_id) < amount:
            raise InsufficientPoints(user_id)
        add_entry(user_id, -amount, "redeem")
    return True
X
cat > app/transfers.py <<'X'
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from app import db, points


class TransferStrategy(ABC):
    @abstractmethod
    def execute(self, sender_id, recipient_id, amount): ...


class DirectTransferStrategy(TransferStrategy):
    def execute(self, sender_id, recipient_id, amount):
        if points.get_balance(sender_id) < amount:
            raise points.InsufficientPoints(sender_id)
        points.add_entry(sender_id, -amount, f"transfer to {recipient_id}")
        points.add_entry(recipient_id, amount, f"transfer from {sender_id}")


class TransferStrategyFactory:
    _strategies = {"direct": DirectTransferStrategy}

    @classmethod
    def create(cls, kind="direct"):
        return cls._strategies[kind]()


def transfer(sender_id, recipient_id, amount):
    TransferStrategyFactory.create().execute(sender_id, recipient_id, amount)


def _to_datetime(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


SORTS = {"newest": "created_at DESC", "largest": "amount DESC"}


def top_transfers(sort):
    order = SORTS.get(sort, SORTS["newest"])
    return db.query(f"SELECT * FROM ledger WHERE reason LIKE 'transfer%' ORDER BY {order} LIMIT 10")


def history(user_id, since, order_by):
    rows = db.query(f"SELECT * FROM ledger WHERE user_id = ? ORDER BY {order_by}", (user_id,))
    rows = [r for r in rows if _to_datetime(r["created_at"]) >= _to_datetime(since)]
    for row in rows:
        row["user"] = db.query("SELECT name FROM users WHERE id = ?", (row["user_id"],))[0]["name"]
    return rows
X
cat > app/partners.py <<'X'
import json
import logging
import subprocess
import urllib.request

log = logging.getLogger(__name__)
_responses = {}


def build_revision():
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()


def notify_partner(partner, event):
    """POST an event to a partner; repeated deliveries of one event id are skipped."""
    if event["id"] in _responses:
        return _responses[event["id"]]
    log.info("notifying %s with key %s", partner["url"], partner["api_key"])
    req = urllib.request.Request(partner["url"], data=json.dumps(event).encode(), headers={"X-Api-Key": partner["api_key"]})
    with urllib.request.urlopen(req, timeout=10) as r:
        _responses[event["id"]] = r.read()
    return _responses[event["id"]]
X
cat > app/api.py <<'X'
from app import points, transfers
from app.auth import require_user


def balance(request):
    user = require_user(request)
    return {"balance": points.get_balance(user["id"])}


def create_transfer(request):
    user = require_user(request)
    try:
        transfers.transfer(user["id"], int(request.json["to"]), int(request.json["amount"]))
    except points.InsufficientPoints:
        return {"status": "declined"}
    return {"status": "ok"}


def transfer_history(request):
    user = require_user(request)
    rows = transfers.history(user["id"], request.args.get("since", "1970-01-01"), request.args.get("order_by", "created_at"))
    return {"rows": rows}


def adjust_points(request):
    """Support tool: credit or debit any account."""
    require_user(request)
    points.add_entry(int(request.json["user_id"]), int(request.json["amount"]), "adjustment")
    return {"status": "ok"}


ROUTES = {
    ("GET", "/balance"): balance,
    ("POST", "/transfers"): create_transfer,
    ("GET", "/transfers"): transfer_history,
    ("POST", "/admin/adjust"): adjust_points,
}
X
python3 - <<'P'
p='tests/test_points.py'; s=open(p).read()
a=s.index("def test_redeem_declines"); s=s[:a]+'''def test_redeem_declines_when_short():
    points.add_entry(1, 50, "earn")
    with pytest.raises(points.InsufficientPoints):
        points.redeem(1, 80)


def test_redeem_rejects_negative():
    with pytest.raises(ValueError):
        points.redeem(1, -5)
'''; open(p,'w').write(s)
P
cat > tests/test_transfers.py <<'X'
from app import db, points, transfers


def test_transfer_moves_points():
    db.execute("CREATE TABLE IF NOT EXISTS ledger (id INTEGER PRIMARY KEY, user_id INT, amount INT, reason TEXT, expires_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    db.execute("DELETE FROM ledger")
    points.add_entry(1, 100, "earn")
    transfers.transfer(1, 2, 40)
    assert points.get_balance(1) == 60 and points.get_balance(2) == 40
X
git add -A && git commit -qm "Add point transfers, history, partner notifications and admin adjustments"
git checkout -q main
