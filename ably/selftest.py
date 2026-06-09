"""로그인 + 주문 조회 점검용 (텔레그램 발송 안 함).

사용법:
    .env 에 ABLY_EMAIL / ABLY_PASSWORD 를 채운 뒤
    .venv/bin/python -m ably.selftest

출력: 로그인 성공 여부, 최근 주문 건수, 응답 필드 키, 매핑 결과(개인정보는 마스킹).
"""
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import os  # noqa: E402

from ably.ably_api import AblyClient, AblyAuthError, extract_order_fields  # noqa: E402


def _mask(v: str) -> str:
    s = str(v)
    if len(s) <= 4:
        return "*" * len(s)
    return s[:2] + "*" * (len(s) - 4) + s[-2:]


def main() -> None:
    load_dotenv(ROOT / ".env")
    email = os.environ.get("ABLY_EMAIL")
    password = os.environ.get("ABLY_PASSWORD")
    if not (email and password):
        print("❌ .env 에 ABLY_EMAIL / ABLY_PASSWORD 를 먼저 채워주세요")
        sys.exit(1)

    client = AblyClient(email, password)
    try:
        client.login()
        print("✅ 로그인 성공")
    except AblyAuthError as e:
        print(f"❌ 로그인 실패: {e}")
        sys.exit(1)

    orders = client.get_recent_orders(days=14, per_page=10)
    print(f"📦 최근 14일 주문 항목: {len(orders)}건")
    if not orders:
        print("(주문이 없어 필드 구조를 확인할 수 없습니다. 기간을 늘려 다시 시도해 보세요.)")
        return

    first = orders[0]
    print("\n--- 응답 필드 키 (첫 주문) ---")
    print(", ".join(sorted(first.keys())))

    print("\n--- 매핑 결과 (개인정보 마스킹) ---")
    f = extract_order_fields(first)
    for k, v in f.items():
        if k in ("orderer", "phone"):
            v = _mask(v)
        print(f"  {k}: {v}")

    # 매핑이 비어 보이면, 원시 첫 주문을 키만 펼쳐서 보여줌 (값은 일부 마스킹)
    if not f["order_item_id"] or not f["product_name"]:
        print("\n⚠️ 매핑이 비어 보입니다. 원시 첫 주문 구조:")
        print(json.dumps(first, ensure_ascii=False, indent=2, default=str)[:2000])


if __name__ == "__main__":
    main()
