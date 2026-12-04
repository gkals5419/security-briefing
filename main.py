"""브리핑 파이프라인 실행: 수집 → 정규화·중복 제거 → 신규 선별 → 점수·분류 → 텔레그램 전송 → 기록."""
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from briefing.collect import collect
from briefing.deliver import build_messages, send
from briefing.normalize import dedupe, select_new, update_seen
from briefing.rank import select

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state" / "seen.json"
KST = timezone(timedelta(hours=9))


def main():
    sources = yaml.safe_load((ROOT / "sources.yaml").read_text(encoding="utf-8"))["sources"]
    seen = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    now = time.time()

    items, failed = collect(sources)
    unique = dedupe(items)
    new = sorted(select_new(unique, seen, now), key=lambda it: it["published"], reverse=True)

    result = select(new, sources)

    print(f"수집 {len(items)}건 → 중복 제거 {len(unique)}건 → 신규 {len(new)}건 → 선별 {result['selected']}건")
    for section, groups in result["sections"].items():
        for g in groups:  # 점수 규칙 조정용 로그
            t = datetime.fromtimestamp(g["item"]["published"], KST).strftime("%m-%d %H:%M")
            print(f"[{section}] {g['score']:+d}점 {t} [{g['item']['source']}] {g['item']['title']}")
    for name, reason in failed:
        print(f"수집 실패: {name} ({reason})")

    token, chat_id = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID가 없어 전송과 기록을 건너뜀")
        return 0
    messages = build_messages(result, failed, now)
    send(messages, token, chat_id)
    print(f"텔레그램 전송 완료: 메시지 {len(messages)}개")

    # 전송이 성공한 뒤에만 기록한다 (실패하면 다음 실행에서 다시 보낸다).
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(update_seen(seen, new, now), indent=1, sort_keys=True), encoding="utf-8")
    return 1 if len(failed) == len(sources) else 0


if __name__ == "__main__":
    sys.exit(main())
