<script setup lang="ts">
import EmptyState from '../components/ui/EmptyState.vue'
</script>

<template>
  <main class="grid place-items-center min-h-dvh">
    <EmptyState title="找不到这个页面" text="链接可能已失效。">
      <RouterLink to="/" class="btn btn-primary">返回首页</RouterLink>
    </EmptyState>
  </main>
</template>
