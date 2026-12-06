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
  <div class="page">
    <header class="page-head">
      <p class="eyebrow">산업군 분류</p>
      <h1>이 광고, 어느 업종일까요?</h1>
      <p>광고명의 수식어를 지우고, 이미 분류된 비슷한 광고명 8개가 유사도만큼 투표해서 산업군을 정해요. 표가 갈리면 LLM이 비슷한 사례를 보고 다시 판단해요.</p>
    </header>

    <form class="card" @submit.prevent="run()">
      <div class="row">
        <input v-model="name" type="text" maxlength="200" placeholder="광고명을 입력해 주세요" />
        <button class="btn" :disabled="loading || !name.trim()">{{ loading ? '분류하는 중…' : '분류하기' }}</button>
      </div>
      <div class="row examples">
        <span class="small muted">예시</span>
        <button v-for="e in examples" :key="e" type="button" class="chip" @click="run(e)">{{ e }}</button>
        <label class="toggle small" :title="meta?.llm_enabled ? '' : 'API 키가 없어서 검색 투표만 써요'">
          <input v-model="useLlm" type="checkbox" :disabled="!meta?.llm_enabled" /> 표가 갈리면 LLM 사용
        </label>
      </div>
    </form>

    <p v-if="error" class="error" style="margin-top: 16px">{{ error }}</p>

    <div v-if="result" class="grid-2" style="margin-top: 24px">
      <section class="tile answer">
        <p class="small">정리한 이름</p>
        <p class="cleaned">{{ result.cleaned }}</p>
        <p class="small" style="margin-top: 20px">산업군</p>
        <h1>{{ result.industry }}</h1>
        <p class="small">
          <span class="chip dark">{{ METHOD_KO[result.method] }}</span>
          득표율 {{ pct(result.confidence, 0) }}
        </p>
        <div class="votes">
          <div v-for="(v, k) in result.votes" :key="k">
            <div class="vote small"><span>{{ k }}</span><span>{{ pct(v, 0) }}</span></div>
            <div class="bar"><span :style="{ width: `${v * 100}%` }" /></div>
          </div>
        </div>
      </section>
      <section class="card">
        <div class="section-title">
          <h2>근거: 비슷한 광고명</h2>
          <p>평가용 광고는 색인에 넣지 않았어요. "분류 가이드"는 산업군을 나누는 기준 문구예요.</p>
        </div>
        <table>
          <thead><tr><th>광고명</th><th>산업군</th><th class="num">유사도</th></tr></thead>
          <tbody>
            <tr v-for="n in result.neighbors" :key="n.name">
              <td>{{ n.name }}</td>
              <td><span class="chip" :class="{ accent: n.industry === result.industry }">{{ n.industry }}</span></td>
              <td class="num">{{ n.similarity.toFixed(3) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  </div>
</template>

<style scoped>
.row { display: flex; gap: var(--space-2); align-items: center; flex-wrap: wrap; }
.row input[type="text"] { flex: 1; }
.examples { margin-top: var(--space-3); }
.toggle { display: flex; align-items: center; gap: 6px; margin-left: auto; color: var(--text-2); }
.answer { display: grid; gap: var(--space-2); align-content: start; }
.answer h1 { font-size: 38px; }
.cleaned { font-weight: var(--fw-medium); font-size: 16px; }
.votes { display: grid; gap: var(--space-3); margin-top: var(--space-4); }
.vote { display: flex; justify-content: space-between; margin-bottom: 4px; }
</style>
