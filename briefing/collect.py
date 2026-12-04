"""소스별로 피드를 받아 공통 스키마 항목으로 바꾼다."""
import calendar
import json
import re
import time

import feedparser
import requests

from briefing.normalize import make_item

TIMEOUT = 15  # 초
HEADERS = {"User-Agent": "security-briefing/0.1 (personal feed reader)"}
# 발행시각 문자열 끝의 시간대 표기 (Z, +09:00, +0900, GMT, KST 등)
TZ_SUFFIX = re.compile(r"(Z|[+-]\d{2}:?\d{2}|[A-Za-z]{2,5})\s*$")


def fetch(url):
    resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.content


def parse_rss(body, src):
    items = []
    for e in feedparser.parse(body).entries:
        parsed = e.get("published_parsed") or e.get("updated_parsed")
        if not (e.get("title") and e.get("link") and parsed):
            continue
        published = calendar.timegm(parsed)  # feedparser는 시간대 표기가 없으면 UTC로 본다
        raw = e.get("published") or e.get("updated") or ""
        if "naive_tz_hours" in src and not TZ_SUFFIX.search(raw):
            published -= src["naive_tz_hours"] * 3600
        items.append(make_item(src["name"], e.title, e.link, published, e.get("summary", "")))
    return items


def parse_kev(body, src):
    items = []
    for v in json.loads(body)["vulnerabilities"]:
        items.append(make_item(
            src["name"],
            f"{v['cveID']} {v['vulnerabilityName']}",
            f"https://nvd.nist.gov/vuln/detail/{v['cveID']}",
            calendar.timegm(time.strptime(v["dateAdded"], "%Y-%m-%d")),
            v.get("shortDescription", ""),
        ))
    return items


PARSERS = {"rss": parse_rss, "kev": parse_kev}


def collect(sources):
    """모든 소스를 모은다. 실패한 소스는 건너뛰고 (이름, 사유) 목록으로 돌려준다."""
    items, failed = [], []
    for src in sources:
        try:
            items += PARSERS[src["type"]](fetch(src["url"]), src)
        except Exception as e:  # 소스 하나가 실패해도 나머지는 계속 모은다
            failed.append((src["name"], f"{type(e).__name__}: {e}"))
    return items, failed
