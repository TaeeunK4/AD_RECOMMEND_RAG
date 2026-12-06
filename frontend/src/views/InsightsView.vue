<script setup>
/** 분석 결과: 가설 검정, 군집, 군집별 모델 성능, 분류 평가. */
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client.js'
import { LABEL, METHOD_KO, num, pct, pval } from '../format.js'

const data = ref(null)
const error = ref('')
const EFFECT_KO = { 'VERY SMALL': '매우 작음', SMALL: '작음', MEDIUM: '중간', LARGE: '큼' }

const testRows = computed(() => {
  if (!data.value) return []
  const byIv = {}
  for (const t of data.value.tests) (byIv[t.iv] ??= {})[t.dv] = t
  return Object.entries(byIv).map(([iv, dvs]) => ({ iv, dvs, kept: data.value.run.kept_variables.includes(iv) }))
})
const models = computed(() => data.value?.models ?? [])

onMounted(async () => {
  try {
    data.value = await api.insights()
  } catch (e) {
    error.value = e.message
  }
})
</script>

<template>
  <main class="page">
    <div class="page-head">
      <h1>분석 결과</h1>
      <p>학습 명령이 남긴 결과입니다. 데이터는 실제 광고 데이터와 같은 구조로 만든 가상 데이터입니다.</p>
    </div>
    <p v-if="error" class="error">{{ error }}</p>

    <template v-if="data">
      <div class="kpis">
        <div class="card"><p class="small muted">분석 행 수</p><p class="kpi">{{ data.run.n_rows.toLocaleString() }}</p></div>
        <div class="card"><p class="small muted">군집 수</p><p class="kpi">{{ data.run.n_clusters }}</p></div>
        <div class="card"><p class="small muted">조합 라벨</p><p class="kpi">{{ data.labels.with_cluster }}<small> / {{ data.labels.total }}</small></p></div>
        <div class="card"><p class="small muted">군집에 쓴 변수</p><p class="kpi-text">{{ data.run.kept_variables.map((v) => LABEL[v]).join(' · ') }}</p></div>
      </div>

      <section class="card">
        <h2>1. 가설 검정</h2>
        <p class="small muted sub">세 지표 모두에서 p &lt; 0.05이고 효과 크기가 '매우 작음'이 아닐 때만 군집 변수로 씁니다.</p>
        <table>
          <thead><tr><th>변수</th><th v-for="d in ['cvr', 'eff', 'ats']" :key="d">{{ LABEL[d] }}</th><th>판정</th></tr></thead>
          <tbody>
            <tr v-for="r in testRows" :key="r.iv">
              <td><b>{{ LABEL[r.iv] }}</b></td>
              <td v-for="d in ['cvr', 'eff', 'ats']" :key="d" class="small">
                <template v-if="r.dvs[d]">
                  {{ r.dvs[d].method }}<br />
                  {{ pval(r.dvs[d].p_value) }} · {{ r.dvs[d].effect_size_type }} {{ num(r.dvs[d].effect_size, 3) }}
                  <span class="chip" :class="r.dvs[d].rejected && r.dvs[d].effect_label !== 'VERY SMALL' ? 'good' : 'warn'">{{ EFFECT_KO[r.dvs[d].effect_label] }}</span>
                </template>
              </td>
              <td><span class="chip" :class="r.kept ? 'accent' : ''">{{ r.kept ? '사용' : '제외' }}</span></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="card">
        <h2>2. 군집</h2>
        <p class="small muted sub">조합 라벨의 평균 성과로 GMM 군집을 만들고, 군집 번호는 평균 CVR이 낮은 순서입니다.</p>
        <div class="clusters">
          <article v-for="c in data.clusters" :key="c.cluster" class="cl">
            <span class="chip accent">군집 {{ c.cluster }}</span>
            <h3 style="margin: 8px 0 4px">{{ c.summary }}</h3>
            <p class="small muted">라벨 {{ c.n_labels }}개 · {{ c.n_rows.toLocaleString() }}행</p>
            <p class="small" style="margin-top: 8px">CVR {{ pct(c.avg_cvr) }} · EFF {{ num(c.avg_eff) }} · ATS {{ pct(c.avg_ats) }}</p>
            <p v-for="(v, k) in c.top_values" :key="k" class="small muted">{{ LABEL[k] }}: {{ v.join(', ') }}</p>
          </article>
        </div>
      </section>

      <section class="card">
        <h2>3. 군집별 성과 예측 모델 (CatBoost)</h2>
        <p class="small muted sub">입력: 광고 형태 · 매체 · 시작 시간. 기준선은 학습 평균으로 예측했을 때의 RMSE입니다.</p>
        <table>
          <thead><tr><th>군집</th><th>지표</th><th class="num">학습 행</th><th class="num">검증 RMSE</th><th class="num">기준선 RMSE</th><th class="num">개선</th></tr></thead>
          <tbody>
            <tr v-for="m in models" :key="`${m.cluster}-${m.target}`">
              <td>{{ m.cluster }}</td><td>{{ LABEL[m.target] }}</td><td class="num">{{ m.n_train.toLocaleString() }}</td>
              <td class="num">{{ num(m.rmse_val, 4) }}</td><td class="num">{{ num(m.rmse_baseline, 4) }}</td>
              <td class="num"><b>{{ m.rmse_baseline ? pct(1 - m.rmse_val / m.rmse_baseline, 0) : '-' }}</b></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="card">
        <h2>4. 산업군 분류 평가</h2>
        <p class="small muted sub">평가용 광고는 학습용에 없는 아이템 이름만 씁니다.</p>
        <div class="evals">
          <div v-for="e in data.classifier" :key="e.method" class="cl">
            <span class="chip">{{ METHOD_KO[e.method] }}</span>
            <p class="kpi">{{ pct(e.accuracy) }}</p>
            <p class="small muted">macro F1 {{ num(e.macro_f1, 3) }} · {{ e.n }}건</p>
            <div class="stack small" style="margin-top: 10px; gap: 4px">
              <div v-for="(f, k) in e.per_class" :key="k" class="pc">
                <span>{{ k }}</span><div class="bar"><span :style="{ width: `${f * 100}%` }" /></div><span>{{ num(f, 2) }}</span>
              </div>
            </div>
          </div>
        </div>
      </section>
    </template>
  </main>
</template>

<style scoped>
.sub { margin: 4px 0 12px; }
.kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
.kpis .card + .card { margin-top: 0; }
.kpi { font-size: 26px; font-weight: 800; letter-spacing: -0.03em; margin-top: 4px; }
.kpi small { font-size: 14px; color: var(--ink-2); font-weight: 500; }
.kpi-text { font-weight: 700; margin-top: 8px; }
.clusters, .evals { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.cl { border: 1px solid var(--line); border-radius: 10px; padding: 14px; }
.pc { display: grid; grid-template-columns: 80px 1fr 36px; gap: 8px; align-items: center; }
.pc span:last-child { text-align: right; font-variant-numeric: tabular-nums; }
@media (max-width: 900px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
</style>
