# 로또 주간 추천

무작위로 번호를 뽑되 많은 사람이 고르는 패턴을 걸러, 당첨됐을 때 당첨금을 나눠 가질 가능성을 줄이는 로또 6/45 추천 도구입니다. 당첨 확률 자체는 어떤 조합이든 같습니다.

## 실행

```bash
cd app && python3 -m http.server 8000
```

브라우저에서 http://localhost:8000 을 엽니다(ES 모듈이라 파일을 직접 열면 동작하지 않습니다).

## 매주 데이터 갱신

```bash
python3 scripts/fetch_draws.py && python3 analysis/history_analysis.py && python3 scripts/build_app_data.py && node app/validate.mjs
```

## 구성

| 경로 | 내용 |
|---|---|
| `app/index.html` | 추천 화면 (번호 뽑기, 용지 표시, 내 번호 검사, 저장·결과 확인) |
| `app/picker.js` | 번호 생성과 인기 패턴 필터 |
| `app/validate.mjs` | 단위 테스트와 과거 회차 검증 (결과는 `app/validation.js`) |
| `scripts/fetch_draws.py` | 동행복권 역대 당첨번호 받기 |
| `analysis/` | 역대 데이터·시험운용 분석 |
| `docs/` | 분석 리포트 |
