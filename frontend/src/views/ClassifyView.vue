<script setup>
/** 광고명 → 산업군. 비슷한 광고명(근거)과 투표 결과를 함께 보여 준다. */
import { ref } from 'vue'
import { api } from '../api/client.js'
import { meta } from '../api/meta.js'
import { METHOD_KO, pct } from '../format.js'

const examples = ['[정답입력] 블록 퍼즐 신작 맞추기', '게이밍 노트북 클릭후 2080 맞추기', '(신규)보드게임카페 플레이스 퀴즈', '수제 그래놀라 판매자더보기 클릭']
const name = ref('')
const useLlm = ref(true)
const result = ref(null)
const error = ref('')
const loading = ref(false)

async function run(text = name.value) {
  if (!text.trim()) return
  name.value = text
  loading.value = true
  error.value = ''
  try {
    result.value = await api.classify(text, useLlm.value)
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="page">
    <div class="page-head">
      <h1>광고명 산업군 분류</h1>
      <p>광고명의 수식어를 지우고, 이미 분류된 비슷한 광고명 8개의 유사도 가중 투표로 산업군을 정합니다. 득표율이 낮으면 LLM이 비슷한 사례를 근거로 다시 판단합니다.</p>
    </div>

    <form class="card" @submit.prevent="run()">
      <div class="row">
        <input v-model="name" type="text" maxlength="200" placeholder="광고명을 입력하세요" />
        <button class="btn" :disabled="loading || !name.trim()">{{ loading ? '분류 중…' : '분류' }}</button>
      </div>
      <div class="row small muted" style="margin-top: 10px">
        <span>예시</span>
        <button v-for="e in examples" :key="e" type="button" class="chip ex" @click="run(e)">{{ e }}</button>
        <label class="toggle" :title="meta?.llm_enabled ? '' : 'API 키가 없어 검색 투표만 사용합니다'">
          <input v-model="useLlm" type="checkbox" :disabled="!meta?.llm_enabled" /> 낮은 득표율이면 LLM 사용
        </label>
      </div>
    </form>

    <p v-if="error" class="error" style="margin-top: 16px">{{ error }}</p>

    <div v-if="result" class="grid-2" style="margin-top: 16px">
      <section class="card">
        <p class="small muted">정리한 이름</p>
        <p class="cleaned">{{ result.cleaned }}</p>
        <p class="small muted" style="margin-top: 16px">산업군</p>
        <h1 class="answer">{{ result.industry }}</h1>
        <p class="small" style="margin-top: 6px">
          <span class="chip" :class="result.method === 'knn' ? '' : 'accent'">{{ METHOD_KO[result.method] }}</span>
          득표율 {{ pct(result.confidence, 0) }}
        </p>
        <div style="margin-top: 18px" class="stack votes">
          <div v-for="(v, k) in result.votes" :key="k">
            <div class="vote-label small"><span>{{ k }}</span><span>{{ pct(v, 0) }}</span></div>
            <div class="bar"><span :style="{ width: `${v * 100}%` }" /></div>
          </div>
        </div>
      </section>
      <section class="card">
        <h2>근거: 비슷한 광고명</h2>
        <p class="small muted" style="margin: 4px 0 10px">평가용 광고는 색인에 넣지 않았습니다. "분류 가이드"는 산업군 기준 문구입니다.</p>
        <table>
          <thead><tr><th>광고명</th><th>산업군</th><th class="num">유사도</th></tr></thead>
          <tbody>
            <tr v-for="n in result.neighbors" :key="n.name">
              <td>{{ n.name }}</td>
              <td><span class="chip" :class="n.industry === result.industry ? 'accent' : ''">{{ n.industry }}</span></td>
              <td class="num">{{ n.similarity.toFixed(3) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  </main>
</template>

<style scoped>
.row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.row input[type="text"] { flex: 1; }
.ex { cursor: pointer; font-weight: 500; }
.ex:hover { border-color: var(--ink-3); }
.toggle { margin-left: auto; display: flex; align-items: center; gap: 6px; }
.cleaned { font-weight: 600; margin-top: 4px; }
.answer { color: var(--accent-ink); font-size: 30px; margin-top: 4px; }
.votes { gap: 10px; }
.vote-label { display: flex; justify-content: space-between; margin-bottom: 4px; }
</style>
