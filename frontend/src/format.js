export const LABEL = {
  industry: '산업군', os_type: 'OS', start_quarter: '시작 분기', rejoin_type: '재참여 유형', limit_type: '한도 유형',
  cvr: 'CVR', eff: 'EFF', ats: 'ATS', shape: '광고 형태', mda: '매체', start_time: '시작 시간',
}
export const TIME_KO = { 'EARLY MORNING': '새벽', MORNING: '오전', AFTERNOON: '오후', EVENING: '저녁' }
export const METHOD_KO = { knn: '검색 투표', llm_rag: '검색 + LLM', llm_zero: 'LLM 단독', llm: 'LLM 답변', retrieval: '문서 검색', none: '근거 없음' }

export const pct = (v, d = 1) => `${(v * 100).toFixed(d)}%`
export const num = (v, d = 2) => Number(v).toFixed(d)
export const won = (v) => `${Math.round(v).toLocaleString('ko-KR')}원`
export const pval = (p) => (p < 0.001 ? 'p<0.001' : `p=${p.toFixed(3)}`)
