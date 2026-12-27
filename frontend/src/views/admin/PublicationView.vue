<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Check, Eye, RotateCcw, UploadCloud } from '@lucide/vue'
import { axes, keys, operations, type Policy, type TemplateRow } from '../../services/operations'
import { useWorkspace } from '../../stores/workspace'
import { blankContent, current, formatDate } from '../../utils/format'
import { confirmAction, notify, errorText } from '../../composables/feedback'
import UiButton from '../../components/ui/UiButton.vue'
import UiDialog from '../../components/ui/UiDialog.vue'
import ResumePaper from '../../components/resume/ResumePaper.vue'

const workspace=useWorkspace()
const route=useRoute()
const weights=computed(()=>route.path==='/admin/weights')
const rows=ref<TemplateRow[]>([])
const policies=ref<Policy[]>([])
const active=computed(()=>policies.value.find(p=>p.active))
const values=ref<number[]>([])
const sum=computed(()=>values.value.reduce((n,x)=>n+Math.round(Number(x)*100),0)/100)
const error=ref('')
const waiting=ref(false)
const busy=ref(false)
const visible=ref(false)
const template=ref<TemplateRow>()
const preview=computed(()=>workspace.primary ? current(workspace.primary).content : blankContent())
const unchanged=computed(()=>keys.every((k,i)=>active.value?.[k]===values.value[i]))
function reset(){if(active.value) values.value=keys.map(key=>active.value![key])}
async function load(){
  error.value=''
  waiting.value=true
  try{
    if(weights.value) { policies.value=await operations.weights(); reset() }
    else rows.value=await operations.templates()
  } catch(e) { error.value=errorText(e) }
  finally {waiting.value=false}
}
watch(weights,()=>{visible.value=false;void load()},{immediate:true})
function edit(row:TemplateRow) {
  template.value={...row}
  visible.value=true
}
async function change(action:()=>Promise<unknown>,success:string){
  busy.value=true
  try{
    await action()
    visible.value=false
    if(!weights.value) workspace.data.templates=await operations.enabledTemplates()
    await load()
    notify(success)
  }catch(e){notify(errorText(e),'error')}
  finally{busy.value=false}
}
async function publish(){
  const t=template.value
  if(!t) return
  const version=Math.max(...rows.value.filter(r=>r.code===t.code).map(r=>r.version))
  await change(()=>operations.publishTemplate(t.code,t.name.trim(),t.description.trim(),version),'模板版本已发布')
}
async function toggle(t:TemplateRow){
  const label=t.enabled?'停用':'启用'
  if(await confirmAction(label+'此模板？',t.name+' · V'+t.version+'，已保存的版本仍可查看和导出。',label))
    await change(()=>operations.toggle(t.id,!t.enabled),'已'+label)
}
async function confirmWeights(previous?:Policy){
  if(!active.value) return
  const base=active.value.version
  const label=previous ? '启用 V'+previous.version : '发布新版本'
  if(await confirmAction(label+'？','仅影响之后发起的分析，历史报告仍保留原始分数。',label)){
    await change(()=>previous?operations.activateWeights(previous.id,base):operations.publishWeights(base,values.value),'匹配权重已更新')
  }
}
</script>
<template>
  <div class="pile reveal">
    <div class="page-intro"><div><h2>{{ route.meta.title }}</h2>
      <p>{{ weights?'调整五项评分占比。岗位未明确要求的维度将自动排除。':'维护三种内置布局的名称和说明。发布前可以预览，历史简历保留原布局。' }}</p>
    </div></div>
    <div v-if="error" class="notice error">{{ error }}<button @click="load">重试</button></div>
    <div v-else-if="waiting" class="helper">正在读取版本…</div>
    <template v-else-if="weights && active">
      <form class="card padded stack" @submit.prevent="confirmWeights()">
        <div class="spread"><h3 class="section-title">评分占比 <span class="tag tag-primary">V{{ active.version }}</span></h3>
          <strong class="tag" :class="sum===100?'tag-success':'tag-warn'">合计 {{ sum }}%</strong></div>
        <div class="segments" aria-hidden="true"><span v-for="(v,i) in values" :key="i" :style="{width:Math.max(0,v)+'%'}" /></div>
        <div class="weight-fields">
          <label class="field" v-for="(k,i) in keys" :key="k">{{ axes[k] }} (%)
            <input class="control" type="number" v-model.number="values[i]" min="0" max="100" step="0.01" required />
          </label>
        </div>
        <div class="actions"><UiButton type="submit" variant="primary" :icon="UploadCloud" :busy="busy" :disabled="sum!==100||unchanged">发布新版本</UiButton>
          <UiButton :icon="RotateCcw" :disabled="busy||unchanged" @click="reset">撤销更改</UiButton>
          <p class="helper">合计需为 100%，最多保留两位小数。</p></div>
      </form>
      <section class="card padded"><h3 class="section-title">版本记录</h3>
        <div class="spread record" v-for="p in policies" :key="p.id">
          <div><strong>V{{ p.version }}</strong> <span class="helper">{{ formatDate(p.createdAt) }}</span>
            <p class="helper">{{ keys.map(k=>axes[k]+' '+p[k]+'%').join(' · ') }}</p></div>
          <span v-if="p.active" class="tag tag-success"><Check/> 生效中</span>
          <UiButton v-else size="sm" :disabled="busy" @click="confirmWeights(p)">启用此版</UiButton>
        </div>
      </section>
    </template>
    <section v-else class="template-grid">
      <div v-for="t in rows" :key="t.id" class="card stack padded">
        <button class="preview" :aria-label="'预览'+t.name" @click="edit(t)"><ResumePaper :content="preview" :outline="!workspace.primary" :template="t.code" miniature /></button>
        <div class="spread"><strong>{{ t.name }} · V{{ t.version }}</strong><span :class="['tag',t.enabled?'tag-success':'']">{{ t.enabled?'已启用':'已停用' }}</span></div>
        <p class="helper grow">{{ t.description }}</p>
        <div class="actions"><UiButton :icon="Eye" size="sm" variant="soft" @click="edit(t)">预览与发布</UiButton>
          <UiButton :disabled="busy" size="sm" @click="toggle(t)">{{ t.enabled?'停用':'启用' }}</UiButton></div>
      </div>
    </section>
    <UiDialog v-model="visible" title="预览与发布模板" :width="690" :busy="busy">
      <form id="template-form" v-if="template" class="stack" @submit.prevent="publish">
        <label class="field">模板名称<input data-autofocus class="control" v-model="template.name" maxlength="80" required /></label>
        <label class="field">适用说明<input class="control" v-model="template.description" maxlength="160" required /></label>
        <p class="helper">{{ workspace.primary?'用当前账号的默认简历预览。':'当前账号没有简历，灰线仅表示内容布局。' }} 发布会新增同布局版本并启用，不保存预览正文。</p>
        <div class="paper-preview"><ResumePaper :content="preview" :outline="!workspace.primary" :template="template.code" /></div>
      </form>
      <template #footer><UiButton :disabled="busy" @click="visible=false">取消</UiButton><UiButton variant="primary" type="submit" form="template-form" :busy="busy">发布并启用</UiButton></template>
    </UiDialog>
  </div>
</template>
<style scoped>
.template-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(265px,100%),1fr));gap:var(--gap)}
.preview,.paper-preview{background:var(--page);padding:16px;border-radius:10px;overflow:hidden;text-align:left}
.preview{height:175px;display:flex;justify-content:center;align-items:flex-start}
.preview :deep(.paper-size){width:135px;box-shadow:0 4px 18px #0f172a15;pointer-events:none}
.record{padding:17px 0;border-bottom:1px solid var(--border);flex-wrap:wrap}
.record:last-child{border:0;padding-bottom:0}
.weight-fields{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(125px,1fr))}
.segments{display:flex;gap:3px;overflow:hidden;border-radius:5px;height:10px;margin:10px 0 4px}
.segments span{background:#4f46e5;transition:width .2s}
.segments span:nth-child(2){background:#8b5cf6}.segments span:nth-child(3){background:#0284c7}
.segments span:nth-child(4){background:#0d9488}.segments span:last-child{background:#94a3b8}
</style>
