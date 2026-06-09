"""에이블리 전용 텔레그램 알림 (네이버 봇과 분리된 새 봇/채팅방).

.env 의 ABLY_TELEGRAM_BOT_TOKEN / ABLY_TELEGRAM_CHAT_ID 를 사용한다.
"""
import logging
import os

import requests

log = logging.getLogger(__name__)


def escape_html(text: str) -> str:
    return (
        (str(text) if text is not None else "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def send(text: str) -> bool:
    token = os.environ.get("ABLY_TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("ABLY_TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        log.warning("ABLY telegram credentials missing; skipping send")
        return False

    chunks = _split(text, 3900)  # 텔레그램 메시지 한도 4096자
    ok = True
    for chunk in chunks:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": chunk,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
            timeout=10,
        )
        if not r.ok:
            log.warning("Telegram send failed: %s %s", r.status_code, r.text)
            ok = False
    return ok


def _split(text: str, limit: int) -> list[str]:
    if len(text) <= limit:
        return [text]
    out, buf = [], ""
    for line in text.splitlines(keepends=True):
        if len(buf) + len(line) > limit:
            out.append(buf)
            buf = line
        else:
            buf += line
    if buf:
        out.append(buf)
    return out
