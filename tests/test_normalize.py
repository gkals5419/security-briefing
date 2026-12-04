import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from briefing.normalize import (  # noqa: E402
    KEEP, LOOKBACK, clean_text, dedupe, make_item, normalize_url, select_new, update_seen,
)

NOW = 1_795_000_000  # 고정 시각 (2026-11)


def item(url="https://example.com/a", published=NOW - 3600, title="제목", summary=""):
    return make_item("테스트", title, url, published, summary)


def test_tracking_params_and_fragment_removed():
    url = "https://Example.com/news/a/?utm_source=x&id=3&fbclid=y#top"
    assert normalize_url(url) == "https://example.com/news/a?id=3"


def test_article_query_kept():
    url = "https://www.boannews.com/news/articleView.html?idxno=147774"
    assert normalize_url(url) == url


def test_urls_differing_only_by_tracking_merge_into_one():  # Phase 1 검증 기준
    a = item("https://thehackernews.com/2026/12/x.html")
    b = item("https://thehackernews.com/2026/12/x.html?utm_source=feedburner&utm_medium=feed")
    assert a["id"] == b["id"]
    assert len(dedupe([a, b])) == 1


def test_cves_extracted_uppercase_unique():
    it = item(title="cve-2026-1234 패치", summary="CVE-2026-1234, CVE-2025-99999 악용")
    assert it["cves"] == ["CVE-2025-99999", "CVE-2026-1234"]


def test_clean_text_strips_tags_and_entities():
    assert clean_text("<p>랜섬웨어&nbsp;<b>경고</b></p>\n") == "랜섬웨어 경고"


def test_second_run_finds_nothing_new():  # Phase 1 검증 기준
    items = [item("https://example.com/1"), item("https://example.com/2")]
    first = select_new(items, {}, NOW)
    seen = update_seen({}, first, NOW)
    assert len(first) == 2
    assert select_new(items, seen, NOW + 60) == []


def test_items_older_than_lookback_skipped():
    assert select_new([item(published=NOW - LOOKBACK - 1)], {}, NOW) == []


def test_old_seen_records_pruned():
    seen = {"old": NOW - KEEP - 1, "recent": NOW - 10}
    assert set(update_seen(seen, [], NOW)) == {"recent"}
