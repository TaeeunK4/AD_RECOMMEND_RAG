import { createRouter, createWebHistory } from 'vue-router'
import RecommendView from './views/RecommendView.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: RecommendView, meta: { title: '집행 추천' } },
    { path: '/classify', component: () => import('./views/ClassifyView.vue'), meta: { title: '산업군 분류' } },
    { path: '/ask', component: () => import('./views/AskView.vue'), meta: { title: '분석 Q&A' } },
    { path: '/insights', component: () => import('./views/InsightsView.vue'), meta: { title: '분석 결과' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.afterEach((to) => {
  document.title = `${to.meta.title} · 광고 집행 추천`
})
