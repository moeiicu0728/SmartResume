<script setup lang="ts">
import { computed } from 'vue'
import type { ResumeContent, TemplateId } from '../../types/platform'
import { dateRange } from '../../utils/format'

const props = defineProps<{ content: ResumeContent; template: TemplateId; miniature?: boolean; outline?: boolean }>()
const header = computed(() => props.content.basics)
const school = computed(() => props.content.education)
const sections = computed(() => [
  { name: '工作与实习经历', items: props.content.experiences },
  { name: '项目经历', items: props.content.projects },
])
</script>

<template>
  <div class="paper-size" :class="{ miniature }">
    <article :class="['resume-paper', template]">
      <header>
        <h2>{{ header.name || '姓名' }}</h2>
        <strong>{{ header.role || '求职意向' }}</strong>
        <div v-if="header.phone || header.email || header.city" class="contacts">
          <span v-for="item in [header.phone,header.email,header.city].filter(Boolean)" :key="item">{{ item }}</span>
        </div>
      </header>
      <div v-if="outline" class="paper-main outline-layout">
        <section v-for="title in ['个人简介','教育背景','工作与实习经历','项目经历','专业技能']" :key="title">
          <h3>{{ title }}</h3><i></i><i></i><i></i>
        </section>
      </div>
      <div v-else class="paper-main">
        <section v-if="header.summary">
          <h3>个人简介</h3>
          <p>{{ header.summary }}</p>
        </section>
        <section v-if="school.school || school.major || school.degree">
          <h3>教育背景</h3>
          <div class="paper-line"><h4>{{ school.school }}</h4><span>{{ dateRange(school.from, school.to) }}</span></div>
          <p>{{ [school.major,school.degree].filter(Boolean).join(' · ') }}</p>
        </section>
        <template v-for="group in sections" :key="group.name">
          <section v-if="group.items.length">
            <h3>{{ group.name }}</h3>
            <div v-for="item in group.items" :key="item.id" class="entry">
              <div class="paper-line"><h4>{{ item.title || '未命名' }}</h4><span>{{ dateRange(item.from, item.to) }}</span></div>
              <b>{{ item.subtitle }}</b>
              <p>{{ item.description }}</p>
            </div>
          </section>
        </template>
        <section v-if="content.skills.length"><h3>专业技能</h3><p>{{ content.skills.join('、') }}</p></section>
      </div>
    </article>
  </div>
</template>

<style scoped>
.paper-size { width: 100%; container-type: inline-size; background: white; }
.resume-paper { --doc: #4f46e5; --pad: 7cqw; padding-bottom: var(--pad); min-height: 141.4cqw; color: #293449; font-size: 2.18cqw; line-height: 1.68; word-break: break-word; }
.resume-paper header { padding: var(--pad) var(--pad) 3.8cqw; background: #f6f6ff; border-top: .85cqw solid var(--doc); }
.resume-paper h2 { font-size: 4.75cqw; color: var(--ink); font-weight: 700; line-height: 1.35; margin-bottom: .8cqw; }
.resume-paper header strong { font-size: 2.45cqw; font-weight: 590; color: var(--doc); }
.contacts { display: flex; gap: 1.1cqw 3.1cqw; flex-wrap: wrap; margin-top: 1.4cqw; font-size: 2cqw; }
.contacts span { overflow-wrap: anywhere; }
.paper-main { padding: 0 var(--pad); }
section { margin-top: 3.4cqw; }
.resume-paper h3 { display: flex; align-items: center; gap: 1cqw; font-size: 2.75cqw; color: var(--doc); font-weight: 680; margin-bottom: 1.25cqw; }
.resume-paper h3::after { content: ''; height: .18cqw; background: #e1e6f2; flex: 1; }
.paper-line { display: flex; align-items: baseline; justify-content: space-between; gap: 2cqw; }
.paper-line span { font-size: 1.94cqw; white-space: nowrap; color: #52627a; }
h4 { font-weight: 640; font-size: 2.4cqw; color: var(--ink); }
b { color: #41506a; font-weight: 530; }
p { white-space: pre-line; }
.entry + .entry { margin-top: 2.1cqw; }
.minimal { --doc: #15766f; }
.minimal header { border: none; text-align: center; background: #fff; padding-bottom: 1.8cqw; }
.minimal .contacts { justify-content: center; }
.minimal h3 { border-bottom: .24cqw solid var(--doc); padding-bottom: .55cqw; }
.minimal h3::after { display: none; }
.modern { --doc: #285092; }
.modern header { background: var(--doc); color: white; border: none; }
.modern header :is(h2,strong) { color: white; }
.modern h3 { border-left: .75cqw solid var(--doc); padding-left: 1cqw; }
.outline-layout i { display:block; height:1.15cqw; background:#e6e9f0; margin:1.8cqw 0; border-radius:1cqw; }
.outline-layout i:first-of-type { width:67%; background:#d2d9e5; }
.outline-layout i:last-of-type { width:84%; }
.miniature { pointer-events: none; user-select: none; }
.miniature article { height: 141.4cqw; overflow: hidden; }
@media print {
  .resume-paper { min-height: auto; print-color-adjust: exact; }
  .entry, h3, h4, .paper-line { break-inside: avoid; }
  h3, .paper-line { break-after: avoid; }
}
</style>
