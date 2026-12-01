<template>
  <view class="screen screen-exam">
    <Hero
      type="exam"
      title="每日小考"

    />
    <view class="body">
      <Status />
      <view class="card between" @tap="go('offline', { mode: 'spelling' })"
        >离线拼写练习 <text>进入 ›</text></view
      >
      <view class="card fluid-section exam-main" v-if="s.o">
        <Heading
          icon="clipboard"
          :title="setup ? '考试配置' : labels[e?.mode] || '每日小考'"

        />
        <view v-if="setup" class="inset stack">
          <view class="sectiontitle">{{ labels[mode] }}</view>
          <view v-if="mode === 'week'" class="muted">本周已学词 · 混合题型 · {{ Math.min(30, s.o.weekly) }} 题</view>
          <template v-else>
          <view>词汇范围</view>
          <picker
            :range="scopes" :value="scopeAt"
            @change="scopeAt = Number($event.detail.value)"
          >
            <view class="field">{{ scopes[scopeAt] }} ﹀</view>
          </picker>
          <view>专题</view>
          <picker
            :range="categories" :value="categoryAt"
            @change="categoryAt = Number($event.detail.value)"
          >
            <view class="field">{{ categories[categoryAt] }} ﹀</view>
          </picker>
          <view>题型</view>
          <picker :range="types" :value="typeAt" @change="typeAt = Number($event.detail.value)">
            <view class="field">{{ types[typeAt] }} ﹀</view>
          </picker>
          <view>题量</view>
          <picker
            :range="counts" :value="counts.indexOf(count)"
            @change="count = counts[Number($event.detail.value)]"
          >
            <view class="field">{{ count }} 题 ﹀</view>
          </picker>
          </template>
          <view class="actions">
            <view class="ghost" @tap="setup = false">返回</view>
            <view class="primary" @tap="start(mode)">开始考试</view>
          </view>
        </view>
        <view v-else-if="!e" class="start">
          <image
            class="startart"
            src="/static/art/compressor.png"
            mode="aspectFit"
          />
          <view class="sectiontitle">今日专业词汇检测</view>
          <view class="muted spaced">
            {{ s.o.total ? "今日可考 " + s.o.left.quiz + " 题" : "先学习一个新词，即可参加小考" }}
          </view>
          <view v-if="s.o.total" class="primary" @tap="start('daily')">{{ s.o.dailyExam ? "打开今日小考" : "▶　开始每日小考" }}</view>
          <view
            v-if="!s.o.total"
            class="back"
            @tap="go('study', { kind: 'new' })"
          >
            先学习今日新词 ›
          </view>
        </view>
        <view v-else-if="e?.done">
          <view class="inset center">
            <Ico n="award" :size="70" />
            <view class="count">{{ pct(accuracy) }}</view>
            <view>
              本次答对 {{ correct }} / {{ e.questions.length }} 题 · {{ clock }}
            </view>
          </view>
          <view class="actions">
            <view class="ghost" @tap="start('wrong')">错词强化</view>
            <view class="ghost" @tap="reset">返回考试首页</view>
          </view>
          <view class="chiprow spaced">
            <view v-for="t in typeStats" :key="t.name" class="tag">
              {{ t.name }}　{{ t.correct }} / {{ t.total }}
            </view>
          </view>
          <view class="spaced bold">逐题解析</view>
          <view v-for="(it, i) in e.questions" :key="i" class="listline small">
            <text :class="it.correct ? 'green' : 'pink'">
              {{ it.correct ? "✓" : "×" }} 第 {{ i + 1 }} 题 · {{ it.type }}
            </text>
            <view>{{ it.prompt }}</view>
            <view>你的答案：{{ it.answer }}</view>
            <view>{{ it.explain }}</view>
          </view>
        </view>
        <template v-else-if="q">
          <view class="row progress">
            <text>
              第
              <text class="bold green">{{ e.cursor + 1 }}</text>
              / {{ e.questions.length }} 题
            </text>
            <view class="bar">
              <view
                :style="{
                  width: ((e.cursor + 1) * 100) / e.questions.length + '%',
                }"
              />
            </view>
          </view>
          <view class="inset question">
            <view class="muted">
              <text class="tag">{{ q.type }}</text>
              　专业词汇 · {{ q.category }}
            </view>
            <view class="prompt">{{ q.prompt }}</view>
            <image
              v-if="q.picture"
              class="art"
              mode="aspectFit"
              :src="asset(q.picture)"
            />
            <view v-if="q.audio" class="ghost" @tap="play(q.audio)">
              ▷ 播放发音
            </view>
          </view>
          <view v-if="q.choices.length">
            <view
              v-for="(v, i) in q.choices"
              :key="v"
              class="choice"
              :class="{
                good: q.correct != null && v === q.solution,
                bad: q.correct === false && v === q.answer,
                chosen: q.correct == null && v === q.answer,
              }"
              @tap="pick(v)"
            >
              <text>{{ q.answer === v ? "●" : "○" }}</text>
              　{{ "ABCD"[i] }}.　{{ v }}
            </view>
          </view>
          <view v-else class="actions">
            <input
              v-model="typing"
              class="input grow"
              placeholder="输入英文术语"
              :disabled="q.correct != null"
            />
            <button class="ghost" @tap="pick(typing)">确认</button>
          </view>
          <view v-if="q.correct != null" class="soft small">
            <text :class="q.correct ? 'green' : 'pink'">
              {{ q.correct ? "答对了" : "正确答案：" + q.solution }}
            </text>
            <view>{{ q.explain }}</view>
            <text @tap="toggle(q.wid)">
              {{ s.fav(q.wid) ? "★ 已收藏" : "☆ 收藏词条" }}
            </text>
          </view>
          <view class="timing">
            用时　{{ clock }}　　│　　当前正确率　{{ pct(accuracy) }}
          </view>
          <view class="actions">
            <view class="ghost" @tap="move(-1)">‹　上一题</view>
            <view class="primary" @tap="move(1)">
              {{
                e.cursor === e.questions.length - 1 ? "提交考试" : "下一题　〉"
              }}
            </view>
          </view>
        </template>
      </view>
      <view v-if="s.o?.activeExams.some((x) => x.id !== e?.id)" class="card">
        <Heading icon="clipboard" title="继续未完成的考试" />
        <view
          v-for="x in s.o.activeExams.filter((x) => x.id !== e?.id)"
          :key="x.id"
          class="listline between"
          @tap="restore(x.id)"
        >
          {{ labels[x.mode] }}
          <text>{{ x.answered }} / {{ x.count }} ›</text>
        </view>
      </view>
      <view class="card fluid-section">
        <Heading
          icon="layers"
          title="更多考试模式"

        />
        <view class="grid three">
          <view
            v-for="(k, i) in ['topic', 'week', 'custom']"
            :key="k"
            :class="['mode', 'tone' + i]"
            @tap="change(k)"
          >
            <Ico :n="['target', 'calendar', 'notes'][i]" :size="40" />
            <view class="bold">{{ labels[k] }} ›</view>
          </view>
        </view>
      </view>
    </view>
  </view>
