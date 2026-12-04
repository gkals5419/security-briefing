"""브리핑 메시지를 만들고 텔레그램으로 보낸다."""
import html
import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.telegram.org/bot{token}/sendMessage"
LIMIT = 4000   # 텔레그램 한도 4,096자보다 조금 여유 있게 (태그 포함 길이로 세므로 실제로는 더 여유)
TIMEOUT = 15   # 초
RETRIES = 3
KST = timezone(timedelta(hours=9))
SUMMARY_LEN = 150
SECTIONS = [("긴급", "[긴급] 실제 악용 취약점"), ("주요", "[주요] 위협·사고"), ("국내", "[국내] 기관 공지·정책")]


def link(it):
    """외부 텍스트는 모두 HTML 이스케이프한다. 링크는 http(s)만 허용."""
    title = html.escape(it["title"])
    if it["url"].startswith(("https://", "http://")):
        return f'<a href="{html.escape(it["url"], quote=True)}">{title}</a>'
    return title


def format_item(it):
    return f"• {link(it)} <i>({html.escape(it['source'])})</i>"


def shorten(text, limit=SUMMARY_LEN):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    return (cut[:space] if space > limit // 2 else cut) + "…"


def format_group(no, group):
    it = group["item"]
    others = f", 외 {group['others']}곳" if group["others"] else ""
    lines = [f"{no}. {link(it)} <i>({html.escape(it['source'])}{others})</i>"]
    if it["summary"]:
        lines.append(f"   {html.escape(shorten(it['summary']))}")
    return lines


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


def build_messages(result, failed, now):
    """result는 rank.select()의 결과."""
    lines = [
        f"<b>[보안 브리핑] {datetime.fromtimestamp(now, KST):%Y-%m-%d %H:%M}</b>",
        f"신규 {result['total']}건 중 {result['selected']}건 선별",
    ]
    no = 0
    for key, title in SECTIONS:
        if result["sections"][key]:
            lines += ["", f"<b>{title}</b>"]
            for group in result["sections"][key]:
                no += 1
                lines += format_group(no, group)
    if result["more"]:
        lines += ["", "<b>[더 보기]</b>"] + [format_item(it) for it in result["more"]]
        if result["hidden"]:
            lines.append(f"… 외 {result['hidden']}건")
    if not no and not result["more"]:
        lines += ["", "오늘은 특이사항 없음"]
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
