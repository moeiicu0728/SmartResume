<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElSwitch } from 'element-plus'
import 'element-plus/es/components/switch/style/css'
import { onBeforeRouteLeave } from 'vue-router'
import { BriefcaseBusiness, Save, ShieldCheck, UserRound } from '@lucide/vue'
import { useWorkspace } from '../stores/workspace'
import { parseTags, styleOptions } from '../utils/format'
import { confirmAction, errorText, notify } from '../composables/feedback'
import UiSelect from '../components/ui/UiSelect.vue'
import UiButton from '../components/ui/UiButton.vue'

import { api } from '../services/business'
import { mockMode } from '../services/platform'
const oldPassword = ref('')
const newPassword = ref('')
async function changePassword() {
  if (!oldPassword.value || newPassword.value.length < 8) return
  try {
    await api('/me/password','PUT',{oldPassword:oldPassword.value,newPassword:newPassword.value})
    window.location.replace('/login')
  } catch (e) { notify(errorText(e),'error') }
}
async function upload(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  try { await workspace.run({type:'avatar', file}); notify('头像已更新') }
  catch (e) { notify(errorText(e),'error') }
  finally { input.value = '' }
}
const workspace = useWorkspace()
const profile = computed(() => workspace.data.user)
function snapshot() {
  const p = workspace.data.preferences
  return { name: profile.value.displayName, cities: p.cities.join('、'), roles: p.roles.join('、'),
    directions:(p.directions||[]).join('、'),salary:p.expectedSalary||0,workType:p.workType||'不限',
    style: p.writingStyle, memory: p.memoryEnabled, external:p.externalAiEnabled }
}
const form = ref(snapshot())
const dirty = computed(() => JSON.stringify(form.value) !== JSON.stringify(snapshot()))
const error = ref('')
const busy = ref(false)
function reset() {
  form.value = snapshot()
  error.value = ''
}
onBeforeRouteLeave(() => !dirty.value || confirmAction('放弃设置更改？', '离开后未保存的设置将丢失。', '放弃更改', true))
async function forget() {
  if (!await confirmAction('清除全部助手记忆？','删除已保存的求职偏好，关闭偏好记忆，重置所有会话的摘要、任务上下文和已选材料。历史消息仍可查看，外部模型授权不变。','清除记忆',true)) return
  busy.value=true
  try {
    await workspace.run({type:'forgetMemory'})
    reset()
    notify('已清除助手记忆')
  } catch(e) { error.value=errorText(e) }
  finally { busy.value=false }
}
async function save() {
  const directions=parseTags(form.value.directions)
  const roles = parseTags(form.value.roles)
  const cities = parseTags(form.value.cities)
  if (!form.value.name.trim()) { error.value = '昵称不能为空'; return }
  if (roles.length > 8 || cities.length > 8 || directions.length>8 || [...roles, ...cities,...directions].some(v => v.length > 32)) {
    error.value = '岗位、城市和技术方向各可设置 8 项，每项最多 32 个字符'
    return
  }
  if (!dirty.value || busy.value) return
  busy.value = true
  try {
    await workspace.run({ type: 'account', displayName: form.value.name,
      preferences: { roles, cities, directions,expectedSalary:Number(form.value.salary)||0,workType:form.value.workType, memoryEnabled: form.value.memory, writingStyle: form.value.style, externalAiEnabled: form.value.external } })
    reset()
    notify('已保存个人设置')
  } catch (e) { error.value = errorText(e) }
  finally { busy.value = false }
}
</script>

