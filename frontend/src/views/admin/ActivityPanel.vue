<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { use } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { useSvgChart } from '../../composables/useSvgChart'
import { errorText } from '../../composables/feedback'
import { operations, type Activity } from '../../services/operations'
use([LineChart,GridComponent,TooltipComponent,LegendComponent])
const host=ref<HTMLDivElement>()
const days=ref(7)
const error=ref('')
const loading=ref(false)
const items=ref<Activity[]>([])
async function refresh(){
  loading.value=true
  error.value=''
  try { items.value=await operations.activity(days.value) }
  catch(e){ error.value=errorText(e);items.value=[] }
  finally{loading.value=false}
}
watch(days,refresh,{immediate:true})
const totals=computed(()=>{
  const sum=(key:Exclude<keyof Activity,'day'>)=>items.value.reduce((n,r)=>n+Number(r[key]),0)
  return [
    ['新增用户',sum('registrations')],
    ['任务成功率',sum('finished')?(100*sum('succeeded')/sum('finished')).toFixed(1)+'%':'暂无任务'],
    ['对话模型调用',sum('calls')],
    ['平均调用耗时',sum('calls')?Math.round(sum('elapsed')/sum('calls'))+' ms':'暂无调用'],
  ]
})
useSvgChart(host,()=>({
  tooltip:{trigger:'axis',confine:true,renderMode:'richText'},
  color:['#4F46E5','#0D9488','#9764df'],
  legend:{bottom:0,icon:'circle',itemWidth:9,itemHeight:9,textStyle:{color:'#64748b'}},
  grid:{top:15,left:10,bottom:45,right:14,containLabel:true},
  xAxis:{type:'category',boundaryGap:false,data:items.value.map(r=>r.day.slice(5)),axisTick:{show:false},axisLine:{show:false},axisLabel:{color:'#64748b',hideOverlap:true}},
  yAxis:{type:'value',minInterval:1,axisLabel:{color:'#64748b'},splitLine:{lineStyle:{color:'#edf1f7'}}},
  series:[
    {name:'新增用户',type:'line',data:items.value.map(r=>r.registrations)},
    {name:'成功任务',type:'line',data:items.value.map(r=>r.succeeded)},
    {name:'模型调用',type:'line',data:items.value.map(r=>r.calls)},
  ]
}))
</script>
<template>
  <section class="card padded stack">
    <div class="spread flex-wrap"><h3 class="section-title">平台使用趋势</h3>
      <div class="segmented">
        <button v-for="d in [7,30,90]" :key="d" :aria-pressed="d===days" :disabled="loading" @click="days=d">近 {{ d }} 天</button>
      </div>
    </div>
    <p v-if="error" class="notice error">{{ error }}<button @click="refresh">重试</button></p>
    <div v-else class="totals" :aria-busy="loading">
      <div v-for="[k,v] in totals" :key="k"><span class="helper">{{ k }}</span><strong>{{ loading?'…':v }}</strong></div>
    </div>
    <div v-show="!error" ref="host" class="activity-chart" role="img" :aria-label="'近 '+days+' 天每日用户、成功任务和模型调用数'"></div>
    <p class="helper">按 UTC 日期汇总当前保留的记录。成功率为成功任务数除以成功与失败任务总数，排除等待、运行中和已取消的任务。</p>
  </section>
</template>
<style scoped>
.totals{display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:12px;background:var(--page);border-radius:12px;padding:17px}
.totals strong{display:block;font-size:20px;margin-top:4px}
.activity-chart{height:248px}
</style>
