<script setup>
import { onMounted } from 'vue'
import { loadMeta, meta, metaError } from './api/meta.js'

const links = [
  { to: '/', label: '집행 추천' },
  { to: '/classify', label: '산업군 분류' },
  { to: '/ask', label: '분석 Q&A' },
  { to: '/insights', label: '분석 결과' },
]
onMounted(loadMeta)
</script>

<template>
  <header class="top">
    <div class="top-in">
      <RouterLink to="/" class="brand"><span class="dot" />광고 집행 추천</RouterLink>
      <nav>
        <RouterLink v-for="l in links" :key="l.to" :to="l.to" class="nav">{{ l.label }}</RouterLink>
      </nav>
      <span v-if="meta" class="chip" :class="meta.llm_enabled ? 'good' : ''">
        {{ meta.llm_enabled ? 'LLM 연결됨' : 'LLM 없이 동작 중' }}
      </span>
    </div>
  </header>
  <div v-if="metaError" class="page"><p class="error">{{ metaError }}</p></div>
  <div v-else-if="meta && !meta.ready" class="page">
    <p class="notice">학습 결과가 없습니다. 백엔드 폴더에서 <code>python manage.py bootstrap</code>을 먼저 실행해 주세요.</p>
  </div>
  <RouterView />
</template>

<style scoped>
.top { background: #fff; border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 10; }
.top-in { max-width: 1180px; margin: 0 auto; padding: 0 24px; height: 60px; display: flex; align-items: center; gap: 28px; }
.brand { font-weight: 800; text-decoration: none; display: flex; align-items: center; gap: 8px; letter-spacing: -0.02em; }
.dot { width: 10px; height: 10px; border-radius: 3px; background: var(--accent); }
nav { display: flex; gap: 4px; flex: 1; }
.nav { text-decoration: none; color: var(--ink-2); padding: 8px 12px; border-radius: 8px; font-size: 14px; font-weight: 500; }
.nav:hover { background: var(--bg); }
.nav.router-link-exact-active { color: var(--accent-ink); background: var(--accent-soft); font-weight: 700; }
</style>
