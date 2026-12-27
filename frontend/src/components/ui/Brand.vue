<template>
  <RouterLink to="/" class="product-brand" aria-label="智历 SmartResume 首页">
    <img src="/mark.svg" width="36" height="36" alt="" />
    <strong>智历</strong><span>SmartResume</span>
  </RouterLink>
</template>

<style scoped>
.product-brand { display: inline-flex; gap: 6px; align-items: center; color: var(--ink); white-space: nowrap; }
.product-brand img { width: 34px; height: 34px; margin-right: 3px; }
.product-brand strong { font-weight: 730; font-size: 21px; letter-spacing: -.8px; }
.product-brand span { font-weight: 640; font-size: 15px; letter-spacing: -.55px; transform: translateY(1px); }
</style>
