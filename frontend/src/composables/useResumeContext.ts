import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspace } from '../stores/workspace'
import { current, findVersion, hasEvidence, queryString } from '../utils/format'
import type { Report } from '../types/platform'

export function useResumeContext(kind?: Report['type']) {
  const route = useRoute()
  const router = useRouter()
  const workspace = useWorkspace()
  const pinned = computed(() => kind ? workspace.data.reports.find(
    item => item.id === queryString(route.query.report) && item.type === kind,
  ) : undefined)
  const selected = computed({
    get: () => pinned.value?.resumeId || queryString(route.query.resume) || workspace.primary?.id || '',
    set: (id: string) => {
      const job = queryString(route.query.job)
      router.replace({ path: route.path, query: { resume: id, job: job || undefined } })
    },
  })
  const resume = computed(() => workspace.data.resumes.find(r => r.id === selected.value))
  const version = computed(() => resume.value && findVersion(resume.value,
    pinned.value?.versionId || queryString(route.query.version)))
  const missing = computed(() => (!!route.query.report && !!kind && !pinned.value) ||
    !!selected.value && !version.value && !pinned.value)
  const old = computed(() => !resume.value || !version.value || current(resume.value).id !== version.value.id)
  const valid = computed(() => !!version.value && hasEvidence(version.value.content))
  function selectLatest() {
    const query = { resume: resume.value?.id || workspace.primary?.id, job: queryString(route.query.job) || undefined }
    return router.replace({ path: route.path, query })
  }
  return { selected, resume, version, valid, old, missing, pinned, selectLatest }
}
