"""에이블리 주문 알림 봇.

아이디/비밀번호로 에이블리 셀러 어드민에 로그인 → 주문목록을 주기적으로 폴링 →
새 주문이 보이면 텔레그램(전용 봇)으로 즉시 알림.

최초 실행 시에는 기존 주문을 모두 'seen' 처리(부트스트랩)해서 과거 주문이
한꺼번에 알림으로 쏟아지는 걸 막는다.
"""
import logging
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ably import db, notifier  # noqa: E402
from ably.ably_api import AblyClient, AblyAuthError, extract_order_fields  # noqa: E402
from ably.notifier import escape_html  # noqa: E402

KST = timezone(timedelta(hours=9))
log = logging.getLogger("ably-watcher")

POLL_SECONDS = int(os.environ.get("ABLY_POLL_SECONDS", "60"))
LOOKBACK_DAYS = int(os.environ.get("ABLY_LOOKBACK_DAYS", "1"))


def setup_logging() -> None:
    logs_dir = ROOT / "logs"
    logs_dir.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(logs_dir / "ably_watcher.log", encoding="utf-8"),
        ],
    )


def poll_orders(client: AblyClient) -> None:
    try:
        items = client.get_recent_orders(days=LOOKBACK_DAYS)
    except AblyAuthError:
        log.exception("에이블리 인증 실패 — 아이디/비밀번호 확인 필요")
        notifier.send("⚠️ <b>에이블리 로그인 실패</b>\n아이디/비밀번호 또는 보안확인을 점검해주세요.")
        return
    except Exception:
        log.exception("주문 조회 실패")
        return

    first_run = db.get_state("bootstrapped") is None
    new_count = 0

    # order=-checked_at 라 최신순. 오래된 것부터 알리도록 역순 처리.
    for item in reversed(items):
        fields = extract_order_fields(item)
        oid = fields["order_item_id"]
        if not oid or db.is_seen(oid):
            continue

        if first_run:
            # 부트스트랩: 알림 없이 seen 처리만
            db.mark_seen(
                order_item_id=oid,
                order_no=fields["order_no"],
                product_name=fields["product_name"],
                option_name=fields["option_name"],
                quantity=fields["quantity"],
                orderer=fields["orderer"],
                paid_at=fields["ordered_at"],
                notified=False,
            )
            continue

        _send_order_alert(fields)
        db.mark_seen(
            order_item_id=oid,
            order_no=fields["order_no"],
            product_name=fields["product_name"],
            option_name=fields["option_name"],
            quantity=fields["quantity"],
            orderer=fields["orderer"],
            paid_at=fields["ordered_at"],
            notified=True,
        )
        new_count += 1

    if first_run:
        db.set_state("bootstrapped", datetime.now(KST).isoformat())
        log.info("부트스트랩 완료: 기존 주문 %d건 seen 처리 (알림 없음)", db.count_seen())
        notifier.send(
            "✅ <b>에이블리 주문 알림 봇 시작</b>\n"
            f"기존 주문 {db.count_seen()}건은 알림 없이 기록했고, "
            "지금부터 새 주문만 알려드립니다."
        )
    else:
        log.info("폴링 완료: 새 주문 %d건", new_count)


def _send_order_alert(f: dict) -> None:
    parts = [
        "🛍 <b>에이블리 새 주문</b>",
        f"상품: {escape_html(f['product_name'])}"
        + (f" ({escape_html(f['option_name'])})" if f["option_name"] else ""),
        f"수량: {f['quantity']}개",
    ]
    try:
        price = int(f.get("price") or 0)
    except (TypeError, ValueError):
        price = 0
    if price:
        parts.append(f"금액: {price:,}원")
    if f["orderer"]:
        buyer = escape_html(f["orderer"])
        if f["phone"]:
            buyer += f" / {escape_html(f['phone'])}"
        parts.append(f"구매자: {buyer}")
    if f["ordered_at"]:
        parts.append(f"주문일시: {escape_html(f['ordered_at'])}")
    if f["order_no"]:
        parts.append(f"주문번호: <code>{escape_html(f['order_no'])}</code>")
    if f["status"]:
        parts.append(f"상태: {escape_html(f['status'])}")
    parts.append("🔗 https://my.a-bly.com/sales/order")

    notifier.send("\n".join(parts))


def main() -> None:
    load_dotenv(ROOT / ".env")
    setup_logging()
    db.init_db()

    email = os.environ.get("ABLY_EMAIL")
    password = os.environ.get("ABLY_PASSWORD")
    if not (email and password):
        log.error("ABLY_EMAIL / ABLY_PASSWORD 가 .env 에 없습니다")
        sys.exit(1)

    if not (os.environ.get("ABLY_TELEGRAM_BOT_TOKEN") and os.environ.get("ABLY_TELEGRAM_CHAT_ID")):
        log.error("ABLY_TELEGRAM_BOT_TOKEN / ABLY_TELEGRAM_CHAT_ID 가 .env 에 없습니다")
        sys.exit(1)

    client = AblyClient(email, password)

    sched = BlockingScheduler(timezone="Asia/Seoul")
    sched.add_job(
        poll_orders,
        "interval",
        seconds=POLL_SECONDS,
        args=[client],
        id="ably_poll_orders",
        max_instances=1,
        coalesce=True,
        next_run_time=datetime.now(KST),
    )

    log.info("에이블리 워처 시작. 폴링 간격=%ss", POLL_SECONDS)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("에이블리 워처 종료")


if __name__ == "__main__":
    main()
