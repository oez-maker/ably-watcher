# 에이블리 주문 알림 봇 (ably-watcher)

에이블리(ABLY) 셀러에게 **새 주문이 들어오면 텔레그램으로 즉시 알려주는** 봇입니다.
셀러 어드민을 계속 들여다보지 않아도, 주문이 들어오는 즉시(기본 60초 이내) 알림을 받습니다.

```
🛍 에이블리 새 주문
상품: 샘플 상품 (블랙)
수량: 1개
금액: 15,900원
구매자: 홍길동 / 010-1234-5678
주문일시: 2026-01-15 14:30
주문번호: 1234567890123
상태: 결제완료
🔗 https://my.a-bly.com/sales/order
```

## ⚠️ 먼저 읽어주세요 (중요)

- 에이블리는 개인 셀러용 **공식 오픈 API 를 제공하지 않습니다.** 이 봇은 셀러
  어드민(`my.a-bly.com`)이 내부적으로 사용하는 **비공식 API** 를 그대로 호출합니다.
- 따라서 에이블리가 내부 구조나 로그인 방식을 바꾸면 **언제든 동작이 멈출 수 있습니다.**
  (로그인이 실패하면 봇이 텔레그램으로 알려줍니다.)
- **본인 소유의 셀러 계정에 대해서만** 사용하세요. 에이블리 이용약관을 확인하고 본인
  책임 하에 사용하시기 바랍니다. 과도한 폴링은 피하세요(기본 60초 권장).
- 이 프로젝트는 에이블리(주)와 아무 관련이 없는 비공식 도구입니다.

## 동작 방식

1. `POST https://api.a-bly.com/seller/login/` 에 `{email, password}` → 응답 `{token}`
2. 이후 요청에 `Authorization: JWT <token>` 헤더로 인증
3. `GET https://api.a-bly.com/seller/order_items/?order=-checked_at&...` 로 최근 주문을 최신순 조회
4. 처음 보는 주문(`sno`)이면 텔레그램 알림, 이미 본 주문은 무시
5. 일정 간격(기본 60초)마다 반복

첫 실행 때는 기존 주문을 조용히 '기록'만 하고(과거 주문 알림 폭탄 방지),
그 이후 들어오는 새 주문부터 알림을 보냅니다.

## 빠른 시작 (로컬)

```bash
git clone <이-레포-주소> ably-watcher
cd ably-watcher

python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env               # 값 채우기 (아래 참고)
python -m ably.selftest            # 로그인/조회 점검 (텔레그램 발송 없음)
python -m ably.main                # 봇 구동
```

## 설정 (`.env`)

```
ABLY_EMAIL=                # 에이블리 셀러 로그인 이메일
ABLY_PASSWORD=             # 에이블리 셀러 로그인 비밀번호
ABLY_TELEGRAM_BOT_TOKEN=   # @BotFather 로 만든 봇 토큰
ABLY_TELEGRAM_CHAT_ID=     # 알림 받을 채팅 ID
ABLY_POLL_SECONDS=60       # (선택) 폴링 간격 초
ABLY_LOOKBACK_DAYS=1       # (선택) 주문 조회 기간 일수
```

> `.env` 는 비밀번호·토큰이 들어가는 파일이라 `.gitignore` 로 깃에 올라가지 않습니다.

### 텔레그램 봇 만들기
1. 텔레그램에서 `@BotFather` → `/newbot` → 봇 토큰 발급 → `ABLY_TELEGRAM_BOT_TOKEN`
2. 만든 봇과 대화창에서 아무 메시지 전송
3. 브라우저로 `https://api.telegram.org/bot<토큰>/getUpdates` 열기 →
   `"chat":{"id":...}` 숫자 → `ABLY_TELEGRAM_CHAT_ID`

## 서버 24시간 구동 (Ubuntu / systemd)

```bash
# 서버에서
git clone <이-레포-주소> /home/ubuntu/ably-watcher
cd /home/ubuntu/ably-watcher
bash deploy/install.sh        # 1회 실행: venv·의존성·서비스·자동업데이트 등록
#   (.env 가 없으면 생성만 하고 멈춤 → 값 채운 뒤 다시 실행)

sudo systemctl status ably-watcher       # 상태
tail -f logs/ably_watcher.log            # 실시간 로그
```

설치 후에는 `git push` 로 main 에 새 커밋이 올라오면 5분 내 자동으로 pull + 재시작됩니다.

## 프로젝트 구조

```
ably/
  ably_api.py   에이블리 로그인 + 주문 조회 (비공식 API 클라이언트)
  main.py       폴링 스케줄러 + 알림 로직
  notifier.py   텔레그램 발송
  db.py         중복 알림 방지용 SQLite
  selftest.py   로그인/조회 점검 도구
deploy/         systemd 서비스 + 설치/자동업데이트 스크립트
```

자세한 응답 필드 설명은 [`ably/README.md`](ably/README.md) 참고.

## 라이선스
@oez.maker
