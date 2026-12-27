<script setup lang="ts">
import type { Component } from 'vue'
import { LoaderCircle } from '@lucide/vue'

withDefaults(defineProps<{
  variant?: 'primary' | 'base' | 'soft' | 'danger'
  size?: 'sm' | 'md' | 'lg'
  type?: 'button' | 'submit'
  icon?: Component
  busy?: boolean
  disabled?: boolean
}>(), { variant: 'base', size: 'md', type: 'button' })
</script>

<template>
  <button :type="type" class="btn" :class="['btn-' + variant, 'btn-' + size]"
    :aria-busy="busy || undefined" :disabled="disabled || busy">
    <LoaderCircle v-if="busy" class="turn" aria-hidden="true" />
    <component :is="icon" v-else-if="icon" aria-hidden="true" />
    <slot />
  </button>
</template>
