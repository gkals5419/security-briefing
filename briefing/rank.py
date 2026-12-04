"""규칙 점수로 기사를 고르고 긴급·주요·국내 구역으로 나눈다 (기획안 '3단계 점수 규칙')."""
import re

QUOTA = {"주요": 6, "국내": 4}  # 구역별 본문 최대 묶음 수 (긴급은 전부 포함)
MORE = 10                      # [더 보기]에 싣는 최대 건수


def _kw(*words):
    """영문은 단어 경계로, 한글은 부분 일치로 찾는 정규식."""
    parts = [rf"\b{re.escape(w)}\b" if w.isascii() else re.escape(w) for w in words]
    return re.compile("|".join(parts), re.IGNORECASE)


EXPLOITED = _kw("zero-day", "0-day", "zero day", "exploit", "exploited", "exploiting", "in the wild",
                "under active attack", "제로데이", "악용")
INTEREST = {  # 4개 그룹 동일 가중치
    "웹 취약점": _kw("XSS", "cross-site scripting", "SQL injection", "SQLi", "RCE", "code execution",
                   "command injection", "path traversal", "authentication bypass", "auth bypass",
                   "원격 코드 실행", "인증 우회"),
    "랜섬웨어": _kw("ransomware", "extortion", "랜섬웨어"),
    "개인정보 유출": _kw("data breach", "breach", "leak", "leaked", "유출"),
    "정책·규제": _kw("regulation", "legislation", "mandate", "ban", "개인정보보호법", "정보통신망법",
                  "ISMS-P", "과징금", "규제", "법안", "개정안", "의무화", "공시"),
}
PROMO = _kw("announces", "partnership", "webinar", "출시", "선정", "컨퍼런스", "세미나", "협약", "MOU",
            "수상", "쾌거", "기탁", "성료")


def group_by_cve(items, weight):
    """CVE를 공유하는 기사를 한 묶음으로 모은다.

    가중치 높은 소스(KEV 등)부터 묶음을 만들고, 묶음의 CVE 집합은 처음 기사 것으로 고정한다.
    CVE를 여러 개 담은 모음 공지가 서로 다른 KEV 항목을 하나로 뭉치지 않게 하기 위해서다.
    """
    groups = []
    for it in sorted(items, key=lambda it: weight(it), reverse=True):  # 안정 정렬: 같은 가중치는 원래 순서
        cves = set(it["cves"])
        match = next((g for g in groups if cves & g["cves"]), None) if cves else None
        if match:
            match["items"].append(it)
        else:
            groups.append({"items": [it], "cves": cves})
    return groups


def score_group(group, srcs):
    rep = group["items"][0]  # 가중치가 가장 높은 소스의 기사가 대표
    text = f"{rep['title']} {rep['summary']}"
    sources = {it["source"] for it in group["items"]}
    src = srcs.get(rep["source"], {})

    score = src.get("weight", 0)
    score += 3 if EXPLOITED.search(text) else 0
    score += min(4, 2 * sum(1 for p in INTEREST.values() if p.search(text)))
    score += min(3, len(sources) - 1)
    score -= 3 if PROMO.search(rep["title"]) else 0

    if any(srcs.get(s, {}).get("section") == "긴급" for s in sources):
        section = "긴급"
    elif src.get("section") == "국내" or (src.get("lang") == "ko" and INTEREST["정책·규제"].search(text)):
        section = "국내"  # 해외 정책 기사(예: 영국 랜섬웨어 지급 금지)는 [주요]에 남긴다
    else:
        section = "주요"
    return {"item": rep, "others": len(sources) - 1, "score": score, "section": section}


def select(items, sources, quota=QUOTA, more=MORE):
    srcs = {s["name"]: s for s in sources}
    weight = lambda it: srcs.get(it["source"], {}).get("weight", 0)  # noqa: E731
    groups = [score_group(g, srcs) for g in group_by_cve(items, weight)]
    groups.sort(key=lambda g: (g["score"], g["item"]["published"]), reverse=True)

    body = [g for g in groups if g["section"] == "긴급"]
    for name, limit in quota.items():
        body += [g for g in groups if g["section"] == name and g["score"] > 0][:limit]
    leftover = [g["item"] for g in groups if g not in body and g["score"] >= 0]

    return {
        "sections": {name: [g for g in body if g["section"] == name] for name in ("긴급", "주요", "국내")},
        "more": leftover[:more],
        "hidden": max(0, len(leftover) - more),
        "total": len(items),
        "selected": len(body),
    }
