"""Phase 0: sources.yaml의 피드가 실제로 응답하고 파싱되는지 확인한다.

사용법: python verify_feeds.py [sources.yaml 경로]
판정:
  OK   - 파싱 성공, 최근 24시간 항목 1건 이상 (KEV는 필수 필드 확인)
  WARN - 파싱은 되지만 최근 24시간 항목 0건 (업데이트가 뜸한 피드일 수 있음)
  FAIL - 접속 실패, 파싱 실패, 또는 제목·링크·발행시각을 갖춘 항목 0건
"""
import calendar
import json
import sys
import time
from datetime import datetime, timedelta, timezone

import feedparser
import requests
import yaml

TIMEOUT = 15  # 초
HEADERS = {"User-Agent": "security-briefing/0.1 (personal feed check)"}
DAY = 24 * 3600
KST = timezone(timedelta(hours=9))
KEV_FIELDS = ("cveID", "vendorProject", "product", "vulnerabilityName", "dateAdded", "dueDate")


def entry_time(entry):
    """항목의 발행 시각(UTC epoch 초). 없으면 None."""
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return calendar.timegm(t) if t else None


def check_rss(body, now):
    feed = feedparser.parse(body)
    complete = [e for e in feed.entries if e.get("title") and e.get("link") and entry_time(e)]
    if not complete:
        reason = f"파싱 오류: {feed.bozo_exception}" if feed.bozo else "제목·링크·발행시각을 갖춘 항목 0건"
        return "FAIL", f"전체 {len(feed.entries)}건, {reason}"

    recent = sum(1 for e in complete if now - entry_time(e) <= DAY)
    newest = max(complete, key=entry_time)
    published = datetime.fromtimestamp(entry_time(newest), KST).strftime("%Y-%m-%d %H:%M KST")
    status = "OK" if recent else "WARN"
    return status, (
        f"전체 {len(feed.entries)}건(필드 완전 {len(complete)}건), 최근 24시간 {recent}건\n"
        f"최신: {newest.title} ({published})\n"
        f"{newest.link}"
    )


def check_kev(body, now):
    vulns = json.loads(body).get("vulnerabilities", [])
    if not vulns:
        return "FAIL", "vulnerabilities 항목 0건"
    missing = [k for k in KEV_FIELDS if k not in vulns[0]]
    if missing:
        return "FAIL", f"필드 누락: {', '.join(missing)}"

    week_ago = datetime.fromtimestamp(now - 7 * DAY, timezone.utc).strftime("%Y-%m-%d")
    recent = sum(1 for v in vulns if v["dateAdded"] >= week_ago)
    latest = max(v["dateAdded"] for v in vulns)
    return "OK", f"전체 {len(vulns)}건, 최근 7일 추가 {recent}건, 최신 등록일 {latest}"


CHECKERS = {"rss": check_rss, "kev": check_kev}


def check_source(src, now):
    resp = requests.get(src["url"], headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    status, detail = CHECKERS[src["type"]](resp.content, now)
    if resp.url != src["url"]:
        detail += f"\n리다이렉트됨 → {resp.url} (sources.yaml 주소 갱신 권장)"
    return status, detail


def main(path):
    with open(path, encoding="utf-8") as f:
        sources = yaml.safe_load(f)["sources"]

    now = time.time()
    counts = {"OK": 0, "WARN": 0, "FAIL": 0}
    for src in sources:
        try:
            status, detail = check_source(src, now)
        except Exception as e:  # 소스 하나가 실패해도 나머지는 계속 확인한다
            status, detail = "FAIL", f"{type(e).__name__}: {e}"
        counts[status] += 1
        print(f"[{status}] {src['name']}  {src['url']}")
        for line in detail.splitlines():
            print(f"    {line}")

    print(f"\n총 {len(sources)}개: OK {counts['OK']}, WARN {counts['WARN']}, FAIL {counts['FAIL']}")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "sources.yaml"))
