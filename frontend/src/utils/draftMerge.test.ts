import { expect, it } from 'vitest'
import { blankContent, clone } from './format'
import { mergeDraft, type Draft } from './draftMerge'

const base: Draft = { title: '简历', template: 'classic', content: blankContent() }

it('异地编辑不同字段时合并两边的修改，不更改原始版本', () => {
  const mine = clone(base), saved = clone(base)
  mine.content.basics.city = '上海'
  saved.content.basics.name = '测试'
  saved.content.education.major = '计算机'
  const { draft, conflicts } = mergeDraft(base, mine, saved)
  expect(conflicts).toEqual([])
  expect(draft.content.basics).toMatchObject({ city: '上海', name: '测试' })
  expect(draft.content.education.major).toBe('计算机')
  expect(base.content.basics.name).toBe('')
})
it('相同修改不提示冲突，其他修改按用户选择保留', () => {
  const mine = clone(base), saved = clone(base)
  saved.title = mine.title = '技术简历'
  mine.content.skills = ['SQL']
  saved.content.skills = ['Java']
  saved.template = 'minimal'
  mine.template = 'modern'
  const { draft, conflicts } = mergeDraft(base, mine, saved, { 模板:'remote', 专业技能:'local' })
  expect(conflicts.map(c=>c.field)).toEqual(['模板','专业技能'])
  expect(draft.template).toBe('minimal')
  expect(draft.content.skills).toEqual(['SQL'])
  draft.content.skills.push('Python')
  expect(mine.content.skills).toEqual(['SQL'])
  expect(saved.content.skills).toEqual(['Java'])
})
it('同一项目同时删除和修改时不静默覆盖', () => {
  const initial=clone(base)
  initial.content.projects.push({ id:'p1',title:'课程项目',subtitle:'',from:'',to:'',description:'测试' })
  const saved=clone(initial)
  saved.content.projects[0]!.description='修改后'
  const { draft,conflicts } = mergeDraft(initial,base,saved,{ 项目经历:'remote' })
  expect(conflicts[0]).toMatchObject({ field:'项目经历',local:'未填写' })
  expect(draft.content.projects[0]!.description).toBe('修改后')
})
