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
      q: `군집 ${result.value.cluster.id}에서 ${top.shape} 광고 형태와 ${TIME_KO[top.start_time]} 시작이 왜 ${result.value.goal_label}에 유리해요?`,
    },
  })
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <p class="eyebrow">집행 추천</p>
      <h1>어떻게 집행하면 좋을까요?</h1>
      <p>광고 조건을 고르면 성과가 비슷한 군집을 찾고, 그 안에서 목표 지표가 가장 높게 예측되는 광고 형태 · 매체 · 시작 시간을 골라 드려요.</p>
    </header>

    <div class="grid-2">
      <form class="card" @submit.prevent="submit">
        <h2 class="form-title">광고 조건</h2>
        <label v-for="f in fields" :key="f" class="field">
          <span>
            {{ LABEL[f] }}
            <span v-if="meta && !kept.includes(f)" class="chip" title="가설 검정에서 성과 차이가 거의 없어서 군집을 고를 때 쓰지 않아요">추천에 미반영</span>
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
        <button class="btn block" :disabled="loading || !meta?.ready">{{ loading ? '계산하는 중…' : '추천 받기' }}</button>
      </form>

      <section class="stack">
        <p v-if="error" class="error">{{ error }}</p>
        <div v-if="!result && !error" class="empty">왼쪽에서 조건을 고르고 추천을 받아 보세요.</div>

        <template v-if="result">
          <div class="cluster">
            <div class="cluster__text">
              <span class="chip accent">군집 {{ result.cluster.id }}</span>
              <h2>{{ result.cluster.summary }}</h2>
              <p>
                평균 CVR {{ pct(result.cluster.avg_cvr) }} · EFF {{ num(result.cluster.avg_eff) }} · ATS {{ pct(result.cluster.avg_ats) }}
                · {{ result.cluster.n_rows.toLocaleString() }}행
              </p>
            </div>
            <button class="btn" type="button" @click="askWhy">이 추천, 왜 그런지 묻기</button>
          </div>
          <p v-for="n in result.notes" :key="n" class="notice">{{ n }}</p>

          <div class="top3">
            <article v-for="t in result.top3" :key="t.rank" class="tile pick">
              <div class="pick__head">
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
              <p class="pick__budget">
                예산 {{ num(t.share, 1) }}%<template v-if="t.budget"> · <b>{{ won(t.budget) }}</b></template>
              </p>
            </article>
          </div>

          <div class="card">
            <div class="section-title">
              <h2>Top 10</h2>
              <p>
                점수 = 군집 안에서 0~100으로 맞춘 예측값 × 가중치
                (CVR {{ result.weights.cvr }} · EFF {{ result.weights.eff }} · ATS {{ result.weights.ats }})
              </p>
            </div>
            <table>
              <thead><tr><th>순위</th><th>광고 형태</th><th>매체</th><th>시작 시간</th>
                <th class="num">예측 CVR</th><th class="num">예측 EFF</th><th class="num">예측 ATS</th><th class="num">점수</th></tr></thead>
              <tbody>
                <tr v-for="r in result.top10" :key="r.rank" :class="{ top: r.rank <= 3 }">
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
  </div>
</template>

<style scoped>
.form-title { margin-bottom: var(--space-5); }

.cluster {
  display: flex; justify-content: space-between; align-items: center; gap: var(--space-4);
  padding: var(--space-5) var(--space-6); border-radius: var(--radius-md); background: var(--bg-1); color: var(--on-dark);
}
.cluster__text { display: grid; gap: var(--space-2); justify-items: start; }
.cluster h2 { color: var(--white); font-size: 22px; }
.cluster p { color: var(--on-dark-muted); font-size: var(--fs-small); }

.top3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-3); }
.pick { display: grid; gap: var(--space-3); }
.pick__head { display: flex; justify-content: space-between; align-items: center; }
.rank {
  display: grid; place-items: center; width: 26px; height: 26px; border-radius: var(--radius-sm);
  background: var(--bg-1); color: var(--accent-1); font-weight: var(--fw-bold); font-size: 13px;
}
.score { font-size: 30px; font-weight: var(--fw-light); letter-spacing: var(--tracking-tight); }
.score small { margin-left: 2px; font-size: 12px; }
.pick h3 { color: var(--text-heading); }
dl { display: grid; gap: var(--space-1); margin: 0; }
dl div { display: flex; justify-content: space-between; font-size: var(--fs-small); }
dd { margin: 0; font-weight: var(--fw-medium); font-variant-numeric: tabular-nums; }
.pick__budget { font-size: var(--fs-small); }

tr.top td:first-child { font-weight: var(--fw-bold); color: var(--accent-3); }

@media (max-width: 1100px) { .top3 { grid-template-columns: minmax(0, 1fr); } }
</style>
