<script setup>
/** 분석 결과 Q&A. 답과 함께 근거 문서를 보여 준다. 추천 화면에서 질문을 넘겨받을 수 있다. */
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api/client.js'
import { METHOD_KO } from '../format.js'

const route = useRoute()
const suggestions = ['재참여 유형은 왜 추천에 안 쓰나요?', '군집 1은 어떤 특징이 있나요?', '추천 점수는 어떻게 계산하나요?', '산업군 분류 정확도는 얼마인가요?']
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
  <main class="page">
    <div class="page-head">
      <h1>분석 결과 Q&A</h1>
      <p>검정 · 군집 · 모델 성능 · 점수 방식 · 분류 평가 문서에서 질문과 가까운 문서를 찾아, 그 문서만 근거로 답합니다. 근거 문서가 없으면 답하지 않습니다.</p>
    </div>

    <form class="card" @submit.prevent="send()">
      <div class="row">
        <input v-model="question" type="text" maxlength="500" placeholder="예: OS가 성과에 영향을 주나요?" />
        <button class="btn" :disabled="loading || !question.trim()">{{ loading ? '찾는 중…' : '질문' }}</button>
      </div>
      <div class="row small" style="margin-top: 10px">
        <button v-for="s in suggestions" :key="s" type="button" class="chip ex" @click="send(s)">{{ s }}</button>
      </div>
    </form>

    <div class="stack" style="margin-top: 16px">
      <article v-for="(h, i) in history" :key="history.length - i" class="card">
        <p class="q">Q. {{ h.q }}</p>
        <p v-if="h.error" class="error">{{ h.error }}</p>
        <p v-else-if="!h.res" class="muted">찾는 중…</p>
        <template v-else>
          <p class="a">{{ h.res.answer }}</p>
          <p class="small" style="margin-top: 8px"><span class="chip" :class="{ accent: h.res.method === 'llm', warn: h.res.method === 'none' }">{{ METHOD_KO[h.res.method] }}</span></p>
          <div v-if="h.res.sources.length" class="sources">
            <details v-for="s in h.res.sources" :key="s.doc_id" :open="h.res.method === 'retrieval'">
              <summary><b>{{ s.title }}</b> <span class="muted small">[{{ s.doc_id }}] 유사도 {{ s.similarity.toFixed(3) }}</span></summary>
              <p class="small muted">{{ s.excerpt }}</p>
            </details>
          </div>
        </template>
      </article>
    </div>
  </main>
</template>

<style scoped>
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.row input[type="text"] { flex: 1; }
.ex { cursor: pointer; font-weight: 500; }
.q { font-weight: 700; margin-bottom: 8px; }
.a { white-space: pre-wrap; }
.sources { margin-top: 12px; display: grid; gap: 8px; }
details { border: 1px solid var(--line); border-radius: 8px; padding: 10px 12px; }
summary { cursor: pointer; }
details p { margin-top: 8px; }
</style>
