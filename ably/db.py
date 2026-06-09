"""에이블리 워처 전용 SQLite (네이버 봇과 분리된 별도 DB).

이미 알림 보낸 주문(상품주문번호)을 기록해 중복 알림을 막고,
최초 실행 시 기존 주문을 'seen' 처리(부트스트랩)하는 데 쓴다.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ably_watcher.db"

TABLES_SQL = """
CREATE TABLE IF NOT EXISTS seen_orders (
    order_item_id   TEXT PRIMARY KEY,   -- 에이블리 주문 고유 ID (상품주문번호)
    order_no        TEXT,               -- 주문번호
    product_name    TEXT,
    option_name     TEXT,
    quantity        INTEGER,
    orderer         TEXT,
    paid_at         TEXT,               -- 결제일시(원본 문자열)
    notified_at     TEXT,               -- 알림 보낸 시각 (없으면 부트스트랩으로만 기록)
    seen_at         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS state (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""

INDEXES_SQL = """
CREATE INDEX IF NOT EXISTS idx_seen_orders_seen ON seen_orders(seen_at);
"""


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(TABLES_SQL)
        conn.executescript(INDEXES_SQL)


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def is_seen(order_item_id: str) -> bool:
    with get_conn() as conn:
        return conn.execute(
            "SELECT 1 FROM seen_orders WHERE order_item_id = ?", (order_item_id,)
        ).fetchone() is not None


def mark_seen(
    *,
    order_item_id: str,
    order_no: str = "",
    product_name: str = "",
    option_name: str = "",
    quantity: int = 0,
    orderer: str = "",
    paid_at: str = "",
    notified: bool = False,
) -> None:
    from datetime import datetime

    now = datetime.now().isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO seen_orders("
            "order_item_id, order_no, product_name, option_name, quantity, "
            "orderer, paid_at, notified_at, seen_at) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                order_item_id,
                order_no,
                product_name,
                option_name,
                quantity,
                orderer,
                paid_at,
                now if notified else None,
                now,
            ),
        )


def count_seen() -> int:
    with get_conn() as conn:
        return conn.execute("SELECT COUNT(*) FROM seen_orders").fetchone()[0]


def get_state(key: str) -> str | None:
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None


def set_state(key: str, value: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO state(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )
