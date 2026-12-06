# 백엔드

Django 5.2 + DRF. 학습은 관리 명령으로 돌려 결과를 DB와 Chroma에 저장하고, API는 저장된 결과만 읽습니다.

## 구조

```
backend/
├─ config/            설정 (.env 읽기, SQLite · Chroma · 모델 경로, LLM 설정)
├─ ads/
│  ├─ models.py       광고 · 성과 · 학습 결과 테이블과 선택지 상수
│  ├─ synth.py        가상 데이터 생성
│  ├─ pipeline/
│  │  ├─ stats.py     검정 방법 선택, 효과 크기, 변수 선택
│  │  ├─ clustering.py 조합 라벨, GMM 군집
│  │  ├─ modeling.py  군집별 CatBoost, 조건별 예측
│  │  ├─ reports.py   분석 문서 (Q&A 근거)
│  │  └─ run.py       학습 전체 실행
│  ├─ recommend.py    군집 찾기, 점수, 예산 배분
│  └─ management/commands/  generate_data · train · index · bootstrap
├─ rag/
│  ├─ text.py         광고명 수식어 제거
│  ├─ embedder.py     e5 임베딩 (query · passage 접두어)
│  ├─ store.py        Chroma 색인 · 검색
│  ├─ guide.py        산업군 기준 문구
│  ├─ classifier.py   산업군 분류
│  ├─ qa.py           분석 Q&A
│  ├─ indexing.py     색인 만들기, 분류 평가
│  └─ llm.py          OpenAI 호환 LLM 호출 (실패하면 None)
├─ api/               DRF 뷰, 요청 검증, 오류 형식
└─ tests/
```

## 데이터

| 테이블 | 내용 |
| --- | --- |
| `Ad` | 광고명, 산업군, 광고 형태, OS, 재참여 · 한도 유형, 시작 분기 · 시간, 학습/평가 구분 |
| `Report` | 광고 × 매체 × 날짜별 클릭 · 전환 · 광고비와 CVR · EFF · ATS |
| `HypothesisTest` | 변수 × 지표별 검정 방법, p값, 효과 크기 |
| `MasterLabel` | 조합 라벨, 평균 성과, 소속 군집 |
| `ClusterProfile` · `ClusterModel` | 군집 특징, 군집별 모델 RMSE와 기준선 |
| `Prediction` | 군집 × 광고 형태 × 매체 × 시작 시간별 예측값 |
| `ReportDoc` · `ClassifierEval` | 분석 문서, 분류 평가 결과 |

지표 정의: CVR = 전환 / 클릭, EFF = 전환 / 광고비 × 1000, ATS = 실제 전환 / 목표 전환.

**가상 데이터** — 산업군 · OS · 시작 분기는 세 지표 모두에, 한도 유형은 ATS에만, 재참여 유형은 아주 작게 영향을 주도록 만들었습니다. 광고명에는 "[정답입력]", "맞추기" 같은 수식어와 헷갈리는 사례(게임용PC, 보드게임카페 등)를 섞었고, 평가용 광고는 학습용에 없는 아이템 이름만 씁니다.

## 학습

**1. 가설 검정** (`stats.py`)

| 조건 | 방법 | 효과 크기 |
| --- | --- | --- |
| 그룹 중 하나라도 왜도 절댓값 ≥ 2 | Kruskal-Wallis | ε² |
| Levene p < 0.05 (등분산 아님) | Welch ANOVA | ω² |
| 그 외 | ANOVA | η² |

효과 크기는 0.01 / 0.06 / 0.14로 매우 작음 · 작음 · 중간 · 큼을 나눕니다. 세 지표 모두에서 p < 0.05이고 매우 작음이 아닌 변수만 남깁니다.

**2. 군집** (`clustering.py`) — 남은 변수의 값 조합마다 라벨을 붙이고, 30행 이상인 라벨의 평균 성과를 log1p · 표준화한 뒤 GMM 2~6개 중 BIC가 가장 작은 수를 고릅니다. 군집 번호는 평균 CVR 오름차순입니다.

**3. 예측 모델** (`modeling.py`) — 군집 × 지표마다 CatBoost(깊이 4 · 6 중 검증 RMSE가 낮은 쪽, early stopping)를 학습하고 평균값 예측 RMSE를 기준선으로 남깁니다. 군집 안에 실제로 있었던 조합에 대해서만 예측값을 저장합니다.

