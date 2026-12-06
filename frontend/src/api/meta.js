/** /api/meta를 한 번만 불러 화면끼리 나눠 쓴다. */
import { ref } from 'vue'
import { api } from './client.js'

export const meta = ref(null)
export const metaError = ref(null)
let loading = null

export function loadMeta() {
  loading ??= api.meta()
    .then((m) => { meta.value = m })
    .catch((e) => { metaError.value = e.message; loading = null })
  return loading
}
