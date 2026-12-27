import type { Job, MatchReport } from '../types/platform'

interface Computation {
  total_score:number
  algorithm_version:string
  model:string
  matched_skills:string[]
  missing_evidence:string[]
  explicitly_lacking:string[]
  required_skills:string[]
  preferred_skills:string[]
  dimension_scores:Record<string,number|null>
  weights:Record<string,number>
  improvement_suggestions:string[]
  score_details:Record<string,{required:string; evidence:string; status:string; contribution:number}>
  baseline_scores:{keyword:number|null;semantic:number|null}
}
export interface SavedMatch {
  id:string; resumeId:string; resumeTitle:string; versionId:string; versionNo:number; createdAt:string
  job:Job & {visibility:string}
  details:Computation
}

export function toMatchReport({job,details:d,...source}:SavedMatch):MatchReport {
  return {
    ...source,type:'MATCH',algorithm:d.algorithm_version,model:d.model,
    job:{...job,mark:'building',color:'#4F46E5',private:job.visibility==='PRIVATE',skills:d.required_skills,bonus:d.preferred_skills},
    score:d.total_score,comparison:d.baseline_scores,matched:d.matched_skills,
    missing:d.missing_evidence,lacking:d.explicitly_lacking,suggestions:d.improvement_suggestions,
    dimensions:['技能','项目','经验','学历','专业'].map(name=>{
      const item=d.score_details[name]!
      return {name,score:d.dimension_scores[name]??null,weight:Number(((d.weights[name]||0)*100).toFixed(2)),
        required:item.required,evidence:(item.status==='INSUFFICIENT_EVIDENCE' && !item.evidence.includes('信息不足')?'信息不足 · ':'')+item.evidence+
          (item.status==='NOT_APPLICABLE'?'':' · 贡献 '+item.contribution+' 分')}
    }),
  }
}
