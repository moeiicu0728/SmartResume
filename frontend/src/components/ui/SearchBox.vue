<script setup lang="ts">
import { Search, X } from '@lucide/vue'
const model = defineModel<string>({ required: true })
defineProps<{ placeholder: string }>()
</script>

<template>
  <div class="search-box">
    <Search aria-hidden="true" />
    <input v-model="model" class="control" :placeholder="placeholder" :aria-label="placeholder" autocomplete="off" />
    <button v-if="model" type="button" class="icon-btn" aria-label="清空搜索" @click="model = ''"><X /></button>
  </div>
</template>
