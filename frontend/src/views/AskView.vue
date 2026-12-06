<script setup>
/** 분석 결과 Q&A. 답과 함께 근거 문서를 보여 준다. 추천 화면에서 질문을 넘겨받을 수 있다. */
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client.js'
import { METHOD_KO } from '../format.js'

const route = useRoute()
const suggestions = ['비슷한 광고 보정은 신상품에도 도움이 돼요?', '예산은 어떻게 나누는 게 제일 좋아요?', '80% 범위는 믿을 만해요?', '산업군 분류 정확도는 얼마예요?']
const question = ref('')
const history = ref([])
const loading = ref(false)

async function send(text = question.value) {
  const q = text.trim()
  if (!q || loading.value) return
  question.value = ''
  loading.value = true
  const item = { q, res: null, error: '' }
  history.value.unshift(item)
  try {
    item.res = await api.ask(q)
  } catch (e) {
    item.error = e.message
  } finally {
    loading.value = false
    history.value = [...history.value]
  }
}

onMounted(() => {
  if (route.query.q) send(String(route.query.q))
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <p class="eyebrow">분석 Q&amp;A</p>
      <h1>분석 결과, 물어보세요</h1>
      <p>예측 방법 비교 · 범위 검증 · 예산 배분 · 가설 검정 · 분류 평가 문서에서 질문과 가까운 문서를 찾아, 그 문서만 보고 답해요. 근거가 없으면 지어내지 않아요.</p>
    </header>

    <form class="card" @submit.prevent="send()">
      <div class="row">
        <input v-model="question" type="text" maxlength="500" placeholder="예: OS가 성과에 영향을 줘요?" />
        <button class="btn" :disabled="loading || !question.trim()">{{ loading ? '찾는 중…' : '물어보기' }}</button>
      </div>
      <div class="row" style="margin-top: 12px">
        <button v-for="s in suggestions" :key="s" type="button" class="chip" @click="send(s)">{{ s }}</button>
      </div>
    </form>

    <div class="thread">
      <article v-for="(h, i) in history" :key="history.length - i" class="qa">
        <p class="bubble bubble--me">{{ h.q }}</p>
        <p v-if="h.error" class="error">{{ h.error }}</p>
        <p v-else-if="!h.res" class="bubble muted">찾는 중…</p>
        <div v-else class="bubble bubble--bot">
          <p class="answer">{{ h.res.answer }}</p>
          <p class="meta small">
            <span class="chip" :class="{ accent: h.res.method === 'llm', warn: h.res.method === 'none' }">{{ METHOD_KO[h.res.method] }}</span>
            <span v-if="h.res.sources.length" class="muted">근거 문서 {{ h.res.sources.length }}개</span>
          </p>
          <div v-if="h.res.sources.length" class="sources">
            <details v-for="s in h.res.sources" :key="s.doc_id" :open="h.res.method === 'retrieval'">
              <summary>{{ s.title }} <span class="muted small">유사도 {{ s.similarity.toFixed(3) }}</span></summary>
              <p class="small muted">{{ s.excerpt }}</p>
            </details>
          </div>
        </div>
      </article>
    </div>
  </div>
</template>

<style scoped>
.row { display: flex; gap: var(--space-2); align-items: center; flex-wrap: wrap; }
.row input[type="text"] { flex: 1; }
.thread { display: grid; gap: var(--space-6); margin-top: var(--space-8); }
.qa { display: grid; gap: var(--space-3); }
.bubble { max-width: 760px; padding: var(--space-4) var(--space-5); border-radius: 14px; line-height: 1.7; }
.bubble--me { justify-self: end; background: var(--surface-muted); font-weight: var(--fw-medium); border-bottom-right-radius: var(--radius-sm); }
.bubble--bot { justify-self: start; border: 1px solid var(--divider); border-bottom-left-radius: var(--radius-sm); }
.answer { white-space: pre-wrap; font-size: 15px; }
.meta { display: flex; align-items: center; gap: var(--space-2); margin-top: var(--space-3); }
.sources { display: grid; gap: var(--space-2); margin-top: var(--space-3); }
details { padding: 10px 12px; border-radius: var(--radius-sm); background: var(--surface-muted); }
summary { cursor: pointer; font-weight: var(--fw-medium); color: var(--text-heading); }
details p { margin-top: var(--space-2); line-height: 1.7; }
</style>
