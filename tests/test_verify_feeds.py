"""verify_feeds의 판정 로직을 네트워크 없이 샘플 데이터로 확인한다."""
import json
import sys
from email.utils import formatdate
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from verify_feeds import DAY, check_kev, check_rss  # noqa: E402

NOW = 1_795_000_000  # 고정 시각 (2026-11)


def rss(items, encoding="utf-8"):
    body = "".join(f"<item>{i}</item>" for i in items)
    xml = (
        f'<?xml version="1.0" encoding="{encoding}"?>'
        f"<rss version=\"2.0\"><channel><title>t</title>{body}</channel></rss>"
    )
    return xml.encode(encoding)


def item(title="랜섬웨어 공격 &lt;긴급&gt;", link="https://example.com/a", ago=3600):
    pub = f"<pubDate>{formatdate(NOW - ago, usegmt=True)}</pubDate>" if ago is not None else ""
    return f"<title>{title}</title><link>{link}</link>{pub}"


def test_rss_recent_item_is_ok():
    status, detail = check_rss(rss([item()]), NOW)
    assert status == "OK"
    assert "최근 24시간 1건" in detail
    assert "랜섬웨어 공격 <긴급>" in detail  # 엔티티가 원래 글자로 풀린다


def test_rss_only_old_items_is_warn():
    status, _ = check_rss(rss([item(ago=3 * DAY)]), NOW)
    assert status == "WARN"


def test_rss_without_pubdate_is_fail():
    status, detail = check_rss(rss([item(ago=None)]), NOW)
    assert status == "FAIL"
    assert "0건" in detail


def test_rss_euc_kr_is_decoded():
    status, detail = check_rss(rss([item(title="개인정보 유출")], encoding="euc-kr"), NOW)
    assert status == "OK"
    assert "개인정보 유출" in detail


def test_html_page_is_fail():
    status, _ = check_rss(b"<html><body>Not a feed</body></html>", NOW)
    assert status == "FAIL"


def kev(**overrides):
    v = {
        "cveID": "CVE-2026-0001",
        "vendorProject": "Vendor",
        "product": "Product",
        "vulnerabilityName": "Example RCE",
        "dateAdded": "2026-11-12",
        "dueDate": "2026-12-03",
    }
    v.update(overrides)
    return json.dumps({"vulnerabilities": [v]}).encode()


def test_kev_valid_is_ok():
    status, detail = check_kev(kev(), NOW)
    assert status == "OK"
    assert "최근 7일 추가 1건" in detail


def test_kev_missing_field_is_fail():
    data = json.loads(kev())
    del data["vulnerabilities"][0]["dueDate"]
    status, detail = check_kev(json.dumps(data).encode(), NOW)
    assert status == "FAIL"
    assert "dueDate" in detail
