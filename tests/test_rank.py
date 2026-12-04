import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from briefing.normalize import make_item  # noqa: E402
from briefing.rank import select  # noqa: E402

NOW = 1_795_000_000
SOURCES = [
    {"name": "보안뉴스", "lang": "ko"},
    {"name": "KISA", "lang": "ko", "weight": 5, "section": "국내"},
    {"name": "THN", "lang": "en"},
    {"name": "BC", "lang": "en"},
    {"name": "KEV", "lang": "en", "weight": 10, "section": "긴급"},
]


def it(source, title, summary="", n=[0]):
    n[0] += 1
    return make_item(source, title, f"https://example.com/{n[0]}", NOW - n[0], summary)


def all_groups(r):
    return [g for gs in r["sections"].values() for g in gs]


def test_kev_always_urgent_even_with_many_others():  # Phase 3 검증 기준
    items = [it("THN", f"Ransomware zero-day breach {i}") for i in range(20)]
    items += [it("KEV", "CVE-2026-0001 Example RCE"), it("KEV", "CVE-2026-0002 Example Bypass")]
    r = select(items, SOURCES)
    assert len(r["sections"]["긴급"]) == 2
    assert len(r["sections"]["주요"]) == 6  # 구역 한도


def test_kisa_notices_capped_so_main_news_keeps_room():
    items = [it("KISA", f"제품{i} 보안 업데이트 권고") for i in range(7)]
    items.append(it("BC", "Hackers now exploiting critical Veeam flaws"))
    r = select(items, SOURCES)
    assert len(r["sections"]["국내"]) == 4
    assert [g["item"]["source"] for g in r["sections"]["주요"]] == ["BC"]
    assert len(r["more"]) == 3


def test_same_input_same_result():  # Phase 3 검증 기준
    items = [it("THN", "RCE exploited in the wild"), it("보안뉴스", "개인정보 유출 사고"),
             it("KISA", "Apple 제품 보안 업데이트 권고"), it("KEV", "CVE-2026-0003 Flaw")]
    assert select(items, SOURCES) == select(items, SOURCES)


def test_same_cve_from_several_sources_grouped_under_kev():
    items = [it("THN", "Hackers exploit CVE-2026-0005"), it("KISA", "CISA Exploit 정보공유 CVE-2026-0005"),
             it("KEV", "CVE-2026-0005 Acronis Flaw")]
    r = select(items, SOURCES)
    [g] = all_groups(r)
    assert g["item"]["source"] == "KEV" and g["others"] == 2 and g["section"] == "긴급"


def test_roundup_notice_does_not_merge_separate_kev_entries():
    items = [it("KISA", "Exploit 정보공유 CVE-2026-0010 CVE-2026-0011"),
             it("KEV", "CVE-2026-0010 Flaw A"), it("KEV", "CVE-2026-0011 Flaw B")]
    r = select(items, SOURCES)
    assert len(r["sections"]["긴급"]) == 2


def test_kisa_and_korean_policy_go_domestic_but_foreign_policy_stays_main():
    items = [it("KISA", "Django 제품 보안 업데이트 권고"), it("보안뉴스", "개인정보보호법 개정안 국회 통과"),
             it("BC", "UK announces ransomware payment ban")]
    r = select(items, SOURCES)
    domestic = {g["item"]["title"] for g in r["sections"]["국내"]}
    assert domestic == {"Django 제품 보안 업데이트 권고", "개인정보보호법 개정안 국회 통과"}


def test_promo_excluded_everywhere():
    items = [it("보안뉴스", "한국공항보안, 김장김치 255박스 기탁"), it("THN", "Ransomware hits hospital")]
    r = select(items, SOURCES)
    titles = {g["item"]["title"] for g in all_groups(r)} | {i["title"] for i in r["more"]}
    assert "한국공항보안, 김장김치 255박스 기탁" not in titles


def test_low_score_goes_to_more_and_overflow_counted():
    items = [it("THN", f"Plain news {i}") for i in range(15)]  # 0점: 본문 제외
    r = select(items, SOURCES)
    assert r["selected"] == 0
    assert len(r["more"]) == 10 and r["hidden"] == 5


def test_english_keyword_needs_word_boundary():
    r = select([it("THN", "Bangladesh bank outage")], SOURCES)  # 'ban' 아님
    assert r["selected"] == 0
