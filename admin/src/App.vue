<template>
  <main>
    <header>
      <h1>制冷空调词汇 · 内容管理</h1>
      <el-button v-if="data" @click="logout">退出</el-button>
    </header>
    <el-card v-if="!data">
      <h3>管理员登录</h3>
      <el-input
        v-model="key"
        type="password"
        show-password
        placeholder="输入本地配置中的 ADMIN_TOKEN"
        @keyup.enter="load"
      />
      <el-button type="success" @click="load">进入管理台</el-button>
    </el-card>
    <template v-else>
      <el-tabs v-model="pane">
        <el-tab-pane label="用户使用统计" name="usage"><UsageStats v-if="pane === 'usage'" :request="req" /></el-tab-pane>
        <el-tab-pane label="专业词库" name="words">
          <el-input v-model="query" placeholder="搜索编号、术语、中文或专题" />
          <p>{{ filtered.length }} 个词条</p>
          <el-table :data="filtered.slice((page - 1) * 20, page * 20)">
            <el-table-column prop="id" label="编号" width="120" />
            <el-table-column prop="term" label="英文术语" />
            <el-table-column prop="meaning" label="中文释义" />
            <el-table-column prop="category" label="专题" />
            <el-table-column width="80">
              <template #default="{ row }">
                <el-button link @click="word = { ...row }">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            v-model:current-page="page"
            :page-size="20"
            :total="filtered.length"
            layout="prev,pager,next"
          />
        </el-tab-pane>
        <el-tab-pane label="缩写与辨析" name="indexes">
          <el-radio-group v-model="indexKind"><el-radio-button value="abbreviations">缩写与代号</el-radio-button><el-radio-button value="pairs">易混词辨析</el-radio-button></el-radio-group>
          <el-input v-model="indexQuery" placeholder="检索索引内容"/>
          <el-table :data="indexRows"><el-table-column label="条目"><template #default="{row}">{{row.arr[0]}} · {{row.arr[1]}}</template></el-table-column><el-table-column label="释义 / 辨析"><template #default="{row}">{{row.arr[indexKind==='pairs'?4:2]}}</template></el-table-column><el-table-column width="90"><template #default="{row}"><el-button link @click="indexEdit={position:row.position,old:row.arr,values:[...row.arr]}">编辑</el-button></template></el-table-column></el-table>
        </el-tab-pane><el-tab-pane label="素材清单" name="media"><el-descriptions title="本地已发布素材" border><el-descriptions-item v-for="(n,k) in data.coverage" :key="k" :label="k">{{n}}</el-descriptions-item></el-descriptions></el-tab-pane>
        <el-tab-pane label="专属留言与奖励" name="content">
          <el-button
            @click="
              msg = {
                id: 'item-' + Date.now(),
                kind: 'message',
                trigger: 'master',
                threshold: 0,
                body: '',
              }
            "
          >
            新增内容
          </el-button>
          <el-table :data="data.content">
            <el-table-column prop="body" label="内容" />
            <el-table-column prop="threshold" label="解锁所需掌握词数" />
            <el-table-column>
              <template #default="{ row }">
                <el-button link @click="msg = { ...row }">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
        <el-tab-pane label="题库编审" name="questions"><QuestionEditor v-if="pane==='questions'" :words="data.words" :request="req"/></el-tab-pane>
        <el-tab-pane label="奖励核销" name="claims">
          <el-button @click="loadClaims">刷新申请</el-button>
          <el-table :data="claims">
            <el-table-column prop="body" label="申请兑换的奖励" />
            <el-table-column prop="user" label="申请人编号" />
            <el-table-column>
              <template #default="{ row }">
                <el-button
                  :disabled="row.state === 2"
                  @click="confirmClaim(row)"
                >
                  {{ row.state === 2 ? "已核销" : "确认已兑现" }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </template>
    <el-dialog :model-value="!!indexEdit" title="编辑资料索引" @close="indexEdit=null"><el-form v-if="indexEdit" label-position="top"><el-form-item v-for="(name,i) in indexFields" :key="name" :label="name"><el-input v-model="indexEdit.values[i]" :disabled="indexKind==='pairs'&&i===0"/></el-form-item><el-button type="success" @click="saveIndex">保存修改</el-button></el-form></el-dialog>
    <el-dialog :model-value="!!word" title="编辑词条" @close="word = null">
      <el-form v-if="word" label-position="top">
        <el-form-item :label="word.term + ' · 中文释义'">
          <el-input v-model="word.meaning" />
        </el-form-item>
        <el-form-item label="专业说明">
          <el-input type="textarea" v-model="word.note" />
        </el-form-item>
        <el-form-item label="上传设备图片">
          <input
            type="file"
            accept="image/*"
            @change="upload($event, word, 'picture')"
          />
        </el-form-item>
        <el-form-item label="已审核的设备图片 URL">
          <el-input
            v-model="word.picture"
            placeholder="/media/... 或 HTTPS 图片地址"
          />
        </el-form-item>
        <el-button type="success" @click="saveWord">保存词条</el-button>
      </el-form>
    </el-dialog>
    <el-dialog :model-value="!!msg" title="配置内容" @close="msg = null">
      <el-form v-if="msg" label-position="top">
        <el-form-item label="类型">
          <el-select v-model="msg.kind">
            <el-option label="专属留言" value="message" />
            <el-option label="线下奖励" value="reward" />
          </el-select>
        </el-form-item>
        <el-form-item label="解锁条件">
          <el-select v-model="msg.trigger">
            <el-option
              v-for="(n, k) in triggers"
              :key="k"
              :label="n"
              :value="k"
            />
          </el-select>
        </el-form-item>
        <el-form-item v-if="msg.trigger === 'date'" label="指定日期">
          <el-input v-model="msg.target" placeholder="YYYY-MM-DD" />
        </el-form-item>
        <el-form-item label="图片 / MP3 地址">
          <el-input v-model="msg.media" placeholder="/media/… 或 HTTPS" />
          <input
            type="file"
            accept="image/*"
            @change="upload($event, msg, 'media')"
          />
        </el-form-item>
        <el-form-item label="掌握词数或打卡天数门槛">
          <el-input-number v-model="msg.threshold" :min="0" :max="1020" />
        </el-form-item>
        <el-form-item label="正文">
          <el-input type="textarea" v-model="msg.body" />
        </el-form-item>
        <el-button type="success" @click="saveMsg">保存</el-button>
      </el-form>
    </el-dialog>
  </main>
</template>
<script setup lang="ts">
import UsageStats from "./UsageStats.vue";
import QuestionEditor from "./QuestionEditor.vue";
import { ref, computed, watch } from "vue";
import { ElMessage } from "element-plus";
const apiRoot = import.meta.env.VITE_API_ORIGIN || "";
const key = ref(""),
  data = ref<any>(null),
  word = ref<any>(null),
  msg = ref<any>(null),
  query = ref(""),
  page = ref(1),
  pane = ref("usage");
const indexKind=ref('abbreviations'),indexQuery=ref(''),indexEdit=ref<any>(null)
const indexFields=computed(()=>indexKind.value==='pairs'?['序号','辨析主题','术语 A','术语 B / C','如何区分','工程表达','相关词条 ID','来源编号']:['缩写或代号','英文术语','中文含义','英音','美音','词条 ID','专题'])
const indexRows=computed(()=>(data.value?.indexes[indexKind.value]||[]).map((arr:any[],position:number)=>({arr,position})).filter((r:any)=>r.arr.join(' ').toLowerCase().includes(indexQuery.value.toLowerCase())))
async function saveIndex(){try{await req('/index/'+indexKind.value,indexEdit.value);indexEdit.value=null;await load();ElMessage.success('索引已更新')}catch(e:any){ElMessage.error(e.message)}}
const filtered = computed(() =>
  data.value.words.filter((w: any) =>
    [w.term, w.id, w.meaning, w.category]
      .join(" ")
      .toLowerCase()
      .includes(query.value.toLowerCase()),
  ),
);
watch(query, () => (page.value = 1));
async function req(path = "", body?: any) {
  const r = await fetch(apiRoot + "/api/admin" + path, {
    method: body ? "PUT" : "GET",
    headers: {
      Authorization: "Bearer " + key.value,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok)
    throw Error(r.status === 403 ? "管理员凭据无效" : "保存失败，请检查字段");
  return r.json();
}
async function load() {
  try {
    data.value = await req();
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
async function saveWord() {
  try {
    await req("/words/" + word.value.id, {
      ...word.value,
      picture: word.value.picture || "",
    });
    word.value = null;
    await load();
    ElMessage.success("词条已保存");
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
async function saveMsg() {
  try {
    await req("/content/" + msg.value.id, msg.value);
    msg.value = null;
    await load();
    ElMessage.success("内容已保存");
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
const claims = ref<any[]>([]),
  triggers = {
    master: "累计掌握词数",
    streak: "连续打卡天数",
    date: "指定日期",
    perfect: "考试满分",
    daily: "每日随机",
    tasks: "完成当日所有任务",
  };
async function loadClaims() {
  try {
    claims.value = await req("/claims");
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
watch(pane, (x) => {
  if (x === "claims") loadClaims();
});
async function confirmClaim(r: any) {
  try {
    const x = await fetch(apiRoot + "/api/admin/claims/" + r.user + "/" + r.item, {
      method: "POST",
      headers: { Authorization: "Bearer " + key.value },
    });
    if (!x.ok) throw Error("核销失败");
    await loadClaims();
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
async function upload(ev: any, row: any, field: string) {
  try {
    const file = ev.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    const r = await fetch(apiRoot + "/api/admin/media", {
      method: "POST",
      headers: { Authorization: "Bearer " + key.value },
      body: form,
    });
    if (!r.ok) throw Error("请选择 3 MB 以内的图片");
    row[field] = (await r.json()).url;
    ElMessage.success("已上传，保存后生效");
  } catch (e: any) {
    ElMessage.error(e.message);
  }
}
function logout() {
  key.value = "";
  data.value = null;
}
</script>
<style>
body {
  background: #eff7f2;
  font-family: system-ui, sans-serif;
  color: #104b3b;
}
main {
  max-width: 1100px;
  margin: 48px auto;
  padding: 0 20px;
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
h1 {
  font-size: 25px;
}
.el-card {
  max-width: 480px;
}
.el-card .el-button {
  margin-top: 18px;
}
.el-tabs {
  background: white;
  padding: 20px;
  border-radius: 16px;
}
.el-pagination {
  margin-top: 15px;
}
</style>
