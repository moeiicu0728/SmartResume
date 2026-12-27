<script setup lang="ts">
import { computed, ref, watch, defineAsyncComponent } from 'vue'
import { useRoute } from 'vue-router'
import { Plus, Pencil, Users, BriefcaseBusiness, FileText, WholeWord, UserCheck } from '@lucide/vue'
import { api, all } from '../../services/business'
import { useWorkspace } from '../../stores/workspace'
import { confirmAction, notify, errorText } from '../../composables/feedback'
import { parseTags } from '../../utils/format'
import UiDialog from '../../components/ui/UiDialog.vue'
import SearchBox from '../../components/ui/SearchBox.vue'
import Pager from '../../components/ui/Pager.vue'
import UiButton from '../../components/ui/UiButton.vue'

interface Row {
  id: string; title?: string; company?: string; city?: string; salary?: string; description?: string
  industry?: string; scale?: string; degree?: string; experienceMonths?: number; majors?: string[]; skills?: string[]; bonus?: string[]
  displayName?: string; role?: string; email?: string; status?: string; revision?: number
  canonicalName?: string; aliases?: string[]; category?: string; enabled?: boolean
}
const ActivityPanel=defineAsyncComponent(()=>import('./ActivityPanel.vue'))
const route = useRoute()
const store = useWorkspace()
const key = computed(() => route.path.split('/')[2] || 'stats')
const stats = ref<Record<string,number>>({})
const metrics = [
  ['users','注册用户',Users], ['activeUsers','启用账号',UserCheck], ['resumes','在用简历',FileText],
  ['jobs','已发布岗位',BriefcaseBusiness], ['skills','启用技能',WholeWord],
] as const
const rows = ref<Row[]>([])
const query = ref('')
const page=ref(1)
watch(key,()=>{query.value='';page.value=1;dialog.value=false})
watch(query,()=>{page.value=1})
const shown = computed(() => rows.value.filter(r => Object.values(r).join(' ').toLowerCase().includes(query.value.trim().toLowerCase())))
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const dialog = ref(false)
const draft = ref<Row>({id:''})
const tags = ref('')
const bonus = ref('')
const majors = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (key.value === 'stats') stats.value = await api('/admin/stats')
    else rows.value = await all<Row>('/admin/' + key.value)
  } catch (e) { error.value = errorText(e) }
  finally { loading.value = false }
}
watch(key,load,{ immediate:true })
function open(row?:Row) {
  draft.value = row ? {...row} : {id:'',status:'DRAFT',enabled:true}
  bonus.value = row?.bonus?.join('、') || ''
  tags.value = (row?.skills || row?.aliases?.filter(a => a !== row.canonicalName?.toLowerCase()) || []).join('、')
  majors.value = row?.majors?.join('、') || ''
  dialog.value = true
}
async function save() {
  const r = draft.value
  const body = key.value === 'skills' ? {
    canonicalName:r.canonicalName,category:r.category,aliases:parseTags(tags.value),enabled:r.enabled,
  } : {
    title:r.title,company:r.company,city:r.city,salary:r.salary,description:r.description,industry:r.industry,
    scale:r.scale,degree:r.degree,experienceMonths:r.experienceMonths,majors:parseTags(majors.value),
    skills:parseTags(tags.value),bonus:parseTags(bonus.value),revision:r.revision,status:r.status,
  }
  await mutate('/admin/'+key.value+(r.id?'/'+r.id:''),r.id?'PATCH':'POST',body)
}
async function mutate(path:string,method:string,body:unknown) {
  if (busy.value) return
  busy.value = true
  try {
    await api(path,method,body)
    dialog.value = false
    notify('变更已保存')
    await load()
  } catch (e) { notify(errorText(e),'error') }
  finally { busy.value = false }
}
function action(r:Row) {
  return key.value==='users' ? (r.status==='ACTIVE'?'停用':'启用') : (r.status==='PUBLISHED'?'下架':'发布')
}
async function toggle(r:Row) {
  if (!await confirmAction('确认'+action(r)+'？',r.email || r.title || '',action(r))) return
  const user = key.value==='users'
  const status = user ? (r.status==='ACTIVE'?'DISABLED':'ACTIVE') : (r.status==='PUBLISHED'?'ARCHIVED':'PUBLISHED')
  await mutate('/admin/'+key.value+'/'+r.id+'/status',user?'PATCH':'PUT',{status,revision:r.revision})
}
const labels:Record<string,string> = {ACTIVE:'已启用',DISABLED:'已停用',PUBLISHED:'已发布',DRAFT:'草稿',ARCHIVED:'已下架'}
</script>
<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>{{ route.meta.title }}</h2><p>管理中心 · {{ key==='stats'?'当前平台数据':'共 '+shown.length+' 条' }}</p></div>
      <div v-if="key!=='stats'" class="actions">
        <SearchBox v-model="query" placeholder="搜索当前列表" />
        <UiButton v-if="key!=='users'" variant="primary" :icon="Plus" @click="open()">新增{{ key==='skills'?'技能':'岗位' }}</UiButton>
      </div>
    </div>
    <div v-if="error" class="notice error">{{ error }} <button @click="load">重试</button></div>
    <div v-else-if="loading" class="helper">正在加载…</div>
    <div v-else-if="key==='stats'" class="metrics">
      <article v-for="[field,label,Icon] in metrics" :key="field" class="card padded stack">
        <span class="helper inline"><component :is="Icon" />{{ label }}</span><strong>{{ stats[field] }}</strong>
      </article>
    </div>
    <section v-else class="card padded">
      <p v-if="!shown.length" class="helper">没有符合条件的记录</p>
      <div v-for="r in shown.slice((page-1)*20,page*20)" :key="r.id" class="spread row">
        <div class="grow min-w-0">
          <strong>{{ r.displayName || r.title || r.canonicalName }}</strong>
          <p class="helper">{{ r.email || [r.company,r.city,r.category,r.aliases?.join('、')].filter(Boolean).join(' · ') }}
            {{ r.role && (r.role==='ADMIN'?'管理员':'求职者') }}</p>
        </div>
        <span class="tag">{{ r.status ? labels[r.status] : r.enabled?'已启用':'已停用' }}</span>
        <UiButton v-if="key!=='users'" size="sm" :icon="Pencil" @click="open(r)">编辑</UiButton>
        <UiButton v-if="key!=='skills'" variant="soft" size="sm" :disabled="busy || (key==='users' && r.id===store.data.user.id)" @click="toggle(r)">{{ action(r) }}</UiButton>
      </div>
      <Pager v-model="page" :total="shown.length" :size="20"/>
    </section>
    <ActivityPanel v-if="key==='stats' && !loading && !error"/>
    <UiDialog v-model="dialog" :busy="busy" :title="(draft.id?'编辑':'新增')+(key==='skills'?'技能':'岗位')" :width="560">
      <form class="stack" @submit.prevent="save">
        <template v-if="key==='skills'">
          <label class="field">规范名<input v-model.trim="draft.canonicalName" class="control" required maxlength="80" /></label>
          <label class="field">分类<input v-model.trim="draft.category" class="control" required maxlength="64" /></label>
          <label class="field">别名（顿号分隔）<input v-model="tags" class="control" /></label>
          <label class="inline"><input v-model="draft.enabled" type="checkbox" />启用技能</label>
        </template>
        <template v-else>
          <label class="field">岗位名称<input v-model.trim="draft.title" class="control" required maxlength="128" /></label>
          <div class="form-grid">
            <label class="field">公司<input v-model.trim="draft.company" class="control" maxlength="128" /></label>
            <label class="field">城市<input v-model.trim="draft.city" class="control" maxlength="64" /></label>
            <label class="field">薪资<input v-model.trim="draft.salary" class="control" maxlength="48" /></label>
            <label class="field">学历<input v-model.trim="draft.degree" class="control" maxlength="32" /></label>
            <label class="field">行业<input v-model.trim="draft.industry" class="control" maxlength="64" /></label>
            <label class="field">企业规模<input v-model.trim="draft.scale" class="control" maxlength="48" /></label>
            <label class="field">经验（月）<input v-model.number="draft.experienceMonths" type="number" min="0" max="1200" class="control" /></label>
            <label class="field">专业<input v-model="majors" class="control" /></label>
          </div>
          <label class="field">必备技能（词典名称，顿号分隔）<input v-model="tags" class="control" /></label>
          <label class="field">优先技能（权重为必备项的一半）<input v-model="bonus" class="control" /></label>
          <label class="field">职位描述<textarea v-model.trim="draft.description" class="control" required rows="4" maxlength="20000" /></label>
          <label class="field">状态<select v-model="draft.status" class="control"><option value="DRAFT">草稿</option><option value="PUBLISHED">发布</option><option value="ARCHIVED">下架</option></select></label>
        </template>
        <UiButton :busy="busy" type="submit" variant="primary">保存</UiButton>
      </form>
    </UiDialog>
  </div>
</template>
<style scoped>
.metrics { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:var(--gap) }
.metrics strong {font-size:30px}
.row {padding:16px 0; flex-wrap:wrap; gap:12px; overflow-wrap:anywhere}
.row+.row {border-top:1px solid var(--line)}
.row .grow {flex-basis:200px}
</style>