</template>
<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { onShow, onHide, onUnload } from "@dcloudio/uni-app";
import {
  useData,
  signedOut,
  go,
  api,
  asset,
  guarded,
  toast,
  play,
  stopSound,
  pct,
} from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Ico from "../../components/Ico.vue";
import Status from "../../components/Status.vue";
const s = useData(),
  counts = [5, 10, 20, 30, 50],
  e = ref<any>(null),
  setup = ref(false),
  mode = ref("daily"),
  scopes = ["全词库", "已学词", "收藏词", "错词"],
  scopeAt = ref(0),
  categoryAt = ref(0),
  typeAt = ref(0),
  types = [
    "混合题型",
    "英译中",
    "中译英",
    "听音辨词",
    "拼写",
    "例句填空",
    "看图识词",
  ],
  count = ref(10),
  typing = ref(""),
  seconds = ref(0);
const labels: any = {
    daily: "每日小考",
    offline: "离线拼写练习",
    topic: "专项练习",
    week: "周测验",
    custom: "自定义考试",
    wrong: "错词强化",
  },
  categories = computed(() => [
    "全部专题",
    ...new Set(s.words.map((w) => w.category)),
  ]),
  q = computed(() => e.value?.questions[e.value.cursor]),
  correct = computed(
    () => e.value?.questions.filter((x: any) => x.correct === true).length || 0,
  ),
  accuracy = computed(() => {
    const n = e.value?.questions.filter((x: any) => x.correct != null).length;
    return n ? Math.round((100 * correct.value) / n) : null;
  }),
  clock = computed(() =>
    [Math.floor(seconds.value / 60), seconds.value % 60]
      .map((v) => String(v).padStart(2, "0"))
      .join(":"),
  );
