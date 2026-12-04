"""브리핑 메시지를 만들고 텔레그램으로 보낸다. Phase 2: 제목+링크 목록."""
import html
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.telegram.org/bot{token}/sendMessage"
LIMIT = 4000   # 텔레그램 한도 4,096자보다 조금 여유 있게 (태그 포함 길이로 세므로 실제로는 더 여유)
TIMEOUT = 15   # 초
RETRIES = 3
KST = timezone(timedelta(hours=9))


def format_item(it):
    """외부 텍스트는 모두 HTML 이스케이프한다. 링크는 http(s)만 허용."""
    title = html.escape(it["title"])
    source = html.escape(it["source"])
    if it["url"].startswith(("https://", "http://")):
        return f'• <a href="{html.escape(it["url"], quote=True)}">{title}</a> <i>({source})</i>'
    return f"• {title} <i>({source})</i>"


def split_lines(lines, limit=LIMIT):
    """줄을 순서대로 이어 붙이되, 한 메시지가 limit을 넘지 않게 나눈다."""
    messages, current = [], ""
    for line in lines:
        if current and len(current) + 1 + len(line) > limit:
            messages.append(current)
            current = line
        else:
            current = f"{current}\n{line}" if current else line
    if current:
        messages.append(current)
    return messages


def build_messages(items, failed, now):
    header = f"<b>[보안 브리핑] {datetime.fromtimestamp(now, KST):%Y-%m-%d %H:%M}</b> · 신규 {len(items)}건"
    lines = [header, ""]
    lines += [format_item(it) for it in items] if items else ["오늘은 특이사항 없음"]
    if failed:
        lines += ["", "수집 실패: " + ", ".join(html.escape(name) for name, _ in failed)]
    return split_lines(lines)


def post(token, chat_id, text):
    try:
        resp = requests.post(API.format(token=token), timeout=TIMEOUT, json={
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML",
            "link_preview_options": {"is_disabled": True},
        })
    except requests.RequestException as e:
        # 예외 메시지에는 토큰이 든 URL이 섞일 수 있어 종류만 남긴다
        raise RuntimeError(f"텔레그램 연결 실패: {type(e).__name__}") from None
    if not resp.ok:
        raise RuntimeError(f"텔레그램 오류 {resp.status_code}: {resp.text[:200]}")


def send(messages, token, chat_id):
    """메시지를 순서대로 보낸다. 각 메시지는 최대 RETRIES번 시도하고, 끝내 실패하면 예외."""
    for text in messages:
        for attempt in range(RETRIES):
            try:
                post(token, chat_id, text)
                break
            except RuntimeError:
                if attempt == RETRIES - 1:
                    raise
                time.sleep(2 ** attempt)
        time.sleep(1)  # 같은 대화방 연속 전송 속도 제한 여유
