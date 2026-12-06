/** API 호출. 서버 오류 형식 { error: { code, message } }을 ApiError로 바꾼다. */
export class ApiError extends Error {
  constructor(code, message, status) {
    super(message)
    this.code = code
    this.status = status
  }
}

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`/api${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...options,
    })
  } catch {
    throw new ApiError('NETWORK', '서버에 연결하지 못했어요. 백엔드가 실행 중인지 확인해 주세요.', 0)
  }
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = body.error ?? {}
    const message = typeof err.message === 'string' ? err.message : '입력 값을 확인해 주세요.'
    throw new ApiError(err.code ?? 'ERROR', message, res.status)
  }
  return body
}

const post = (path, data) => request(path, { method: 'POST', body: JSON.stringify(data) })

export const api = {
  meta: () => request('/meta'),
  insights: () => request('/insights'),
  recommend: (data) => post('/recommend', data),
  plan: (message) => post('/plan', { message }),
  classify: (name, useLlm = true) => post('/classify', { name, use_llm: useLlm }),
  ask: (question, context = '') => post('/ask', { question, context }),
}
