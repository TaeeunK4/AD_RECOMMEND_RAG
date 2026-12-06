<script setup>
/** 새 광고 → 매체 12개 예측(80% 범위) · 최선일 확률 · 첫날 예산 · 근거가 된 비슷한 과거 광고. 자연어로도 입력할 수 있다. */
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api/client.js'
import { meta } from '../api/meta.js'
import { LABEL, PRED_KO, TIME_KO, num, pct, won } from '../format.js'

const router = useRouter()
const form = reactive({
  name: '블록 퍼즐 게임 신작', industry: '', shape: '퀴즈형', os_type: 'ANDROID', start_quarter: '4Q',
  rejoin_type: 'NONE', start_time: 'EVENING', goal: 'cvr', budget: 3000000,
})
const message = ref('4분기에 안드로이드로 블록 퍼즐 게임 신작 퀴즈 광고를 저녁에 시작하려고 해요. 예산은 300만 원이에요.')
const result = ref(null)
const story = ref(null)          // 자연어 추천의 설명과 가정
const error = ref('')
const loading = ref('')
const selects = ['shape', 'os_type', 'start_quarter', 'start_time', 'rejoin_type']

const goalKey = computed(() => result.value?.goal ?? 'cvr')
const scaleMax = computed(() => Math.max(...(result.value?.media ?? []).map((m) => m[`${goalKey.value}_hi`])))
const top = computed(() => result.value?.media.slice(0, 3) ?? [])
const value = (m, suffix = '') => (goalKey.value === 'cvr' ? pct(m[`cvr${suffix}`]) : num(m[`eff${suffix}`]))

async function submit() {
  loading.value = 'form'
  error.value = ''
  story.value = null
  try {
    result.value = await api.recommend({ ...form, industry: form.industry || null, budget: form.budget || null })
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = ''
  }
}

async function plan() {
  loading.value = 'plan'
  error.value = ''
  try {
    const out = await api.plan(message.value)
    Object.assign(form, { ...out.parsed, budget: out.parsed.budget ?? form.budget })
    result.value = { ...out.result, assumptions: out.assumptions }
    story.value = out
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = ''
  }
}

function askWhy() {
  router.push({ path: '/ask', query: { q: '비슷한 광고 보정은 신상품에도 도움이 돼요?' } })
}

const bar = (m) => {
  const k = goalKey.value
  const s = (v) => `${(v / scaleMax.value) * 100}%`
  return { left: s(m[`${k}_lo`]), width: `calc(${s(m[`${k}_hi`])} - ${s(m[`${k}_lo`])})`, point: s(m[k]) }
}
</script>

