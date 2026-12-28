<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { KeyRound, ShieldCheck, PlugZap } from '@lucide/vue'
import { chatModel, providers, type ChatSettings, type ChatForm } from '../services/chatModel'
import { errorText, notify } from '../composables/feedback'
import { useWorkspace } from '../stores/workspace'
import UiDialog from './ui/UiDialog.vue'
import UiButton from './ui/UiButton.vue'
import UiSelect from './ui/UiSelect.vue'

const workspace = useWorkspace()
const open = ref(false)
const busy = ref('')
const saved = ref<ChatSettings>()
const form = ref<ChatForm>({ provider: 'DEEPSEEK', model: '', apiKey: '', authorized: false })
const error = ref(''), tested = ref(false), removing = ref(false)
const service = computed(() => providers.find(p => p.id === form.value.provider)!)
const reuse = computed(() => saved.value?.configured && saved.value.provider === form.value.provider)
const valid = computed(() => !!form.value.model.trim() && (form.value.apiKey.trim().length >= 8 ||
  (!form.value.apiKey && reuse.value)))
watch(open, visible => {
  if (!visible) {
    form.value.apiKey = ''
    removing.value = tested.value = false
  }
})
watch(form, () => { tested.value = false; error.value = '' }, { deep:true, flush:'sync' })
function changeService() {
  form.value.apiKey = form.value.model = ''
}
async function load() {
  open.value = true
  saved.value = undefined
  busy.value = 'load'
  error.value = ''
  try {
    const data = await chatModel.read()
    saved.value = data
    form.value = { provider: data.provider ?? 'DEEPSEEK', model: data.model ?? '', apiKey: '', authorized: data.authorized }
  } catch (e) { error.value = errorText(e) }
  finally { busy.value = '' }
}
async function submit(action: 'test' | 'save' | 'remove') {
  if (busy.value || (action !== 'remove' && !valid.value)) return
  busy.value = action
  error.value = ''
  tested.value = false
  const payload = { ...form.value, model: form.value.model.trim(), apiKey: form.value.apiKey.trim() }
  try {
    if (action === 'test') {
      tested.value = (await chatModel.test(payload)).connected
      return
    }
    const data = action === 'remove' ? await chatModel.remove() : await chatModel.save(payload)
    workspace.setExternalAccess(data.authorized)
    open.value = false
    notify(action === 'remove' ? '已删除个人密钥并关闭外部访问' :
      data.authorized && data.enabled ? '已保存，可在求职助手中选择模型自动规划' : '已保存，外部模型访问未开启')
  } catch (e) { error.value = errorText(e) }
  finally { busy.value = '' }
}
</script>

<template>
  <UiButton :icon="KeyRound" @click="load">API 设置</UiButton>
  <UiDialog v-model="open" title="个人 API 设置" :width="496" :busy="!!busy">
    <p v-if="busy === 'load'" class="helper" role="status">正在读取配置…</p>
    <template v-else-if="saved">
      <div v-if="removing" class="helper">删除当前账号的模型和密钥，并关闭外部模型访问？已开始的请求可能继续执行。</div>
      <fieldset v-else :disabled="!!busy" class="model-form">
        <p class="helper">用于求职助手自动规划和报告建议。岗位评分仍使用本地模型。</p>
        <label class="field">服务商
          <UiSelect v-model="form.provider" label="服务商" @change="changeService">
            <option v-for="p in providers" :key="p.id" :value="p.id">{{ p.name }} · {{ p.host }}</option>
          </UiSelect>
        </label>
        <label class="field">模型名称
          <input v-model="form.model" class="control" autocomplete="off" maxlength="128" placeholder="填写服务商控制台中的模型 ID" />
        </label>
        <label class="field">API Key
          <input v-model="form.apiKey" class="control" type="password" autocomplete="new-password" maxlength="512"
            :placeholder="reuse ? '已加密保存，留空沿用原密钥' : '粘贴 ' + service.name + ' 的 API Key'" />
        </label>
        <div class="privacy"><ShieldCheck aria-hidden="true" />密钥按账号加密保存，不会回显。切换服务商需重新填写。</div>
        <label class="consent"><input v-model="form.authorized" type="checkbox" />
          <span>允许外部模型访问<small>授权后可发送脱敏问题、会话摘要及已授权偏好。连接测试只发送固定短句，调用可能产生费用。</small></span>
        </label>
        <p v-if="!saved.enabled" class="helper">管理员已暂停外部模型，可保存配置，暂时无法测试或调用。</p>
        <p v-if="tested" role="status" class="connected">连接成功，模型已响应。请保存配置使修改生效。</p>
      </fieldset>
    </template>
    <p v-if="error" class="failure" role="alert">{{ error }}</p>
    <template #footer>
      <template v-if="removing">
        <UiButton :disabled="!!busy" @click="removing=false">取消</UiButton>
        <UiButton variant="danger" :busy="busy==='remove'" @click="submit('remove')">确认删除</UiButton>
      </template>
      <template v-else-if="saved">
        <button v-if="saved.configured" class="remove" :disabled="!!busy" @click="removing=true">删除配置</button>
        <UiButton :icon="PlugZap" :disabled="!!busy || !valid || !saved.enabled || !form.authorized" :busy="busy==='test'" @click="submit('test')">测试连接</UiButton>
        <UiButton variant="primary" :disabled="!!busy || !valid" :busy="busy==='save'" @click="submit('save')">保存配置</UiButton>
      </template>
      <UiButton v-else :disabled="!!busy" @click="load">重新加载</UiButton>
    </template>
  </UiDialog>
</template>

<style scoped>
.model-form{display:grid;gap:15px;border:0;min-width:0;padding:0;margin:0}
.model-form :deep(.select-box),.model-form :deep(select){width:100%;min-width:0}
.consent,.privacy{display:flex;align-items:flex-start;gap:9px;font-size:14px}
.consent input{margin-top:4px;accent-color:var(--primary);width:16px;height:16px;flex:none}
.consent small,.privacy{display:flex;font-size:12px;line-height:1.65;color:var(--muted);margin-top:3px}
.privacy{margin-top:-7px;color:#475569}
.privacy svg{flex:none;width:16px;height:19px;color:var(--primary)}
.connected{font-size:13px;color:#047857}
.remove,.failure{font-size:13px;color:#be123c}
.failure{margin-top:12px}
.remove{margin-right:auto;white-space:nowrap}
@media(max-width:420px){.btn{font-size:12px;padding-inline:8px}.remove{font-size:12px}}
</style>
