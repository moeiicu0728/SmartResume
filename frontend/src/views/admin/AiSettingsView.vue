<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { BrainCircuit, Database, Info, RefreshCw, Search } from '@lucide/vue'
import { operations, scenarios, type Models, type Prompt, type LogPage, type Scenario } from '../../services/operations'
import { confirmAction, errorText, notify } from '../../composables/feedback'
import { formatDate } from '../../utils/format'
import UiButton from '../../components/ui/UiButton.vue'

const route=useRoute()
const section=computed(()=>route.path.split('/')[2])
const models=ref<Models>()
const runtime=computed(()=>models.value?.runtime)
const prompts=ref<Prompt[]>([])
const scenario=ref<Scenario>('intent_router')
const revisions=computed(()=>prompts.value.filter(p=>p.scenario===scenario.value))
const current=computed(()=>revisions.value.find(p=>p.active))
const draft=ref('')
const logs=ref<LogPage>()
const filters=ref({from:'',to:'',modelConfigId:'',traceId:'',resultCode:''})
const applied=ref({...filters.value})
const loading=ref(false)
const busy=ref(false)
const error=ref('')
const results:Record<string,string>={OK:'成功',CANCELLED:'已取消',TIMEOUT:'超时',FAILED:'失败'}
let fetchId=0
async function load(page=1){
  const id=++fetchId
  loading.value=true
  error.value=''
  try {
    if(section.value==='models') models.value=await operations.models()
    else if(section.value==='prompts') {
      prompts.value=await operations.prompts()
      draft.value=current.value?.body || ''
    }
    else logs.value=await operations.logs(applied.value,page)
  } catch(e){if(id===fetchId)error.value=errorText(e)}
  finally{if(id===fetchId)loading.value=false}
}
watch(scenario,()=>{draft.value=current.value?.body || ''})
watch(section,()=>void load(),{immediate:true})
async function mutate(label:string, action:()=>Promise<unknown>){
  if(!await confirmAction(label+'？','对新发起的请求生效，运行中的任务保留原配置。',label)) return
  busy.value=true
  try {
    await action()
    notify('设置已更新')
    await load()
  }catch(e){notify(errorText(e),'error')}
  finally {busy.value=false}
}
function search(){applied.value={...filters.value};void load()}
function reset(){filters.value={from:'',to:'',modelConfigId:'',traceId:'',resultCode:''};search()}
</script>
<template>
  <div class="pile reveal">
    <div class="page-intro">
      <div><h2>{{ route.meta.title }}</h2>
        <p v-if="section==='models'">查看部署环境中的模型，管理用户授权后的外部对话调用。</p>
        <p v-else-if="section==='prompts'">为模型补充场景偏好。权限、事实核验和工具预算由系统控制。</p>
        <p v-else>按 UTC 日期查询模型服务调用。仅记录用量、耗时和请求标识，不展示用户正文。</p>
      </div>
      <UiButton :icon="RefreshCw" :busy="loading" @click="load()">刷新</UiButton>
    </div>
    <div v-if="error" class="notice error">{{ error }}<button @click="load()">重试</button></div>
    <div v-else-if="loading" class="helper">正在加载…</div>
    <template v-else-if="section==='models' && runtime && models">
      <div class="twins">
        <section class="card padded stack">
          <div class="spread"><h3 class="inline section-title"><BrainCircuit/> 对话模型</h3>
            <span v-if="runtime.mode==='mock'" class="tag tag-warn">Mock 测试</span>
            <span v-else :class="['tag',runtime.configured?'tag-success':'tag-warn']">{{ runtime.configured?'已配置':'未配置' }}</span></div>
          <strong>{{ runtime.chat || '未指定对话模型' }}</strong>
          <p class="helper">服务地址、模型名和密钥由 AI 服务的环境变量管理。配置状态不代表供应商可用性。</p>
        </section>
        <section class="card padded stack">
          <div class="spread"><h3 class="inline section-title"><Database/> 向量模型</h3>
            <span :class="['tag',runtime.localInstalled?'tag-success':'tag-warn']">{{ runtime.localInstalled?'文件已就绪':'本地文件缺失' }}</span></div>
          <strong>{{ runtime.local }}</strong>
          <p class="helper">本地模型用于匹配和检索。{{ runtime.embedding?'远程索引模型为 '+runtime.embedding+'。':'当前未指定远程向量模型。' }}</p>
        </section>
      </div>
      <form class="card padded stack" @submit.prevent="mutate('保存模型参数',()=>operations.configure(models!.config))">
        <div class="spread"><h3 class="section-title">外部对话调用</h3><span class="tag">V{{ models.config.revision }}</span></div>
        <label class="inline"><input type="checkbox" v-model="models.config.enabled" />允许已授权用户使用自动规划与知识问答生成</label>
        <div class="twins">
          <label class="field">单次决策超时（秒）<input type="number" min="1" max="15" class="control" required v-model.number="models.config.timeoutSeconds" /></label>
          <label class="field">单次回复上限（token）<input type="number" min="128" max="512" class="control" required v-model.number="models.config.maxTokens" /></label>
        </div>
        <div class="actions"><UiButton type="submit" variant="primary" :busy="busy">保存模型参数</UiButton>
          <span class="helper">暂停外部对话后仍可使用本地工具。</span></div>
      </form>
    </template>
    <template v-else-if="section==='prompts'">
      <form class="card padded stack" @submit.prevent="mutate('发布提示词',()=>operations.publishPrompt(scenario,draft.trim(),current?.version||0))">
        <div class="spread">
          <label class="field">应用场景<select v-model="scenario" class="control">
            <option v-for="(label,key) in scenarios" :key="key" :value="key">{{ label }}</option>
          </select></label>
          <span class="tag tag-primary">{{ current?'生效版本 V'+current.version:'系统默认' }}</span>
        </div>
        <label class="field">补充提示词<textarea v-model="draft" class="control" required rows="5" maxlength="400" placeholder="填写该场景下的表述或规划偏好"></textarea></label>
        <div class="spread"><p class="helper">仅接受纯文本和场景变量 <code v-pre>{{scenario}}</code>。请勿填写个人资料、链接或密钥。</p><span class="helper">{{ draft.length }}/400</span></div>
        <div class="actions">
          <UiButton type="submit" variant="primary" :busy="busy" :disabled="!draft.trim()||current?.body===draft.trim()">发布并启用</UiButton>
          <UiButton v-if="current" :disabled="busy" @click="mutate('恢复系统默认',()=>operations.resetPrompt(current!.id))">恢复系统默认</UiButton>
        </div>
      </form>
      <section class="card padded stack"><h3 class="section-title">历史版本</h3>
        <p v-if="!revisions.length" class="helper">此场景尚未发布过补充提示词。</p>
        <article class="record" v-for="p in revisions" :key="p.id">
          <div class="spread"><strong>V{{ p.version }} · {{ formatDate(p.createdAt) }}</strong>
            <span v-if="p.active" class="tag tag-success">生效中</span>
            <UiButton v-else size="sm" :disabled="busy" @click="mutate('启用 V'+p.version,()=>operations.activatePrompt(p.id,current?.version||0))">启用此版</UiButton>
          </div>
          <p class="helper copy">{{ p.body }}</p>
        </article>
      </section>
    </template>
    <template v-else-if="section==='logs' && logs">
      <form class="card padded stack" @submit.prevent="search">
        <div class="filters">
          <label class="field">开始日期<input v-model="filters.from" type="date" class="control" :max="filters.to||undefined" /></label>
          <label class="field">结束日期<input v-model="filters.to" type="date" class="control" :min="filters.from||undefined" /></label>
          <label class="field">模型<select v-model="filters.modelConfigId" class="control"><option value="">全部模型</option>
            <option v-for="m in logs.models" :key="m.id" :value="m.id">{{ m.name }}</option></select></label>
          <label class="field">结果<select v-model="filters.resultCode" class="control"><option value="">全部结果</option>
            <option v-for="(result,k) in results" :key="k" :value="k">{{ result }}</option></select></label>
        </div>
        <div class="actions"><input v-model="filters.traceId" class="control trace" placeholder="输入完整 traceId" aria-label="请求追踪号" maxlength="36"
          pattern="[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}" />
          <UiButton type="submit" :icon="Search" variant="primary">查询</UiButton><UiButton @click="reset">清空筛选</UiButton></div>
      </form>
      <section class="card padded stack">
        <div class="spread"><h3 class="section-title">调用记录</h3><span class="helper">共 {{ logs.total }} 条</span></div>
        <p v-if="!logs.items.length" class="notice"><Info/> 暂无符合条件的外部对话调用。使用本地工具不会产生模型用量。</p>
        <div v-for="log in logs.items" :key="log.id" class="record call">
          <div><strong>{{ scenarios[log.operation] || log.operation }}</strong> <span class="tag" :class="log.resultCode==='OK'?'tag-success':'tag-warn'">{{ results[log.resultCode] }}</span>
            <p class="helper">{{ log.model||'未上报模型名' }} · {{ log.promptVersion?'提示词 V'+log.promptVersion:'默认提示词' }} · {{ formatDate(log.createdAt) }}</p></div>
          <div><strong>{{ log.durationMs }} ms</strong>
            <p class="helper">输入 {{ log.inputTokens??'—' }} / 输出 {{ log.outputTokens??'—' }} tokens</p></div>
          <button class="helper number" title="按请求号筛选" @click="filters.traceId=log.traceId;search()">{{ log.traceId }}</button>
        </div>
        <div v-if="logs.total>logs.size" class="actions">
          <UiButton size="sm" :disabled="logs.page<=1" @click="load(logs.page-1)">上一页</UiButton>
          <span>{{ logs.page }} / {{ Math.ceil(logs.total/logs.size) }}</span>
          <UiButton size="sm" :disabled="logs.page*logs.size>=logs.total" @click="load(logs.page+1)">下一页</UiButton>
        </div>
      </section>
    </template>
  </div>
</template>
<style scoped>
.twins,.filters,.call{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.filters{grid-template-columns:repeat(auto-fit,minmax(165px,1fr))}
.call{grid-template-columns:1.5fr 1fr 1fr;align-items:center}
.trace{flex:1 1 270px;min-width:0}
.copy,.number,.stack strong{overflow-wrap:anywhere}
.copy{white-space:pre-line;margin-top:8px}
.record{border-top:1px solid var(--border);padding-top:15px}
.number{text-align:left;color:var(--primary);font-family:monospace}
.inline svg{width:18px;color:var(--primary)}
@media(max-width:760px){.twins,.call{grid-template-columns:1fr}.call{gap:7px}.spread{flex-wrap:wrap}}
</style>
