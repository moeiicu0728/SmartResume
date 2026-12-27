<script setup lang="ts">
import { FlaskConical } from '@lucide/vue'
import { ref } from 'vue'
import { mockMode } from '../../services/platform'
import UiDialog from '../ui/UiDialog.vue'
import UiButton from '../ui/UiButton.vue'

const open = ref(false)
</script>

<template>
  <template v-if="mockMode">
    <button type="button" class="mock-badge" title="查看 Mock 演示说明" @click="open = true">
      <FlaskConical aria-hidden="true" /><span>Mock <span class="mode-word">演示</span></span>
    </button>
    <UiDialog v-model="open" title="Mock 演示模式">
      <div class="stack mode-explain">
        <p>你在体验智历的前端交互。账号、岗位和分析结果使用独立模拟服务，页面不会调用真实 AI。</p>
        <p>修改仅保存在当前标签页，关闭标签页后可能丢失。请使用示例信息，避免填写真实密码或个人资料。</p>
        <p>上传只读取文件名、类型和大小，不解析文件正文。系统状态页仍然连接本机真实服务。</p>
      </div>
      <template #footer>
        <UiButton variant="primary" @click="open = false">知道了</UiButton>
      </template>
    </UiDialog>
  </template>
</template>

<style scoped>
.mock-badge { display: inline-flex; align-items: center; justify-content: center; border: 1px solid #f6dfb3; color: #975807; background: #fffaee; font-size: 12px; font-weight: 550; border-radius: 7px; gap: 5px; white-space: nowrap; padding: 3px 9px; }
.mock-badge:hover { background: #fef3d7; }
.mock-badge svg { width: 13px; height: 13px; }
.mode-explain { color: var(--soft-ink); line-height: 1.85; }
@media (max-width: 500px) {
  .mode-word { display: none; }
  .mock-badge { gap: 3px; padding: 3px 6px; }
}
</style>
