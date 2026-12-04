"""공통 스키마 변환, URL 정규화, 중복 제거, 신규 선별."""
import hashlib
import html
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PREFIXES = ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid")
CVE_RE = re.compile(r"CVE-\d{4}-\d{4,}", re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")
KISA_DESC = re.compile(r"□\s*설명\s*(.*?)\s*(?:□|$)")           # KISA 공지의 '설명' 부분
KISA_BULLET = re.compile(r"(?:^|\s+)o\s+")                      # KISA 공지의 'o ' 글머리
KISA_REF = re.compile(r"\s*\\?\[\d+\\?\]")                       # KISA 참고 번호: [1], \[17\]
SENTENCE_GLUE = re.compile(r"([다요]\.)(?=[^\s\d.,\"'”’)\]])")   # 보안뉴스: "유출됐다.새빛…"
FEED_FOOTER = re.compile(r"\s*The post .+? appeared first on .+$")  # SecurityWeek 꼬리말

LOOKBACK = 3 * 24 * 3600  # 이 기간 안에 발행된 기사만 신규 후보 (실행이 며칠 빠져도 따라잡음)
KEEP = 30 * 24 * 3600     # seen.json에 ID를 보관하는 기간


def normalize_url(url):
    """추적 파라미터와 #조각을 지우고, 호스트 소문자·쿼리 정렬로 같은 기사를 같은 URL로 만든다."""
    p = urlsplit(url.strip())
    query = sorted(
        (k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not k.lower().startswith(TRACKING_PREFIXES)
    )
    path = p.path.rstrip("/") or "/"
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), path, urlencode(query), ""))


def clean_text(text):
    """HTML 태그·엔티티를 걷어내고 공백을 하나로 줄인다."""
    return " ".join(html.unescape(TAG_RE.sub(" ", text)).split())


def tidy_summary(text):
    """피드별 요약문 버릇을 정리한다."""
    m = KISA_DESC.search(text)
    if m:
        text = KISA_BULLET.sub(" · ", KISA_REF.sub("", m.group(1))).strip(" ·")
    text = FEED_FOOTER.sub("", text)
    return SENTENCE_GLUE.sub(r"\1 ", text).strip()


def make_item(source, title, url, published, summary):
    """공통 스키마 항목. published는 UTC epoch 초."""
    url = normalize_url(url)
    title = clean_text(title)
    raw = clean_text(summary)
    return {
        "id": hashlib.sha256(url.encode()).hexdigest()[:16],
        "source": source,
        "title": title,
        "url": url,
        "published": published,
        "summary": tidy_summary(raw),
        "cves": sorted({c.upper() for c in CVE_RE.findall(f"{title} {raw}")}),  # CVE는 원문 전체에서
    }


def dedupe(items):
    """같은 URL(=같은 id)은 처음 나온 것 하나만 남긴다."""
    seen, out = set(), []
    for it in items:
        if it["id"] not in seen:
            seen.add(it["id"])
            out.append(it)
    return out


def select_new(items, seen, now):
    """아직 보내지 않았고 최근 LOOKBACK 안에 발행된 항목만 고른다. seen = {id: 기록 시각}."""
    return [it for it in items if it["id"] not in seen and it["published"] >= now - LOOKBACK]


def update_seen(seen, items, now):
    """오래된 기록은 지우고 이번 항목을 추가한 새 seen을 돌려준다."""
    kept = {k: t for k, t in seen.items() if now - t <= KEEP}
    kept.update({it["id"]: int(now) for it in items})
    return kept
