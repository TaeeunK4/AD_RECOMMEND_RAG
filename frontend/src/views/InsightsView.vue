<script setup>
/** 검증 결과: 신규 광고 예측 방법 비교, 80% 범위 검증, 예산 배분 시뮬레이션, 가설 검정, 산업군 분류. */
import { computed, onMounted, ref } from 'vue'
import { api } from '../api/client.js'
import { LABEL, METHOD_KO, POLICY_KO, PRED_KO, SUBSET_KO, num, pct, pval } from '../format.js'

const data = ref(null)
const error = ref('')
const EFFECT_KO = { 'VERY SMALL': '매우 작음', SMALL: '작음', MEDIUM: '중간', LARGE: '큼' }
const METHODS = ['mean', 'table', 'glm', 'glm_nb', 'catboost']
const SUBSETS = ['all', 'seen', 'unseen']
const COLORS = { thompson: '#394508', fixed: '#619111', explore: '#77912a', uniform: '#b9c29a' }

const s = computed(() => data.value?.run.summary ?? {})
const evalOf = (m, sub) => data.value?.evals.find((e) => e.method === m && e.subset === sub)
const bestRmse = (sub) => Math.min(...METHODS.map((m) => evalOf(m, sub)?.rmse ?? Infinity))
const chosen = computed(() => data.value?.run.method)
const policies = computed(() => [...(data.value?.policies ?? [])].sort((a, b) => b.ratio - a.ratio))
const testRows = computed(() => {
  if (!data.value) return []
  const byIv = {}
  for (const t of data.value.tests) (byIv[t.iv] ??= {})[t.dv] = t
  return Object.entries(byIv).map(([iv, dvs]) => ({ iv, dvs }))
})

