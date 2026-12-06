export const LABEL = {
  name: '광고명', industry: '산업군', os_type: 'OS', start_quarter: '시작 분기', rejoin_type: '재참여 유형',
  limit_type: '한도 유형', start_time: '시작 시간', shape: '광고 형태', mda: '매체',
  cvr: 'CVR', eff: 'EFF', ats: 'ATS',
}
export const TIME_KO = { 'EARLY MORNING': '새벽', MORNING: '오전', AFTERNOON: '오후', EVENING: '저녁' }
export const METHOD_KO = { knn: '검색 투표', llm_rag: '검색 + LLM', llm_zero: 'LLM 단독', llm: 'LLM 답변', retrieval: '문서 검색', none: '근거 없음' }
export const PRED_KO = {
  mean: '전체 평균', table: '형태 × 매체 평균표', glm: '로지스틱 회귀', glm_nb: '회귀 + 비슷한 광고', catboost: 'CatBoost',
}
export const POLICY_KO = { uniform: '균등 배분', fixed: '예측 상위 3개 고정', explore: '3일 탐색 후 고정', thompson: 'Thompson sampling' }
export const SUBSET_KO = { all: '신규 전체', seen: '재집행', unseen: '신상품' }

export const pct = (v, d = 1) => `${(v * 100).toFixed(d)}%`
export const num = (v, d = 2) => Number(v).toFixed(d)
export const won = (v) => `${Math.round(v).toLocaleString('ko-KR')}원`
export const pval = (p) => (p < 0.001 ? 'p<0.001' : `p=${p.toFixed(3)}`)