**4. 분석 문서** (`reports.py`) — 데이터 개요, 변수별 검정, 라벨 · 군집 수, 군집별 특징, 군집별 모델 성능과 지표별 유리한 형태 · 시간, 점수 방식, 분류 평가. 문서 하나가 한 주제만 다뤄 검색이 정확히 걸리게 했습니다.

학습 결과는 한 트랜잭션으로 교체합니다.

## 추천 (`recommend.py`)

1. 검정을 통과한 변수만으로 조합 라벨을 찾아 군집을 정합니다.
2. 그 조합이 군집에 없으면(데이터 부족) 효과 크기가 작은 변수부터 빼면서 맞는 라벨들을 찾고, 행 수로 가중 투표해 군집을 정합니다.
3. 군집의 조건별 예측값을 지표마다 0~100으로 맞추고 목표별 가중치(목표 지표 0.5, 나머지 0.25씩)로 합산합니다.
4. Top 3는 점수 비율대로 예산을 나눕니다(천 원 단위).

## RAG

**산업군 분류** (`classifier.py`)

- 색인: 학습용 광고명(수식어를 지운 이름이 같으면 하나만)과 산업군 기준 문구
- 분류: 수식어 제거 → 이웃 8개 → 유사도 가중 투표
- 득표율 0.75 미만이고 LLM이 있으면 이웃 사례와 기준을 함께 주고 다시 판단
- 응답에 정리한 이름, 득표율, 산업군별 득표, 근거 이웃을 함께 반환

| 색인 방식 | 정확도 (평가용 342건) |
| --- | --- |
| 광고명 전부 | 52.6% |
| 이름 중복 제거 | 68.1% |
| 중복 제거 + 기준 문구 | 80.4% |

**분석 Q&A** (`qa.py`)

- 질문과 가까운 문서 4개 중 유사도 0.82 이상이고 최상위와 0.04 이내인 문서만 근거로 사용
- LLM이 있으면 근거 문서만으로 답하고 `[doc_id]`로 출처 표시, 인용한 문서만 출처로 반환
- LLM이 없거나 실패하면 근거 문서를 그대로 반환, 근거가 없으면 답하지 않음

**평가** (`indexing.py`) — 평가용 광고로 검색 투표를 항상 재고, LLM 키가 있으면 검색 + LLM(전체)과 LLM 단독(200건)도 잽니다. 정확도, macro F1, 산업군별 F1, 오분류 사례를 저장합니다.

## API

| 메서드 | 경로 | 요청 | 응답 |
| --- | --- | --- | --- |
| GET | `/api/meta` | | 선택지, 검정 통과 변수, 준비 상태, LLM 여부 |
| POST | `/api/recommend` | `industry, os_type, start_quarter, rejoin_type, limit_type, goal, budget` | 군집, 안내 문구, Top 3(비중 · 예산), Top 10 |
| POST | `/api/classify` | `name, use_llm` | 산업군, 방법, 득표율, 근거 이웃 |
| POST | `/api/ask` | `question, context` | 답, 방법(llm · retrieval · none), 출처 |
| GET | `/api/insights` | | 검정, 군집, 모델, 라벨 수, 분류 평가, 문서 목록 |

오류는 `{"error": {"code", "message"}}` 형식입니다. 학습 결과가 없으면 503 `NOT_READY`로 `bootstrap` 실행을 안내합니다.

## 테스트

```bash
python -m pytest
```

글자 2-gram 해시로 만든 가짜 임베딩과 임시 Chroma 폴더로 실행해 모델을 내려받지 않습니다. 세션 시작에 작은 가상 데이터(광고 500건)로 학습 · 색인을 한 번 돌리고 그 결과로 검사합니다.

| 파일 | 내용 |
| --- | --- |
| `test_text_and_stats.py` | 광고명 정리, 검정 방법 선택, 효과 크기 구분, Welch ANOVA를 statsmodels와 비교 |
| `test_pipeline.py` | 변수 선택 결과, 군집 · 모델 · 예측 생성, 분석 문서 주제 |
| `test_recommend.py` | 목표별 가중치, Top 3 예산 합계, 데이터 부족 조합 대체 |
| `test_rag_and_api.py` | 분류 근거, LLM 없는 평가, 색인 중복 · 평가용 누수 없음, API 응답과 오류 형식 |