// 일차별 누적 전환 (최적 배분의 14일 총 전환 = 100%)
const W = 640, H = 220, P = 36
const curvePath = (curve) => curve.map((v, i) => {
  const x = P + (i / (curve.length - 1)) * (W - 2 * P)
  const y = H - P - v * (H - 2 * P)
  return `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`
}).join(' ')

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
      <p class="eyebrow">검증 결과</p>
      <h1>추천을 믿어도 될까요?</h1>
      <p>
        평가 방법과 판단 기준은 결과를 보기 전에 <code>docs/evaluation-plan.md</code>에 정해 두었어요.
        데이터는 실제 광고 데이터와 같은 구조로 만든 가상 데이터라서, 방법과 파이프라인이 제대로 동작하는지까지만 보여 줘요.
      </p>
    </header>
    <p v-if="error" class="error">{{ error }}</p>

    <template v-if="data">
      <div class="kpis">
        <div class="tile"><p class="small">과거 → 신규 광고</p><p class="kpi">{{ s.n_past }}<small> → {{ s.n_new }}</small></p></div>
        <div class="tile"><p class="small">신규 중 재집행 · 신상품</p><p class="kpi">{{ s.n_seen }}<small> · {{ s.n_unseen }}</small></p></div>
        <div class="tile"><p class="small">서비스 예측 방법</p><p class="kpi-text">{{ PRED_KO[chosen] }}</p></div>
        <div class="tile"><p class="small">80% 범위 포함률</p><p class="kpi">{{ pct(evalOf(chosen, 'all')?.coverage ?? 0, 0) }}</p></div>
      </div>

      <section class="card">
        <div class="section-title">
          <h2>신규 광고 전환율 예측</h2>
          <p>과거 광고로만 학습하고, 그 뒤에 시작한 광고의 매체별 전환율을 맞혔어요. RMSE는 클릭 수로 가중했고, 낮을수록 좋아요. 칸마다 가장 좋은 값은 진하게 표시했어요.</p>
        </div>
        <table>
          <thead>
            <tr><th>방법</th><th v-for="sub in SUBSETS" :key="sub" class="num">RMSE · {{ SUBSET_KO[sub] }}</th>
              <th class="num">로그 손실</th><th class="num">매체 1순위 적중</th></tr>
          </thead>
          <tbody>
            <tr v-for="m in METHODS" :key="m" :class="{ chosen: m === chosen }">
              <td>{{ PRED_KO[m] }} <span v-if="m === chosen" class="chip good">서비스</span></td>
              <td v-for="sub in SUBSETS" :key="sub" class="num" :class="{ best: evalOf(m, sub)?.rmse === bestRmse(sub) }">
                {{ evalOf(m, sub) ? num(evalOf(m, sub).rmse, 4) : '-' }}
              </td>
              <td class="num">{{ num(evalOf(m, 'all').logloss, 4) }}</td>
              <td class="num">{{ evalOf(m, 'all').top1 != null ? pct(evalOf(m, 'all').top1, 0) : '-' }}</td>
            </tr>
          </tbody>
        </table>
        <ul class="reading small">
          <li>재집행 광고는 비슷한 광고 보정으로 오차가 크게 줄어요. 같은 상품의 과거 성과가 그대로 근거가 되기 때문이에요.</li>
          <li>신상품은 보정 효과가 거의 없어요. 이름이 비슷해도 다른 상품이면 성과가 비슷하다는 근거가 없으니까요.</li>
          <li>보정은 광고의 모든 매체를 같이 올리거나 내려서, 매체 순위(1순위 적중)는 바꾸지 않아요. 순위는 매체 × 광고 형태 궁합에서 나와요.</li>
          <li>RMSE가 가장 낮은 방법보다 2% 넘게 나쁘지 않은 것 중 가장 단순한 방법을 서비스에 써요.</li>
        </ul>
      </section>

      <section class="card">
        <div class="section-title">
          <h2>80% 범위가 실제로 80%를 담나요</h2>
          <p>신규 광고의 실제 전환율이 예측 80% 범위 안에 든 비율이에요. 70~90% 안이면 범위를 그대로 써요.</p>
        </div>
        <div class="cov">
          <div v-for="sub in SUBSETS" :key="sub" class="cov__item">
            <p class="small muted">{{ SUBSET_KO[sub] }}</p>
            <p class="kpi">{{ pct(evalOf(chosen, sub)?.coverage ?? 0, 0) }}</p>
            <div class="cov__bar"><span :style="{ width: pct(evalOf(chosen, sub)?.coverage ?? 0, 0) }" /><i /></div>
          </div>
          <div class="cov__item">
            <p class="small muted">오차 크기 (로짓 표준편차)</p>
            <p class="small">근거 있는 광고 {{ num(s.sd_shared?.supported ?? 0) }} · 근거 없는 광고 {{ num(s.sd_shared?.unsupported ?? 0) }}</p>
            <p class="small">매체별 {{ num(s.sd_media ?? 0) }}</p>
          </div>
        </div>
      </section>

      <section class="card">
        <div class="section-title">
          <h2>예산 배분 시뮬레이션</h2>
          <p>신규 광고마다 하루 {{ (s.budget?.daily ?? 0).toLocaleString() }}원씩 {{ s.budget?.days }}일 집행을 흉내 냈어요. 정답 전환율을 아는 최적 배분이 14일 동안 얻는 전환을 100%로 봐요.</p>
        </div>
        <div class="sim">
          <svg :viewBox="`0 0 ${W} ${H}`" class="chart" role="img" aria-label="정책별 누적 전환">
            <line v-for="g in [0, 0.5, 1]" :key="g" :x1="P" :x2="W - P" :y1="H - P - g * (H - 2 * P)" :y2="H - P - g * (H - 2 * P)" class="grid" />
            <text v-for="g in [0, 0.5, 1]" :key="`t${g}`" :x="P - 6" :y="H - P - g * (H - 2 * P) + 4" class="axis" text-anchor="end">{{ g * 100 }}%</text>
            <text :x="P" :y="H - 10" class="axis">1일</text>
            <text :x="W - P" :y="H - 10" class="axis" text-anchor="end">{{ s.budget?.days }}일</text>
            <path v-for="p in policies" :key="p.policy" :d="curvePath(p.curve)" :stroke="COLORS[p.policy]" class="line" />
          </svg>
          <ul class="legend">
            <li v-for="p in policies" :key="p.policy">
              <span class="swatch" :style="{ background: COLORS[p.policy] }" />
              <span>{{ POLICY_KO[p.policy] }}</span>
              <b>{{ pct(p.ratio) }}</b>
            </li>
          </ul>
        </div>
        <p class="small muted">추천 화면의 첫날 예산은 Thompson sampling의 첫날 배분과 같아요. 각 매체가 최선일 확률만큼 나누고, 성과가 들어오면 매일 다시 나눠요.</p>
      </section>

      <section class="card">
        <div class="section-title">
          <h2>광고 속성 가설 검정</h2>
          <p>세 지표 모두에서 p &lt; 0.05이고 효과 크기가 '매우 작음'이 아니면 의미 있는 변수로 봐요. 예측 모델에는 속성을 모두 넣고, 효과가 작은 변수는 모델이 작게 반영해요.</p>
        </div>
        <table>
          <thead><tr><th>변수</th><th v-for="d in ['cvr', 'eff', 'ats']" :key="d">{{ LABEL[d] }}</th></tr></thead>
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
            </tr>
          </tbody>
        </table>
      </section>

      <section class="card">
        <div class="section-title">
          <h2>산업군 분류</h2>
          <p>평가용 광고는 학습할 때 본 적 없는 상품 이름만 써요.</p>
        </div>
        <div class="evals">
          <div v-for="e in data.classifier" :key="e.method" class="cl">
            <span class="chip dark">{{ METHOD_KO[e.method] }}</span>
            <p class="kpi">{{ pct(e.accuracy) }}</p>
            <p class="small muted">macro F1 {{ num(e.macro_f1, 3) }} · {{ e.n }}건</p>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); margin-bottom: var(--space-6); }