<template>
  <form class="pile reveal settings" @submit.prevent="save">
    <div class="page-intro">
      <div><h2>个人设置</h2><p>管理你的资料、求职偏好与隐私选项。</p></div>
    </div>
    <section class="card padded" @input="error = ''">
      <h3 class="section-title inline"><UserRound />基本信息</h3>
      <div class="identity inline">
        <img v-if="profile.avatar" class="avatar" :src="profile.avatar" alt="" />
        <span v-else class="avatar">{{ profile.displayName.slice(0,1) }}</span>
        <label v-if="!mockMode" class="btn btn-sm">更换头像<input type="file" class="sr-only" accept="image/png,image/jpeg" @change="upload" /></label>
        <div><strong>{{ profile.displayName }}</strong><p class="helper">{{ profile.role === 'ADMIN' ? '管理员' : '求职者' }}</p></div>
      </div>
      <div class="form-grid">
        <label class="field">昵称<input v-model="form.name" class="control" maxlength="64" required placeholder="填写你的昵称" /></label>
        <label class="field">登录邮箱<input :value="profile.email" class="control" readonly /></label>
      </div>
    </section>
    <section class="card padded" @input="error = ''">
      <h3 class="section-title inline"><BriefcaseBusiness />求职偏好</h3>
      <div class="form-grid">
        <label class="field">目标岗位<input v-model="form.roles" class="control" maxlength="300" placeholder="输入目标岗位" />
          <span class="helper">多个岗位用顿号或逗号分隔</span></label>
        <label class="field">意向城市<input v-model="form.cities" class="control" maxlength="300" placeholder="输入期望工作城市" />
          <span class="helper">多个城市用顿号或逗号分隔</span></label>
        <template v-if="!mockMode">
          <label class="field">期望月薪（元）<input v-model.number="form.salary" type="number" min="0" max="1000000" step="1" class="control" />
            <span class="helper">填 0 表示不限</span></label>
          <label class="field">技术方向<input v-model="form.directions" class="control" maxlength="300" placeholder="如 Java、数据分析" />
            <span class="helper">多个方向用顿号或逗号分隔</span></label>
          <label class="field">工作性质<UiSelect v-model="form.workType" label="工作性质">
            <option v-for="item in ['不限','全职','实习','兼职','远程','灵活就业']" :key="item">{{ item }}</option>
          </UiSelect></label>
        </template>
        <label class="field">默认润色风格<UiSelect v-model="form.style" label="默认润色风格">
          <option v-for="style in styleOptions" :key="style">{{ style }}</option>
        </UiSelect></label>
      </div>
    </section>
    <section class="card padded">
      <h3 class="section-title inline"><ShieldCheck />隐私与助手</h3>
      <div class="spread setting">
        <div><h4>允许助手参考求职偏好</h4><p class="helper">保存设置后生效。开启时用于岗位排序与润色，关闭后保留设置，助手不再读取。</p></div>
        <ElSwitch v-model="form.memory" aria-label="允许助手参考求职偏好" />
      </div>
      <div class="spread setting">
        <div><h4>外部模型访问</h4><p class="helper">自动规划可发送脱敏问题、会话摘要和已授权偏好。期望薪资只在本地排序使用。</p></div>
        <ElSwitch v-if="!mockMode" v-model="form.external" aria-label="允许外部模型访问" /><span v-else class="tag">已关闭</span>
      </div>
      <div v-if="!mockMode" class="spread setting">
        <div><h4>清除助手记忆</h4><p class="helper">移除求职偏好并重置所有会话上下文，保留历史消息、简历与报告。</p></div>
        <UiButton :disabled="busy || dirty" @click="forget">清除记忆</UiButton>
      </div>
    </section>
    <div v-if="error" class="notice error" role="alert">{{ error }}</div>
    <footer class="actions">
      <UiButton :disabled="!dirty || busy" @click="reset">撤销修改</UiButton>
      <UiButton variant="primary" type="submit" :icon="Save" :busy="busy" :disabled="!dirty">保存设置</UiButton>
    </footer>
  </form>
  <form v-if="!mockMode" class="settings card padded stack mt-5" @submit.prevent="changePassword">
    <h3 class="section-title">更改登录密码</h3>
    <div class="form-grid">
      <label class="field">原密码<input v-model="oldPassword" type="password" autocomplete="current-password" class="control" required /></label>
      <label class="field">新密码<input v-model="newPassword" class="control" type="password" autocomplete="new-password" minlength="8" maxlength="72" required /></label>
    </div>
    <UiButton type="submit" :disabled="dirty">修改密码并重新登录</UiButton>
  </form>
</template>

<style scoped>
.settings { max-width: 1000px; margin-inline: auto; }
.section-title { margin-bottom: 19px; }
.section-title svg { color: var(--primary); }
.identity { gap: 13px; margin-bottom: 21px; }
.identity strong { font-size: 16px; overflow-wrap: anywhere; }
.avatar { width: 53px; height: 53px; border-radius: 50%; flex-shrink: 0; object-fit: cover; display: grid; place-items: center; font-size: 22px; color: var(--primary); background: var(--tint); }
input[readonly] { background: var(--page); color: var(--muted); }
.setting :deep(.el-switch), .setting .tag { flex-shrink: 0; }
.setting + .setting { margin-top: 16px; border-top: 1px solid var(--line); padding-top: 16px; }
.setting h4 { font-weight: 570; margin-bottom: 4px; }
footer { justify-content: flex-end; }
@media (max-width: 640px) {
  .form-grid { grid-template-columns: minmax(0,1fr); }
}
</style>
