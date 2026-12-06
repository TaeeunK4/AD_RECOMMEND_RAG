<script setup>
/** 왼쪽 올리브 사이드바(소개 · 메뉴 · 상태) + 오른쪽 본문. */
import { onMounted } from 'vue'
import { loadMeta, meta, metaError } from './api/meta.js'
import { LABEL } from './format.js'

const MENUS = [
  { to: '/', label: '집행 추천', desc: '형태 · 매체 · 시간', icon: 'target' },
  { to: '/classify', label: '산업군 분류', desc: '광고명으로', icon: 'tag' },
  { to: '/ask', label: '분석 Q&A', desc: '근거 문서로 답변', icon: 'chat' },
  { to: '/insights', label: '분석 결과', desc: '검정 · 군집 · 모델', icon: 'chart' },
]
onMounted(loadMeta)
</script>

<template>
  <div class="layout">
    <aside class="side">
      <RouterLink to="/" class="brand" aria-label="처음으로">
        <svg class="brand__symbol" viewBox="0 0 32 32" aria-hidden="true">
          <path d="M6 24 13 15l5 5 8-11" /><path d="M20 9h6v6" />
        </svg>
        <span>광고 집행 추천</span>
      </RouterLink>

      <header class="intro">
        <h1>광고 집행, <em>데이터로</em> 고르기</h1>
        <p>광고 조건을 고르면 성과가 비슷한 광고 군집에서 가장 잘 될 광고 형태 · 매체 · 시작 시간을 골라 드려요.</p>
      </header>

      <nav aria-label="메뉴">
        <p class="label">메뉴</p>
        <ul class="modules">
          <li v-for="m in MENUS" :key="m.to">
            <RouterLink :to="m.to" class="module" exact-active-class="module--active">
              <svg class="module__icon" viewBox="0 0 30 30" aria-hidden="true">
                <g v-if="m.icon === 'target'"><circle cx="15" cy="15" r="10" /><circle cx="15" cy="15" r="5" /><circle cx="15" cy="15" r="1" /></g>
                <g v-else-if="m.icon === 'tag'"><path d="M4 15V5h10l12 12-10 10L4 15z" /><circle cx="10" cy="10" r="1.6" /></g>
                <path v-else-if="m.icon === 'chat'" d="M5 7h20v13H13l-6 5v-5H5z" />
                <g v-else><path d="M5 25h20" /><path d="M8 21v-7M14 21V8M20 21v-10" /></g>
              </svg>
              <span class="module__label">{{ m.label }}</span>
              <span class="module__desc">{{ m.desc }}</span>
            </RouterLink>
          </li>
        </ul>
      </nav>

      <footer class="status" aria-live="polite">
        <template v-if="meta">
          <p class="status__main">
            <span class="dot" :class="{ 'dot--on': meta.ready }" />
            {{ meta.ready ? '학습 결과 준비됨' : '학습 결과 없음' }}
          </p>
          <p v-if="meta.kept_variables.length">군집에 쓴 조건: {{ meta.kept_variables.map((v) => LABEL[v]).join(' · ') }}</p>
          <p class="status__main">
            <span class="dot" :class="{ 'dot--on': meta.llm_enabled }" />
            {{ meta.llm_enabled ? 'LLM 연결됨' : 'LLM 없이 동작 중' }}
          </p>
        </template>
        <p class="status__source">실제 광고 데이터와 같은 구조로 만든 가상 데이터예요.</p>
      </footer>
    </aside>

    <main class="main">
      <div v-if="metaError" class="page"><p class="error">{{ metaError }}</p></div>
      <div v-else-if="meta && !meta.ready" class="page">
        <p class="notice">학습 결과가 아직 없어요. backend 폴더에서 <code>python manage.py bootstrap</code>을 먼저 실행해 주세요.</p>
      </div>
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.layout { display: grid; grid-template-columns: var(--sidebar-width) minmax(0, 1fr); height: 100%; }
.main { min-width: 0; height: 100vh; overflow-y: auto; }

.side {
  position: sticky; top: 0; height: 100vh; overflow-y: auto;
  display: flex; flex-direction: column; gap: var(--space-8);
  padding: var(--space-8) var(--space-6); background: var(--bg-1); color: var(--on-dark);
}
.brand { display: inline-flex; align-items: center; gap: var(--space-3); color: var(--white); text-decoration: none; font-weight: var(--fw-bold); font-size: 15px; }
.brand__symbol { width: 22px; height: 22px; fill: none; stroke: var(--accent-1); stroke-width: 2.6; stroke-linecap: round; stroke-linejoin: round; }

.intro { display: grid; gap: var(--space-4); }
.intro h1 { color: var(--white); font-size: 34px; }
.intro em { font-style: normal; color: var(--accent-1); }
.intro p { color: var(--on-dark-muted); font-size: var(--fs-small); }

.label { margin-bottom: var(--space-3); font-size: var(--fs-caption); font-weight: var(--fw-medium); color: var(--on-dark-muted); }
.modules { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); padding: 0; margin: 0; list-style: none; }
.module {
  display: grid; justify-items: center; align-content: center; gap: var(--space-1);
  aspect-ratio: 1; padding: var(--space-2); border-radius: var(--radius-sm);
  background: var(--accent-3); color: var(--white); text-decoration: none; text-align: center;
  transition: background-color .15s, color .15s;
}
.module:hover, .module--active { background: var(--accent-1); color: var(--text-heading); }
.module__icon { width: 28px; height: 28px; margin-bottom: var(--space-1); fill: none; stroke: currentColor; stroke-width: 1.4; stroke-linejoin: round; stroke-linecap: round; }
.module__label { font-weight: var(--fw-medium); font-size: 13px; }
.module__desc { font-size: var(--fs-caption); opacity: .8; }

.status { display: grid; gap: var(--space-2); margin-top: auto; font-size: var(--fs-caption); color: var(--on-dark-muted); }
.status__main { display: flex; align-items: center; gap: var(--space-2); color: var(--on-dark); }
.status__source { opacity: .7; }
.dot { width: 7px; height: 7px; border-radius: 50%; background: var(--on-dark-muted); opacity: .5; }
.dot--on { background: var(--accent-1); opacity: 1; }

@media (max-width: 900px) {
  .layout { grid-template-columns: minmax(0, 1fr); height: auto; }
  .side { position: static; height: auto; gap: var(--space-5); padding: var(--space-5) var(--space-4); }
  .main { height: auto; overflow: visible; }
  .intro p, .label, .status__source { display: none; }
  .intro h1 { font-size: 24px; }
  .modules { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .module { aspect-ratio: auto; padding: var(--space-2); }
  .module__icon { width: 18px; height: 18px; margin: 0; }
  .module__desc { display: none; }
}
</style>
