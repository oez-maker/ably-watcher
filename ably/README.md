# ably/ — 기술 참조

봇의 동작·설치는 최상위 [`README.md`](../README.md) 를 참고하세요.
이 문서는 비공식 API 의 엔드포인트와 응답 필드를 정리한 기술 참조입니다.

## 사용하는 비공식 엔드포인트

에이블리는 개인 셀러용 공식 오픈 API 가 없어, 셀러 어드민(`my.a-bly.com`)이
내부적으로 호출하는 JSON API 를 그대로 사용합니다.

| 동작 | 요청 |
|---|---|
| 로그인 | `POST https://api.a-bly.com/seller/login/` 바디 `{email, password}` → `{token}` |
| 인증 헤더 | `Authorization: JWT <token>` (+ `x-token-type: ably`) |
| 주문 조회 | `GET https://api.a-bly.com/seller/order_items/?order=-checked_at&date_type=checked_at&start_date=...&end_date=...&delivery_type[]=...` |

> ⚠️ 비공식 API라 에이블리가 내부 구조/로그인 방식을 바꾸면 코드 수정이 필요할 수 있습니다.
> 로그인이 실패하면 봇이 텔레그램으로 알려줍니다.

## 주요 응답 필드 (order_items)

| 코드 키 | 의미 |
|---|---|
| `sno` | 주문항목 고유 ID (중복 알림 방지 키) |
| `order_sno` | 주문번호 |
| `goods_sno` / `goods_name` | 상품번호 / 상품명 |
| `option_info` | 옵션정보 |
| `ea` | 수량 |
| `buyer_name` / `buyer_tel` | 주문자명 / 연락처 |
| `ordered_at` / `checked_at` | 주문일시 / 접수일시(정렬 기준) |
| `status` | 주문상태 (예: 결제완료, 배송중) |
| `price` | 상품 결제금액 |

## 점검 도구

```bash
python -m ably.selftest   # 로그인 + 최근 주문 조회 (텔레그램 발송 없음, 개인정보 마스킹)
```
