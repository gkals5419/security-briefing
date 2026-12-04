import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from briefing.normalize import (  # noqa: E402
    KEEP, LOOKBACK, clean_text, dedupe, make_item, normalize_url, select_new, tidy_summary, update_seen,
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


def test_boannews_glued_sentences_split():
    assert tidy_summary("3건이 유출됐다.새빛회계법인은 밝혔다.") == "3건이 유출됐다. 새빛회계법인은 밝혔다."
    assert tidy_summary("버전 3.5.1로 올렸다.") == "버전 3.5.1로 올렸다."  # 숫자는 건드리지 않음


def test_kisa_notice_keeps_only_description():
    text = ("□ 개요 o TeamViewer社는 보안 업데이트 발표 [1] o 최신 버전으로 업데이트 권고 "
            "□ 설명 o Full Client의 Out-of-bounds Write 취약점(CVE-2026-125688) [1][2] o 원격 코드 실행 가능 \\[17\\] "
            "□ 영향을 받는 버전 o 15.70 이전")
    assert tidy_summary(text) == "Full Client의 Out-of-bounds Write 취약점(CVE-2026-125688) · 원격 코드 실행 가능"


def test_kisa_cves_kept_from_whole_notice():
    it = make_item("KISA", "제목", "https://example.com/k", NOW, "□ 개요 o CVE-2026-12345 □ 설명 o 내용")
    assert it["cves"] == ["CVE-2026-12345"] and it["summary"] == "내용"


def test_securityweek_footer_removed():
    text = "Experts commented on PQC. The post Industry Reactions appeared first on SecurityWeek."
    assert tidy_summary(text) == "Experts commented on PQC."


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
