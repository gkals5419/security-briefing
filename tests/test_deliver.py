import sys
import traceback
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from briefing import deliver as d  # noqa: E402

NOW = 1_795_000_000
TOKEN = "123456:SECRET-TOKEN"


def item(title="랜섬웨어 경고", url="https://example.com/a", source="테스트"):
    return {"title": title, "url": url, "source": source}


def test_html_in_title_is_escaped():  # Phase 2 검증 기준
    line = d.format_item(item(title="<b>&</b> 태그가 든 제목"))
    assert "&lt;b&gt;&amp;&lt;/b&gt; 태그가 든 제목" in line
    assert "<b>" not in line


def test_non_http_url_is_not_linked():
    line = d.format_item(item(url="javascript:alert(1)"))
    assert "<a " not in line
    assert "javascript" not in line


def test_quote_in_url_cannot_break_href():
    line = d.format_item(item(url='https://example.com/a"onclick="x'))
    assert 'href="https://example.com/a&quot;onclick=&quot;x"' in line


def test_long_list_split_in_order_under_limit():  # Phase 2 검증 기준 (5,000자 이상)
    lines = [f"줄 {i:03d} " + "가" * 90 for i in range(60)]  # 약 5,800자
    assert len("\n".join(lines)) > 5000
    messages = d.split_lines(lines, limit=4000)
    assert len(messages) == 2
    assert all(len(m) <= 4000 for m in messages)
    assert "\n".join(messages) == "\n".join(lines)  # 순서·내용 그대로


def test_empty_briefing_says_nothing_new():
    [msg] = d.build_messages([], [], NOW)
    assert "신규 0건" in msg
    assert "특이사항 없음" in msg


def test_failed_sources_listed():
    [msg] = d.build_messages([item()], [("보안뉴스", "Timeout")], NOW)
    assert "수집 실패: 보안뉴스" in msg


def test_connection_error_does_not_leak_token(monkeypatch):
    def boom(url, **kwargs):
        raise requests.ConnectionError(f"failed: {url}")

    monkeypatch.setattr(d.requests, "post", boom)
    monkeypatch.setattr(d.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError) as e:
        d.send(["안녕"], TOKEN, "1")
    printed = "".join(traceback.format_exception(e.value))  # 워크플로 로그에 찍힐 모습
    assert TOKEN not in printed


def test_retry_then_success(monkeypatch):
    calls = []

    class Resp:
        def __init__(self, ok):
            self.ok, self.status_code, self.text = ok, 200 if ok else 500, ""

    def flaky(url, **kwargs):
        calls.append(kwargs["json"]["text"])
        return Resp(len(calls) >= 2)

    monkeypatch.setattr(d.requests, "post", flaky)
    monkeypatch.setattr(d.time, "sleep", lambda s: None)
    d.send(["첫 메시지"], TOKEN, "1")
    assert calls == ["첫 메시지", "첫 메시지"]
