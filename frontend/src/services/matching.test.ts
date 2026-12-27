import {expect,it} from 'vitest'
import {toMatchReport, type SavedMatch} from './matching'

it('保留零分、未要求维度、证据缺失和明确否认之间的区别',()=>{
  const skipped={required:'未要求',evidence:'不参与计算',status:'NOT_APPLICABLE',contribution:0}
  const input:SavedMatch={
    id:'1',resumeId:'2',resumeTitle:'测试',versionId:'3',versionNo:2,createdAt:'2026-01-01',
    job:{id:'1',title:'开发',visibility:'PRIVATE',company:'',mark:'',color:'',city:'',salary:'',
      industry:'',scale:'',experienceMonths:0,degree:'',skills:[],bonus:[],majors:[],description:''},
    details:{
      total_score:0,algorithm_version:'test',model:'fixture',matched_skills:[],missing_evidence:['SQL'],
      explicitly_lacking:['Java'],required_skills:['Java'],preferred_skills:['SQL'],
      dimension_scores:{技能:0,项目:null,经验:null,学历:null,专业:null},weights:{技能:1},
      improvement_suggestions:[],baseline_scores:{keyword:0,semantic:0},
      score_details:{技能:{required:'Java',evidence:'缺少正向证据',status:'INSUFFICIENT_EVIDENCE',contribution:0},
        项目:skipped,经验:skipped,学历:skipped,专业:skipped},
    },
  }
  const r=toMatchReport(input)
  expect(r.dimensions[0]).toMatchObject({score:0,weight:100})
  expect(r.dimensions[0]?.evidence).toContain('信息不足')
  expect(r.dimensions[1]?.score).toBeNull()
  expect(r.job.private).toBe(true)
  expect(r.lacking).toEqual(['Java'])
  expect(r.missing).toEqual(['SQL'])
})
