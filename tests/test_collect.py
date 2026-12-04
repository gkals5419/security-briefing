import calendar
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from briefing import collect as c  # noqa: E402

KST_SRC = {"name": "보안뉴스", "naive_tz_hours": 9}
UTC_0330 = calendar.timegm((2026, 12, 4, 3, 30, 0))  # 한국 시각 12:30


def rss(pub_date):
    return (
        '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>t</title>'
        "<item><title>기사</title><link>https://www.boannews.com/news/articleView.html?idxno=1</link>"
        f"<pubDate>{pub_date}</pubDate></item></channel></rss>"
    ).encode()


def test_naive_kst_time_converted_to_utc():  # 보안뉴스 실제 형식
    [it] = c.parse_rss(rss("2026-12-04 12:30:00"), KST_SRC)
    assert it["published"] == UTC_0330


def test_time_with_timezone_not_shifted_again():
    [it] = c.parse_rss(rss("Fri, 04 Dec 2026 12:30:00 +0900"), KST_SRC)
    assert it["published"] == UTC_0330


def test_entry_without_date_skipped():
    body = rss("").replace(b"<pubDate></pubDate>", b"")
    assert c.parse_rss(body, {"name": "x"}) == []


def test_kev_item():
    body = json.dumps({"vulnerabilities": [{
        "cveID": "CVE-2026-0001",
        "vulnerabilityName": "Example RCE",
        "dateAdded": "2026-12-03",
        "shortDescription": "desc",
    }]}).encode()
    [it] = c.parse_kev(body, {"name": "CISA KEV"})
    assert it["url"] == "https://nvd.nist.gov/vuln/detail/CVE-2026-0001"
    assert it["cves"] == ["CVE-2026-0001"]
    assert it["published"] == calendar.timegm((2026, 12, 3, 0, 0, 0))


def test_failed_source_does_not_stop_others(monkeypatch):
    def fake_fetch(url):
        if "bad" in url:
            raise ConnectionError("down")
        return rss("Fri, 04 Dec 2026 12:30:00 +0900")

    monkeypatch.setattr(c, "fetch", fake_fetch)
    sources = [
        {"name": "bad", "type": "rss", "url": "https://bad.example"},
        {"name": "good", "type": "rss", "url": "https://good.example"},
    ]
    items, failed = c.collect(sources)
    assert len(items) == 1
    assert failed[0][0] == "bad"
