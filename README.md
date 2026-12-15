# Security Briefing

국내외 보안 소식을 모아 중요한 것만 골라 텔레그램으로 보내 주는 자동 브리핑 봇입니다.

2026년 12월 15일 실행 결과:

```text
수집 2001건 → 중복 제거 2001건 → 신규 57건 → 선별 10건
```

## 왜 만들었나요

매일 보안 뉴스를 편하게 확인하고 싶어서 만들었습니다. 여러 사이트를 하나씩 찾아보는 대신, 중요한 소식만 텔레그램으로 받아 봅니다.

## 어떻게 동작하나요

```mermaid
flowchart LR
  A[피드 8개 수집] --> B[정규화·중복 제거]
  B --> C[새 기사 선별]
  C --> D[점수 계산·분류]
  D --> E[텔레그램 전송]
  E --> F[보낸 기사 기록]
```

1. **수집**: 보안뉴스, KISA 보호나라, The Hacker News, BleepingComputer, SecurityWeek, Dark Reading의 RSS와 CISA KEV(실제 악용이 확인된 취약점 목록)를 읽습니다.
2. **정리**: 추적용 파라미터를 지워 같은 기사를 한 번만 남기고, 같은 CVE를 다룬 기사는 하나로 묶습니다.
3. **선별**: 악용 여부, 관심 주제(웹 취약점, 랜섬웨어, 개인정보 유출, 정책·규제), 보도한 매체 수로 점수를 매깁니다. 홍보성 기사는 감점합니다.
4. **전송**: `긴급`, `주요`, `국내`로 나눠 보냅니다.

GitHub Actions에서 하루 한 번 실행되며, 실패하면 텔레그램으로 알립니다.

## 보안을 위해 신경 쓴 점

- 봇 토큰과 채팅 ID는 코드에 넣지 않고 GitHub Actions Secrets로 전달합니다.
- 연결 오류 메시지에 토큰이 든 URL이 섞이지 않도록 오류 종류만 남깁니다.
- 외부에서 가져온 제목과 요약은 HTML 이스케이프하고, 링크는 `http`와 `https`만 허용합니다.

모두 [`briefing/deliver.py`](briefing/deliver.py)에 있고, 토큰 노출과 이스케이프 처리는 테스트로도 확인합니다.

## 실행 방법

Python 3.12 기준입니다.

```bash
pip install -r requirements.txt
python main.py
```

환경 변수 `TELEGRAM_BOT_TOKEN`과 `TELEGRAM_CHAT_ID`가 없으면 전송하지 않고 선별 결과만 출력합니다.

```bash
pip install pytest
python -m pytest -q tests   # 테스트
python verify_feeds.py      # 피드 상태 확인
```

## 구조

| 파일 | 역할 |
| :-- | :-- |
| `main.py` | 전체 과정 실행 |
| `sources.yaml` | 피드 목록과 가중치 |
| `briefing/collect.py` | 피드 수집 |
| `briefing/normalize.py` | 정규화, 중복 제거, 새 기사 선별 |
| `briefing/rank.py` | 점수 계산과 분류 |
| `briefing/deliver.py` | 메시지 작성과 전송 |
| `state/seen.json` | 보낸 기사 ID 기록 |

## 한계

- 키워드 규칙으로 점수를 매기므로 문맥을 잘못 판단할 수 있습니다.
- GitHub Actions 예약 실행은 설정한 시각보다 많이 늦어질 수 있습니다.

## 만든 과정

코드는 Claude Code로 작성했고, 저는 다음을 맡았습니다.

- 뉴스를 가져올 사이트 선정
- 기사 중요도 기준 결정
- 실행 결과를 검토하고 수정 요청
