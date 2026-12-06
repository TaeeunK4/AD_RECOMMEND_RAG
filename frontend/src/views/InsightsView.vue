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
  <div class="page">
    <header class="page-head">
      <p class="eyebrow">분석 결과</p>
      <h1>추천은 이렇게 만들어졌어요</h1>
      <p>학습 명령이 남긴 결과예요. 데이터는 실제 광고 데이터와 같은 구조로 만든 가상 데이터예요.</p>
    </header>
    <p v-if="error" class="error">{{ error }}</p>

    <template v-if="data">
      <div class="kpis">
        <div class="tile"><p class="small">분석 행 수</p><p class="kpi">{{ data.run.n_rows.toLocaleString() }}</p></div>
        <div class="tile"><p class="small">군집 수</p><p class="kpi">{{ data.run.n_clusters }}</p></div>
        <div class="tile"><p class="small">조합 라벨</p><p class="kpi">{{ data.labels.with_cluster }}<small> / {{ data.labels.total }}</small></p></div>
        <div class="tile"><p class="small">군집에 쓴 변수</p><p class="kpi-text">{{ data.run.kept_variables.map((v) => LABEL[v]).join(' · ') }}</p></div>
      </div>

      <section class="card">
        <div class="section-title"><h2>가설 검정</h2>
        <p>세 지표 모두에서 p &lt; 0.05이고 효과 크기가 '매우 작음'이 아닐 때만 군집 변수로 써요.</p></div>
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
              <td><span class="chip" :class="r.kept ? 'good' : ''">{{ r.kept ? '사용' : '제외' }}</span></td>
            </tr>
          </tbody>
        </table>
      </section>

      <section class="card">
        <div class="section-title"><h2>군집</h2>
        <p>조합 라벨의 평균 성과로 GMM 군집을 만들었어요. 군집 번호는 평균 CVR이 낮은 순서예요.</p></div>
        <div class="clusters">
          <article v-for="c in data.clusters" :key="c.cluster" class="cl">
            <span class="chip dark">군집 {{ c.cluster }}</span>
            <h3 style="margin: 8px 0 4px">{{ c.summary }}</h3>
            <p class="small muted">라벨 {{ c.n_labels }}개 · {{ c.n_rows.toLocaleString() }}행</p>
            <p class="small" style="margin-top: 8px">CVR {{ pct(c.avg_cvr) }} · EFF {{ num(c.avg_eff) }} · ATS {{ pct(c.avg_ats) }}</p>
            <p v-for="(v, k) in c.top_values" :key="k" class="small muted">{{ LABEL[k] }}: {{ v.join(', ') }}</p>
          </article>
        </div>
      </section>

      <section class="card">
        <div class="section-title"><h2>군집별 성과 예측 모델</h2>
        <p>CatBoost로 광고 형태 · 매체 · 시작 시간을 넣어 예측해요. 기준선은 학습 평균으로만 예측했을 때의 RMSE예요.</p></div>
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
        <div class="section-title"><h2>산업군 분류 평가</h2>
        <p>평가용 광고는 학습할 때 본 적 없는 아이템 이름만 써요.</p></div>
        <div class="evals">
          <div v-for="e in data.classifier" :key="e.method" class="cl">
            <span class="chip dark">{{ METHOD_KO[e.method] }}</span>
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
  </div>
</template>

<style scoped>
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); margin-bottom: var(--space-6); }
.kpi { margin-top: var(--space-2); font-size: 38px; font-weight: var(--fw-light); letter-spacing: var(--tracking-tight); line-height: 1.1; }
.kpi small { font-size: 14px; }
.kpi-text { margin-top: var(--space-3); font-size: 16px; font-weight: var(--fw-medium); }
.card { margin-top: var(--space-4); }
.clusters, .evals { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: var(--space-3); }
.cl { display: grid; gap: 2px; align-content: start; padding: var(--space-4); border-radius: var(--radius-md); background: var(--surface-muted); }
.cl h3 { color: var(--text-heading); }
.cl .kpi { color: var(--text-heading); }
.pc { display: grid; grid-template-columns: 80px 1fr 36px; gap: 8px; align-items: center; }
.pc span:last-child { text-align: right; font-variant-numeric: tabular-nums; }
@media (max-width: 900px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
</style>
