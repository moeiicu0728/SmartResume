<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, Eye, EyeOff, FlaskConical, LockKeyhole, Mail, UserRound } from '@lucide/vue'
import Brand from '../components/ui/Brand.vue'
import ModeBadge from '../components/layout/ModeBadge.vue'
import UiButton from '../components/ui/UiButton.vue'
import { mockMode } from '../services/platform'
import { useWorkspace } from '../stores/workspace'
import { errorText } from '../composables/feedback'
import { queryString } from '../utils/format'

const route = useRoute()
const router = useRouter()
const store = useWorkspace()
const register = computed(() => route.path === '/register')
const displayName = ref('')
const email = ref('')
const password = ref('')
const confirmation = ref('')
const reveal = ref(false)
const busy = ref(false)
const error = ref('')

watch(register, () => {
  password.value = ''
  confirmation.value = ''
  error.value = ''
  reveal.value = false
})

async function submit(demo = false) {
  if (busy.value) return
  error.value = ''
  if (!demo && register.value && password.value !== confirmation.value) {
    error.value = '两次输入的密码不一致'
    return
  }
  busy.value = true
  try {
    await store.signIn(demo ? { type: 'demo' } : {
      type: register.value ? 'register' : 'login', displayName: displayName.value, email: email.value, password: password.value,
    })
    const redirect = queryString(route.query.redirect)
    const safe = /^\/(?![\/\\])/.test(redirect) && router.resolve(redirect).meta.secured
    await router.replace(safe ? redirect : '/dashboard')
  } catch (e) {
    error.value = errorText(e)
  } finally { busy.value = false }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-cover">
      <Brand />
      <div class="auth-message">
        <h1>让每一份简历，<br />更接近<span>理想岗位。</span></h1>
        <p>从第一份简历到下一次面试，智历陪你做好准备。</p>
      </div>
      <div class="auth-art" aria-hidden="true"></div>
    </section>
    <section class="auth-panel">
      <div class="auth-nav">
        <Brand class="mobile-brand" />
        <ModeBadge />
      </div>
      <div class="form-area reveal">
        <h2>{{ register ? '创建你的账号' : '欢迎回来' }}</h2>
        <p class="muted intro">{{ register ? '注册智历，开始管理你的求职计划。' : '登录智历 SmartResume，继续你的求职计划。' }}</p>

        <form @submit.prevent="submit()">
          <label v-if="register" class="field">
            昵称
            <span class="control-wrap"><UserRound /><input v-model.trim="displayName" class="control" required autocomplete="nickname"
              maxlength="64" placeholder="怎么称呼你？" /></span>
          </label>
          <label class="field">
            邮箱地址
            <span class="control-wrap"><Mail /><input v-model.trim="email" class="control" required type="email"
              autocomplete="email" maxlength="254" placeholder="请输入邮箱地址" /></span>
          </label>
          <div class="field">
            <label for="password">密码</label>
            <div class="control-wrap">
              <LockKeyhole />
              <input id="password" v-model="password" class="control" required :type="reveal ? 'text' : 'password'"
                :autocomplete="register ? 'new-password' : 'current-password'" minlength="8" maxlength="72" placeholder="请输入至少 8 位密码" />
              <button type="button" class="icon-btn eye" :aria-label="reveal ? '隐藏密码' : '显示密码'" @click="reveal = !reveal">
                <EyeOff v-if="reveal" /><Eye v-else />
              </button>
            </div>
          </div>
          <label v-if="register" class="field">
            确认密码
            <span class="control-wrap"><LockKeyhole /><input v-model="confirmation" class="control" required type="password"
              autocomplete="new-password" maxlength="72" placeholder="再次输入密码" /></span>
          </label>
          <p v-if="error" role="alert" class="danger">{{ error }}</p>
          <p v-if="mockMode" class="helper hint">演示账号仅在当前标签页有效，请勿输入真实密码。</p>
          <UiButton type="submit" variant="primary" size="lg" :busy="busy">
            {{ register ? '注册并进入工作台' : '登录' }} <ArrowRight />
          </UiButton>
        </form>
        <p class="switch-line">
          {{ register ? '已有账号？' : '还没有账号？' }}
          <RouterLink :to="{ path: register ? '/login' : '/register', query: route.query }" class="text-btn">
            {{ register ? '去登录' : '立即注册' }}
          </RouterLink>
        </p>
        <template v-if="mockMode">
          <div class="or"><span></span>或<span></span></div>
          <UiButton :icon="FlaskConical" size="lg" class="w-full" :disabled="busy" @click="submit(true)">进入 Mock 演示工作台</UiButton>
        </template>
        <RouterLink v-if="store.ready" class="text-btn subtle back-to" to="/">返回当前工作区</RouterLink>
      </div>
      <footer><RouterLink to="/status">系统状态</RouterLink></footer>
    </section>
  </main>
</template>

<style scoped>
.auth-page { min-height: 100dvh; display: grid; grid-template-columns: .98fr 1.02fr; background: #fff; }
.auth-cover { isolation: isolate; position: relative; overflow: hidden; padding: clamp(34px, 4vw, 80px); background: #f0f1ff; }
.auth-message { margin-top: clamp(82px, 15vh, 210px); }
.auth-message h1 { font-size: clamp(34px, 3.15vw, 59px); line-height: 1.38; font-weight: 690; letter-spacing: -.045em; }
.auth-message span { color: var(--primary); }
.auth-message p { margin-top: 16px; font-size: 16px; color: #586384; }
.auth-art { position: absolute; z-index: -1; inset: auto 0 0; height: 55%; background: url('/brand/flight.webp') 79% center / cover no-repeat; mask-image: linear-gradient(transparent,black 26%); }
.auth-panel { min-height: 100dvh; display: flex; justify-content: center; align-items: center; position: relative; padding: 92px 36px 65px; }
.auth-nav { position: absolute; inset: 29px 36px auto; display: flex; align-items: center; justify-content: flex-end; }
.mobile-brand { display: none; }
.form-area { width: min(395px, 100%); }
.form-area h2 { font-size: 30px; font-weight: 660; margin-bottom: 8px; }
.intro { margin-bottom: 29px; }
.notice { margin-bottom: 20px; }
form { display: grid; gap: 17px; }
.field { font-size: 14px; }
.control-wrap { display: flex; align-items: center; position: relative; }
.control-wrap > svg { position: absolute; left: 14px; color: var(--quiet); }
.control-wrap input { height: 46px; padding: 0 43px; }
.eye { position: absolute; right: 6px; }
.hint { margin-top: -4px; font-size: 12px; }
.or { display: flex; align-items: center; gap: 15px; color: var(--muted); font-size: 12px; margin: 23px 0; }
.or span { flex: 1; border-top: 1px solid var(--border); }
.switch-line { margin-top: 16px; text-align: center; color: var(--muted); }
.switch-line a { font-size: 14px; }
.back-to { display: flex; margin-top: 12px; }
footer { position: absolute; inset: auto 0 22px; text-align: center; font-size: 12px; color: var(--muted); }
footer a:hover { color: var(--primary); }
@media (max-width: 880px) {
  .auth-page { display: block; }
  .auth-cover { display: none; }
  .mobile-brand { display: inline-flex; }
  .auth-panel { padding-inline: 24px; }
  .auth-nav { justify-content: space-between; inset: 25px 24px auto; }
  .form-area h2 { font-size: 27px; }
}
</style>