const typeStats = computed(() => {
  const stats: Record<
    string,
    { name: string; correct: number; total: number }
  > = {};
  for (const q of e.value?.questions || []) {
    const t =
      stats[q.type] || (stats[q.type] = { name: q.type, correct: 0, total: 0 });
    t.total++;
    if (q.correct) t.correct++;
  }
  return Object.values(stats);
});
watch(q, (v) => (typing.value = v?.answer || ""));
let timer: any;
function tick() {
  clearInterval(timer);
  timer = setInterval(() => {
    if (e.value && !e.value.done && !setup.value) seconds.value++;
  }, 1000);
}
function persist(x: any) {
  e.value = x;
  seconds.value = Math.max(seconds.value, x.seconds);
  if (x.done) uni.removeStorageSync("activeExam");
  else uni.setStorageSync("activeExam", x.id);
}
const start = guarded(async (k: string) => {
  const x = await api("/exams", "POST", {
    mode: k,
    count: k === "week" ? 30 : count.value,
    scope:
      k === "wrong"
        ? "wrong"
        : ["all", "learned", "favorite", "wrong"][scopeAt.value],
    category:
      k === "topic" || k === "custom"
        ? categories.value[categoryAt.value].replace("全部专题", "")
        : "",
    types:
      k === "custom" || k === "topic"
        ? types
            .slice(typeAt.value, typeAt.value + 1)
            .filter((t) => t !== "混合题型")
        : [],
  });
  seconds.value = x.seconds;
  persist(x);
  setup.value = false;
  tick();
  await s.refresh();
});
async function update(index: number, fields: any = {}) {
  const x = await api("/exams/" + e.value.id, "POST", {
    index,
    seconds: seconds.value,
    ...fields,
  });
  persist(x);
  return x;
}
const pick = guarded(async (v: string) => {
  if (q.value.correct == null && v.trim())
    await update(e.value.cursor, { answer: v });
});
const move = guarded(async (delta: number) => {
  stopSound();
  const n = e.value.cursor + delta;
  if (n < 0) return;
  if (delta > 0 && q.value.answer === null) {
    toast("请先作答");
    return;
  }
  if (n === e.value.questions.length) {
    await update(e.value.cursor, { submit: true });
    await s.refresh();
  } else await update(n);
});
const restore = guarded(async (id: string) => {
  const x = await api("/exams/" + id);
  seconds.value = x.seconds;
  persist(x);
  setup.value = false;
  tick();
  await s.refresh();
});
function reset() {
  uni.removeStorageSync("activeExam");
  e.value = null;
  setup.value = false;
  stopSound();
}
function change(k: string) {
  const f = () => {
    mode.value = k;
    count.value = k === "week" ? 30 : 10;
    scopeAt.value = 0;
    categoryAt.value = 0;
    typeAt.value = 0;
    setup.value = true;
  };
  if (e.value && !e.value.done)
    uni.showModal({
      title: "暂停当前考试？",
      content: "当前答题进度会保存。",
      success: (r) => {
        if (r.confirm) f();
      },
    });
  else f();
}
const toggle = guarded((id: string) => s.toggle(id));
onShow(
  guarded(async () => {
    if (signedOut.value) { reset(); return; }
    const intent = uni.getStorageSync("examIntent");
    uni.removeStorageSync("examIntent");
    await s.refresh();
    if (!s.o || signedOut.value) return;
    let id = uni.getStorageSync("activeExam");
    if (intent?.mode === "history") id = intent.id;
    if (intent?.mode === "daily") id = s.o.dailyExam;
    if (!id) reset();
    else {
      try {
        const x = await api("/exams/" + id);
        if (intent?.mode !== "history" && x.mode === "daily" && x.day !== s.o.day) reset();
        else {
          seconds.value = x.seconds;
          persist(x);
          setup.value = false;
        }
      } catch (err: any) {
        if (err.status !== 404) throw err;
        reset();
      }
    }
    if (intent?.mode === "wrong") await start("wrong");
    if (intent?.mode === "custom") {
      mode.value = "custom";
      scopeAt.value = Math.max(0, ["all", "learned", "favorite", "wrong"].indexOf(intent.scope));
      setup.value = true;
    }
    tick();
  }),
);
function pause() {
  clearInterval(timer);
  stopSound();
  if (e.value && !e.value.done)
    api("/exams/" + e.value.id, "POST", {
      index: e.value.cursor,
      seconds: seconds.value,
    }).catch(() => {});
}
onHide(pause);
onUnload(pause);
</script>
<style scoped>
.start,
.center {
  text-align: center;
}
.start {
  padding: 25rpx 35rpx 38rpx;
  background: linear-gradient(#f5fbf7, #fff);
  border: 1rpx solid #dfefe5;
  border-radius: 23rpx;
}
.startart {
  width: 270rpx;
  height: 150rpx;
  margin: 0 auto 15rpx;
}
.center .ico {
  margin: auto;
}
.progress {
  padding: 8rpx 7rpx 20rpx;
}
.question {
  padding: 22rpx;
}
.prompt {
  font-size: 30rpx;
  font-weight: 650;
  margin: 15rpx 0;
  overflow-wrap: anywhere;
}
.choice {
  text-align: left;
  margin: 10rpx 0;
  border-color: #dbe3de;
  min-height: 56rpx;
  overflow-wrap: anywhere;
}
.choice text {
  color: #8a9c92;
}
.chosen,
.good {
  background: #e0fae9;
  border-color: #30b575;
  color: #067342;
}
.bad {
  background: #fff0f0;
  border-color: #efacb4;
  color: #a93951;
}
.timing {
  text-align: center;
  background: #eff8f2;
  padding: 13rpx;
  margin: 14rpx 0;
  border-radius: 15rpx;
  color: #116e4c;
}
.mode {
  padding: 16rpx 10rpx;
  border-radius: 20rpx;
}
.mode .muted {
  font-size: 18rpx;
}
.mode .ico {
  margin-bottom: 5rpx;
}
</style>