<template>
  <div class="page">
    <header class="page-head">
      <p class="eyebrow">집행 추천</p>
      <h1>어느 매체부터 쓸까요?</h1>
      <p>새 광고가 매체 12개에서 각각 전환율이 얼마나 나올지 예측해요. 이름이 비슷한 과거 광고가 있으면 그 성과로 예측을 보정하고, 얼마나 확실한지 범위로 보여 드려요.</p>
    </header>

    <section v-if="meta?.llm_enabled" class="card ask">
      <div class="section-title">
        <h2>말로 설명하기</h2>
        <p>광고를 설명하면 LLM이 조건을 뽑고, 계산은 모델이 해요. 설명에 계산에 없는 숫자가 나오면 기본 설명으로 바꿔요.</p>
      </div>
      <div class="ask__row">
        <textarea v-model="message" rows="2" maxlength="1000" />
        <button class="btn" type="button" :disabled="!!loading || !message.trim()" @click="plan">
          {{ loading === 'plan' ? '계산하는 중…' : '추천 받기' }}
        </button>
      </div>
    </section>

    <div class="grid-2">
      <form class="card" @submit.prevent="submit">
        <h2 class="form-title">광고 조건</h2>
        <label class="field">
          <span>광고명</span>
          <input v-model="form.name" type="text" maxlength="200" />
        </label>
        <label class="field">
          <span>산업군</span>
          <select v-model="form.industry">
            <option value="">광고명으로 자동 분류</option>
            <option v-for="o in meta?.options.industry ?? []" :key="o" :value="o">{{ o }}</option>
          </select>
        </label>
        <label v-for="f in selects" :key="f" class="field">
          <span>{{ LABEL[f] }}</span>
          <select v-model="form[f]">
            <option v-for="o in meta?.options[f] ?? []" :key="o" :value="o">{{ TIME_KO[o] ?? o }}</option>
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
        <button class="btn block" :disabled="!!loading || !meta?.ready || !form.name.trim()">
          {{ loading === 'form' ? '계산하는 중…' : '추천 받기' }}
        </button>
      </form>

      <section class="stack">
        <p v-if="error" class="error">{{ error }}</p>
        <div v-if="!result && !error" class="empty">조건을 고르거나 말로 설명하고 추천을 받아 보세요.</div>

        <template v-if="result">
          <div class="lead">
            <div class="lead__text">
              <span class="chip accent">{{ PRED_KO[result.method] }}</span>
              <h2>{{ result.media[0].mda }}부터 쓰는 게 좋아요</h2>
              <p v-if="result.neighbors.supported && Math.abs(result.neighbors.lift_pp) >= 0.5">
                같은 상품으로 보이는 과거 광고가 있어서, 그 성과로 예측을 {{ result.neighbors.lift_pp > 0 ? '+' : '' }}{{ result.neighbors.lift_pp }}%p 보정했어요.
              </p>
              <p v-else-if="result.neighbors.supported">비슷한 과거 광고가 있지만 같은 조건의 평균과 성과가 비슷해서, 예측은 거의 그대로예요.</p>
              <p v-else>아주 비슷한 과거 광고는 없어서, 같은 조건의 평균에 가깝게 예측했어요. 범위가 넓은 이유예요.</p>
            </div>
            <button class="btn" type="button" @click="askWhy">예측 방식 묻기</button>
          </div>

          <div v-if="story" class="card story">
            <p class="small muted">
              <span class="chip" :class="story.explanation_source === 'llm' ? 'good' : 'warn'">
                {{ story.explanation_source === 'llm' ? 'LLM 설명 · 숫자 확인됨' : '기본 설명' }}
              </span>
              <template v-if="story.rejected_numbers.length"> LLM 설명에 계산에 없는 숫자({{ story.rejected_numbers.join(', ') }})가 있어서 바꿨어요.</template>
            </p>
            <p class="story__text">{{ story.explanation }}</p>
          </div>
          <p v-for="n in result.assumptions" :key="n" class="notice">{{ n }}</p>

          <div class="top3">
            <article v-for="m in top" :key="m.mda" class="tile pick">
              <div class="pick__head">
                <span class="rank">{{ m.rank }}</span>
                <span class="mda">{{ m.mda }}</span>
              </div>
              <p class="pick__value">{{ value(m) }}</p>
              <p class="small">80% 범위 {{ value(m, '_lo') }} ~ {{ value(m, '_hi') }}</p>
              <dl>
                <div><dt>최선일 확률</dt><dd>{{ pct(m.p_best, 0) }}</dd></div>
                <div><dt>{{ goalKey === 'cvr' ? '1000원당 전환' : '예측 CVR' }}</dt><dd>{{ goalKey === 'cvr' ? num(m.eff) : pct(m.cvr) }}</dd></div>
                <div><dt>첫날 예산</dt><dd>{{ m.share }}%<template v-if="m.budget"> · {{ won(m.budget) }}</template></dd></div>
              </dl>
            </article>
          </div>

          <div class="card">
            <div class="section-title">
              <h2>매체 12개 예측</h2>
              <p>
                막대는 80% 범위, 점은 예측값이에요. 첫날 예산은 각 매체가 최선일 확률로 나눴고(5% 미만은 제외),
                성과가 들어오면 매일 다시 나누는 걸 전제로 해요.
              </p>
            </div>
            <table>
              <thead><tr><th>순위</th><th>매체</th><th class="range-col">{{ result.goal_label }} · 80% 범위</th>
                <th class="num">예측</th><th class="num">최선일 확률</th><th class="num">첫날 예산</th></tr></thead>
              <tbody>
                <tr v-for="m in result.media" :key="m.mda">
                  <td>{{ m.rank }}</td>
                  <td><b>{{ m.mda }}</b></td>
                  <td class="range-col">
                    <div class="range">
                      <span class="range__bar" :style="{ left: bar(m).left, width: bar(m).width }" />
                      <span class="range__dot" :style="{ left: bar(m).point }" />
                    </div>
                  </td>
                  <td class="num">{{ value(m) }}</td>
                  <td class="num">{{ pct(m.p_best, 0) }}</td>
                  <td class="num">{{ m.share ? `${m.share}%` : '-' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div v-if="result.neighbors.items.length" class="card">
            <div class="section-title">
              <h2>근거: 이름이 비슷한 과거 광고</h2>
              <p>이 광고들이 같은 조건의 평균보다 잘 됐는지를 유사도만큼 반영했어요. 영향은 1위 매체 기준이에요.</p>
            </div>
            <table>
              <thead><tr><th>과거 광고</th><th class="num">유사도</th><th class="num">실제 CVR</th><th class="num">반영 비중</th><th class="num">평균 대비</th></tr></thead>
              <tbody>
                <tr v-for="n in result.neighbors.items" :key="n.name">
                  <td>{{ n.name }}</td>
                  <td class="num">{{ n.similarity.toFixed(3) }}</td>
                  <td class="num">{{ n.cvr != null ? pct(n.cvr) : '-' }}</td>
                  <td class="num">{{ pct(n.weight, 0) }}</td>
                  <td class="num" :class="n.lift_pp >= 0 ? 'up' : 'down'">{{ n.lift_pp >= 0 ? '+' : '' }}{{ n.lift_pp }}%p</td>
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
.ask { margin-bottom: var(--space-6); }
.ask__row { display: flex; gap: var(--space-2); align-items: stretch; }
.ask__row textarea { flex: 1; resize: vertical; }
.form-title { margin-bottom: var(--space-5); }

.lead {
  display: flex; justify-content: space-between; align-items: center; gap: var(--space-4);
  padding: var(--space-5) var(--space-6); border-radius: var(--radius-md); background: var(--bg-1); color: var(--on-dark);
}
.lead__text { display: grid; gap: var(--space-2); justify-items: start; }
.lead h2 { color: var(--white); font-size: 26px; }
.lead p { color: var(--on-dark-muted); font-size: var(--fs-small); }

.story { display: grid; gap: var(--space-3); margin: 0; }
.story__text { font-size: 15px; line-height: 1.75; }

.top3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-3); }
.pick { display: grid; gap: var(--space-2); }
.pick__head { display: flex; align-items: center; gap: var(--space-2); }
.rank {
  display: grid; place-items: center; width: 26px; height: 26px; border-radius: var(--radius-sm);
  background: var(--bg-1); color: var(--accent-1); font-weight: var(--fw-bold); font-size: 13px;
}
.mda { font-weight: var(--fw-bold); font-size: 16px; }
.pick__value { font-size: 36px; letter-spacing: var(--tracking-tight); line-height: 1.1; }
dl { display: grid; gap: var(--space-1); margin: var(--space-2) 0 0; }
dl div { display: flex; justify-content: space-between; font-size: var(--fs-small); }
dd { margin: 0; font-weight: var(--fw-medium); font-variant-numeric: tabular-nums; }

.range-col { width: 38%; }
.range { position: relative; height: 14px; background: var(--surface-muted); border-radius: 999px; }
.range__bar { position: absolute; top: 3px; height: 8px; border-radius: 999px; background: var(--accent-1); border: 1px solid var(--accent-2); }
.range__dot { position: absolute; top: 1px; width: 12px; height: 12px; margin-left: -6px; border-radius: 50%; background: var(--bg-1); }
.up { color: var(--accent-3); font-weight: var(--fw-medium); }
.down { color: var(--danger); }

@media (max-width: 1100px) { .top3 { grid-template-columns: minmax(0, 1fr); } }
</style>