.kpi { margin-top: var(--space-2); font-size: 36px; font-weight: var(--fw-light); letter-spacing: var(--tracking-tight); line-height: 1.1; }
.kpi small { font-size: 16px; }
.kpi-text { margin-top: var(--space-3); font-size: 18px; font-weight: var(--fw-medium); }
.card { margin-top: var(--space-4); }
tr.chosen td { background: var(--accent-1-soft); }
td.best { font-weight: var(--fw-bold); color: var(--text-heading); }
.reading { margin: var(--space-4) 0 0; padding-left: 18px; color: var(--text-2); display: grid; gap: 4px; }

.cov { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: var(--space-3); }
.cov__item { padding: var(--space-4); border-radius: var(--radius-md); background: var(--surface-muted); display: grid; gap: var(--space-1); align-content: start; }
.cov__item .kpi { color: var(--text-heading); }
.cov__bar { position: relative; height: 8px; border-radius: 999px; background: var(--divider); margin-top: var(--space-2); }
.cov__bar span { position: absolute; inset: 0 auto 0 0; border-radius: 999px; background: var(--accent-3); }
.cov__bar i { position: absolute; left: 80%; top: -4px; width: 2px; height: 16px; background: var(--bg-1); }

.sim { display: grid; grid-template-columns: minmax(0, 1fr) 240px; gap: var(--space-6); align-items: center; margin-bottom: var(--space-3); }
.chart { width: 100%; height: auto; }
.grid { stroke: var(--divider); }
.axis { font-size: 11px; fill: var(--text-2); }
.line { fill: none; stroke-width: 2.5; stroke-linejoin: round; }
.legend { list-style: none; margin: 0; padding: 0; display: grid; gap: var(--space-3); }
.legend li { display: grid; grid-template-columns: 14px 1fr auto; gap: var(--space-2); align-items: center; font-size: 13px; }
.swatch { width: 14px; height: 4px; border-radius: 2px; }

.evals { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: var(--space-3); }
.cl { display: grid; gap: 2px; padding: var(--space-4); border-radius: var(--radius-md); background: var(--surface-muted); }
.cl .kpi { color: var(--text-heading); }
@media (max-width: 900px) { .kpis, .cov { grid-template-columns: repeat(2, minmax(0, 1fr)); } .sim { grid-template-columns: 1fr; } }
</style>
