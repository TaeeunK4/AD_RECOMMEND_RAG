<script setup>
/** 광고 조건 → 군집 → 집행 조건 Top 3 · Top 10, 예산 배분. */
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client.js'
import { meta } from '../api/meta.js'
import { LABEL, TIME_KO, num, pct, won } from '../format.js'

const router = useRouter()
const form = reactive({
  industry: '게임', os_type: 'ANDROID', start_quarter: '4Q', rejoin_type: 'NONE', limit_type: 'LIMITED',
  goal: 'cvr', budget: 5000000,
})
const result = ref(null)
const error = ref('')
const loading = ref(false)
const fields = ['industry', 'os_type', 'start_quarter', 'rejoin_type', 'limit_type']
const kept = computed(() => meta.value?.kept_variables ?? [])

async function submit() {
  loading.value = true
  error.value = ''
  try {
    result.value = await api.recommend({ ...form, budget: form.budget || null })
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function askWhy() {
  const top = result.value.top3[0]
  router.push({
    path: '/ask',
    query: {
      q: `군집 ${result.value.cluster.id}에서 ${top.shape} 광고 형태와 ${TIME_KO[top.start_time]} 시작이 왜 ${result.value.goal_label}에 유리한가요?`,
    },
  })
}
</script>

<template>
  <main class="page">
    <div class="page-head">
      <h1>광고 집행 조건 추천</h1>
      <p>광고 조건으로 성과가 비슷한 군집을 찾고, 그 군집에서 목표 지표가 가장 높게 예측되는 광고 형태 · 매체 · 시작 시간을 추천합니다.</p>
    </div>

    <div class="grid-2">
      <form class="card" @submit.prevent="submit">
        <h2 style="margin-bottom: 16px">광고 조건</h2>
        <label v-for="f in fields" :key="f" class="field">
          <span>
            {{ LABEL[f] }}
            <span v-if="meta && !kept.includes(f)" class="chip" title="가설 검정에서 성과 차이가 의미 있지 않아 군집 선택에 쓰지 않습니다">추천에 미반영</span>
          </span>
          <select v-model="form[f]">
            <option v-for="o in meta?.options[f] ?? []" :key="o" :value="o">{{ o }}</option>
          </select>
        </label>
        <div class="field">
          <span>목표</span>
          <div class="seg">
            <button v-for="g in meta?.options.goal ?? []" :key="g.value" type="button"
                    :class="{ on: form.goal === g.value }" @click="form.goal = g.value">{{ g.label }}</button>
          </div>
        </div>
        <label class="field">
          <span>총 예산 (원, 선택)</span>
          <input v-model.number="form.budget" type="number" min="0" step="100000" />
        </label>
        <button class="btn block" :disabled="loading || !meta?.ready">{{ loading ? '계산 중…' : '추천 받기' }}</button>
      </form>

      <section class="stack">
        <p v-if="error" class="error">{{ error }}</p>
        <div v-if="!result && !error" class="card empty">왼쪽에서 조건을 고르고 추천을 받아 보세요.</div>

        <template v-if="result">
          <div class="card cluster">
            <div>
              <span class="chip accent">군집 {{ result.cluster.id }}</span>
              <h2 style="margin-top: 8px">{{ result.cluster.summary }}</h2>
              <p class="muted small">
                평균 CVR {{ pct(result.cluster.avg_cvr) }} · EFF {{ num(result.cluster.avg_eff) }} · ATS {{ pct(result.cluster.avg_ats) }}
                · {{ result.cluster.n_rows.toLocaleString() }}행
              </p>
            </div>
            <button class="btn ghost" type="button" @click="askWhy">이 추천의 근거 묻기</button>
          </div>
          <p v-for="n in result.notes" :key="n" class="notice">{{ n }}</p>

          <div class="top3">
            <article v-for="t in result.top3" :key="t.rank" class="card pick">
              <div class="pick-head">
                <span class="rank">{{ t.rank }}</span>
                <span class="score">{{ num(t.score, 1) }}<small>점</small></span>
              </div>
              <h3>{{ t.shape }} · {{ t.mda }} · {{ TIME_KO[t.start_time] }}</h3>
              <dl>
                <div><dt>예측 CVR</dt><dd>{{ pct(t.pred_cvr) }}</dd></div>
                <div><dt>예측 EFF</dt><dd>{{ num(t.pred_eff) }}</dd></div>
                <div><dt>예측 ATS</dt><dd>{{ pct(t.pred_ats) }}</dd></div>
              </dl>
              <div class="bar"><span :style="{ width: `${t.share}%` }" /></div>
              <p class="small muted" style="margin-top: 6px">
                예산 비중 {{ num(t.share, 1) }}%<template v-if="t.budget"> · {{ won(t.budget) }}</template>
              </p>
            </article>
          </div>

          <div class="card">
            <h2>Top 10</h2>
            <p class="small muted" style="margin: 4px 0 10px">
              점수 = 군집 안에서 0~100으로 맞춘 예측값 × 가중치
              (CVR {{ result.weights.cvr }} · EFF {{ result.weights.eff }} · ATS {{ result.weights.ats }})
            </p>
            <table>
              <thead><tr><th>순위</th><th>광고 형태</th><th>매체</th><th>시작 시간</th>
                <th class="num">예측 CVR</th><th class="num">예측 EFF</th><th class="num">예측 ATS</th><th class="num">점수</th></tr></thead>
              <tbody>
                <tr v-for="r in result.top10" :key="r.rank">
                  <td>{{ r.rank }}</td><td>{{ r.shape }}</td><td>{{ r.mda }}</td><td>{{ TIME_KO[r.start_time] }}</td>
                  <td class="num">{{ pct(r.pred_cvr) }}</td><td class="num">{{ num(r.pred_eff) }}</td>
                  <td class="num">{{ pct(r.pred_ats) }}</td><td class="num"><b>{{ num(r.score, 1) }}</b></td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </section>
    </div>
  </main>
</template>

<style scoped>
.cluster { display: flex; justify-content: space-between; align-items: center; gap: 16px; }
.top3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.pick { display: grid; gap: 10px; }
.pick + .pick { margin-top: 0; }
.pick:first-child { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.pick-head { display: flex; justify-content: space-between; align-items: center; }
.rank { width: 28px; height: 28px; border-radius: 8px; background: var(--ink); color: #fff; display: grid; place-items: center; font-weight: 700; }
.pick:first-child .rank { background: var(--accent); }
.score { font-size: 24px; font-weight: 800; letter-spacing: -0.03em; }
.score small { font-size: 13px; font-weight: 500; color: var(--ink-2); margin-left: 2px; }
dl { margin: 0; display: grid; gap: 4px; }
dl div { display: flex; justify-content: space-between; font-size: 13px; }
dt { color: var(--ink-2); }
dd { margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; }
@media (max-width: 900px) { .top3 { grid-template-columns: 1fr; } }
</style>
