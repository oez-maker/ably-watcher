"""에이블리 셀러 어드민(api.a-bly.com) 비공식 클라이언트.

공식 오픈 API 가 없어, 셀러 어드민(my.a-bly.com)이 내부적으로 호출하는
JSON API 를 그대로 사용한다. 아이디/비밀번호로 로그인해 토큰을 받고,
그 토큰으로 주문목록을 폴링한다.

⚠️ 비공식이라 에이블리가 내부 API/로그인 방식을 바꾸면 수정이 필요하다.
"""
import logging
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.a-bly.com"
KST = timezone(timedelta(hours=9))

log = logging.getLogger(__name__)

# 주문목록 조회 시 포함할 배송 타입 (어드민 기본값과 동일)
DELIVERY_TYPES = ["standard", "today", "combine", "reserved"]

# 어드민(my.a-bly.com)의 실제 요청을 흉내낸 기본 헤더.
# x-token-type: ably 는 어드민이 모든 API 요청에 싣는 헤더.
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://my.a-bly.com",
    "Referer": "https://my.a-bly.com/",
    "x-token-type": "ably",
}

LOGIN_URL = f"{API}/seller/login/"


class AblyAuthError(Exception):
    """로그인 실패 / 세션 만료."""


class AblyClient:
    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        self._token: str | None = None

    # ---- 인증 ----

    def login(self) -> None:
        """아이디/비밀번호로 로그인해 토큰을 세션에 설정한다.

        POST https://api.a-bly.com/seller/login/  {email, password}
          성공 → {"token": "..."} → 이후 요청에 Authorization: JWT <token>
          실패 → {"message": "...", "code": ...} (200 외 상태코드)
        """
        try:
            r = self.session.post(
                LOGIN_URL,
                json={"email": self.email, "password": self.password},
                timeout=15,
            )
        except requests.RequestException as e:
            raise AblyAuthError(f"로그인 요청 실패: {e}") from e

        if r.status_code != 200:
            try:
                msg = r.json().get("message") or r.text[:200]
            except Exception:
                msg = r.text[:200]
            raise AblyAuthError(f"로그인 실패 ({r.status_code}): {msg}")

        token = (r.json() or {}).get("token")
        if not token:
            raise AblyAuthError("로그인 응답에 token 이 없습니다")

        self._token = token
        self.session.headers["Authorization"] = f"JWT {token}"
        log.info("에이블리 로그인 성공")

    def _ensure_auth(self) -> None:
        if not self._token:
            self.login()

    # ---- 주문 ----

    def get_recent_orders(self, days: int = 1, per_page: int = 50) -> list[dict]:
        """최근 `days` 일치 주문을 최신 접수순으로 조회.

        order=-checked_at → 최근 접수 주문이 맨 앞.
        """
        self._ensure_auth()

        now = datetime.now(KST)
        start = (now - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
        end = now.strftime("%Y-%m-%d 23:59:59")

        params = [
            ("order", "-checked_at"),
            ("page", "1"),
            ("per_page", str(per_page)),
            ("start_date", start),
            ("end_date", end),
            ("date_type", "checked_at"),
        ]
        params += [("delivery_type[]", t) for t in DELIVERY_TYPES]

        r = self.session.get(
            f"{API}/seller/order_items/", params=params, timeout=20
        )
        if r.status_code in (401, 403):
            # 토큰 만료 추정 → 1회 재로그인 후 재시도
            log.info("Auth expired (%s); re-login", r.status_code)
            self._token = None
            self._ensure_auth()
            r = self.session.get(
                f"{API}/seller/order_items/", params=params, timeout=20
            )
        r.raise_for_status()
        return _extract_order_items(r.json())


# ---- 응답 파서 (필드명은 응답 캡처 후 확정/보강) ----

def _extract_order_items(body: dict) -> list[dict]:
    """응답 JSON 에서 주문 항목 리스트를 꺼낸다.

    비공식 스키마라 가능한 키들을 fallback 으로 시도한다.
    """
    for key in ("order_items", "results", "data", "items"):
        v = body.get(key)
        if isinstance(v, list):
            return v
    return []


def extract_order_fields(item: dict) -> dict:
    """주문 한 건(order_item)에서 알림에 쓸 필드를 추출.

    필드명은 실제 api.a-bly.com/seller/order_items/ 응답 기준으로 확정됨.
    """
    def pick(*keys, default=""):
        for k in keys:
            v = item.get(k)
            if v not in (None, ""):
                return v
        return default

    return {
        "order_item_id": str(pick("sno")),            # 주문항목 고유 ID
        "order_no": str(pick("order_sno")),           # 주문번호
        "product_no": str(pick("goods_sno")),         # 상품번호
        "product_name": str(pick("goods_name")),      # 상품명
        "option_name": str(pick("option_info")),      # 옵션정보
        "quantity": int(pick("ea", default=0) or 0),  # 수량
        "orderer": str(pick("buyer_name")),           # 주문자명
        "phone": str(pick("buyer_tel")),              # 연락처
        "ordered_at": str(pick("ordered_at")),        # 주문일시
        "status": str(pick("status")),                # 주문상태
        "price": pick("price", default=0),            # 결제금액(상품)
    }
