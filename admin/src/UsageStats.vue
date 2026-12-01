<template>
  <div class="toolbar">
    <el-radio-group v-model="days" @change="load">
      <el-radio-button v-for="n in [1,7,30]" :key="n" :value="n">{{ n===1?'今天':'近'+n+'天' }}</el-radio-button>
    </el-radio-group>
    <el-button :loading="busy" @click="load">刷新统计</el-button>
  </div>
  <el-alert v-if="error" type="error" :title="error" />
  <template v-if="report">
    <p>截至北京时间 {{ report.updated }}，按已同步记录的学习日统计。活跃账号指期间学习或答题的账号。</p>
    <el-descriptions :column="2" border>
      <el-descriptions-item v-for="[label,value] in totals" :key="label" :label="label">{{ value }}</el-descriptions-item>
    </el-descriptions>
    <template v-for="section in sections" :key="section.key">
      <h3>{{ section.title }}</h3>
      <el-table :data="report[section.key]" stripe max-height="440">
        <el-table-column :prop="section.first" :label="section.label" min-width="125" />
        <el-table-column v-if="section.key==='daily'" prop="active" label="活跃账号" />
        <el-table-column prop="newWords" label="新词（去重）" min-width="115" />
        <el-table-column prop="newRatings" label="新词反馈" />
        <el-table-column prop="reviews" label="复习次数" />
        <el-table-column prop="finished" label="已交卷" />
        <el-table-column prop="answers" label="答题数" />
        <el-table-column prop="spelling" label="其中离线拼写" min-width="120" />
        <el-table-column prop="correct" label="答对数" />
        <el-table-column label="正确率"><template #default="{row}">{{ accuracy(row) }}</template></el-table-column>
      </el-table>
    </template>
  </template>
</template>
<script setup lang="ts">
import {computed,onMounted,ref} from "vue";
const props=defineProps<{request:(path:string)=>Promise<any>}>();
const days=ref(7), report=ref<any>(null), busy=ref(false), error=ref("");
const sections=[{key:"daily",title:"每日趋势",first:"day",label:"学习日"},{key:"accounts",title:"账号明细",first:"account",label:"匿名账号编号"}];
const accuracy=(r:any)=>r.answers?(100*r.correct/r.answers).toFixed(1)+"%":"—";
const totals=computed(()=>{const s=report.value.summary;return [["累计登录账号",s.accounts],["期间活跃账号",s.active],["已交卷测验",s.finished],["离线拼写题",s.spelling],["答题正确率",accuracy(s)]];});
let sequence=0;
async function load(){
  const current=++sequence;
  report.value=null;busy.value=true;error.value="";
  try{const result=await props.request("/usage?days="+days.value);if(current===sequence)report.value=result;}
  catch{if(current===sequence)error.value="无法读取用户统计，请刷新重试";}
  finally{if(current===sequence)busy.value=false;}
}
onMounted(load);
</script>
<style scoped>.toolbar{display:flex;gap:14px;align-items:center;flex-wrap:wrap}p{color:#52685f}</style>
