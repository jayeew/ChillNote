<template><el-select filterable v-model="id" placeholder="选择要编辑例句填空题的词条" @change="select"><el-option v-for="w in words" :key="w.id" :label="w.term+' · '+w.meaning" :value="w.id"/></el-select><el-form v-if="id" label-position="top"><el-form-item label="题干（用 ____ 表示空格）"><el-input type="textarea" v-model="draft.prompt"/></el-form-item><el-form-item v-for="(_,i) in draft.distractors" :key="i" :label="'干扰项 '+(i+1)"><el-input v-model="draft.distractors[i]"/></el-form-item><el-form-item label="解析"><el-input type="textarea" v-model="draft.explanation"/></el-form-item><el-form-item label="发布后用于新考试"><el-switch v-model="draft.published"/></el-form-item><el-button type="success" @click="save">保存题目</el-button></el-form></template>
<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {ElMessage} from 'element-plus'
const props=defineProps<{words:any[],request:Function}>()
const id=ref(''),bank=ref<any[]>([]),draft=ref<any>({})
async function load(){bank.value=await props.request('/questions')}
onMounted(async()=>{try{await load()}catch(e:any){ElMessage.error(e.message)}})
function select(){const w=props.words.find(x=>x.id===id.value),q=bank.value.find(x=>x.wid===id.value);draft.value=q?{prompt:q.prompt,distractors:[...q.options],explanation:q.explanation,published:!!q.published}:{prompt:w.en.replace(w.term,'____'),distractors:['','',''],explanation:w.note,published:false}}
async function save(){try{await props.request('/questions/'+id.value,draft.value);await load();ElMessage.success('题目已保存')}catch(e:any){ElMessage.error(e.message)}}
</script>
