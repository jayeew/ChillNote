<template>
  <view class="offline-page">
    <view class="card between">
      <view
        ><view class="sectiontitle">随身词库</view
        ><text class="muted">已缓存 {{ words.length }} 个词条</text></view
      >
      <view class="tag">{{
        pending ? pending + " 条待同步" : "无待同步记录"
      }}</view>
    </view>
    <view v-if="!owner || !words.length" class="card empty"
      >首次使用请联网打开首页，等待词库下载完成。</view
    >
    <view v-else class="card practice">
      <view class="actions">
        <view
          class="pill"
          :class="{ active: mode === 'study' }"
          @tap="switchMode('study')"
          >学单词</view
        >
        <view
          class="pill"
          :class="{ active: mode === 'spelling' }"
          @tap="switchMode('spelling')"
          >拼写练习</view
        >
      </view>
      <view class="muted spaced"
        >第 {{ position + 1 }} / {{ words.length }} 词</view
      >
      <view class="term">{{
        mode === "study" ? word.term : word.meaning
      }}</view>
      <template v-if="mode === 'study'">
        <view class="actions">
          <view class="ghost" @tap="voice('uk')">▷ 英音</view>
          <view class="ghost" @tap="voice('us')">▷ 美音</view>
        </view>
        <view v-if="!shown" class="primary spaced" @tap="shown = true"
          >查看释义</view
        >
        <template v-else>
          <view class="inset"
            ><view class="bold">{{ word.meaning }}</view
            ><text>{{ word.note }}</text></view
          >
          <view class="inset"
            >{{ word.en }}<view class="muted">{{ word.zh }}</view
            ><text class="green" @tap="voice('example')">▷ 例句发音</text></view
          >
          <view class="actions">
            <view
              v-for="(label, i) in ['不认识', '有印象', '认识']"
              :key="label"
              class="ghost"
              @tap="rate(i)"
              >{{ label }}</view
            >
          </view>
        </template>
      </template>
      <template v-else>
        <input
          v-model="answer"
          maxlength="512"
          class="field spaced"
          placeholder="输入英文术语"
          :disabled="!!feedback"
          @confirm="submit"
        />
        <template v-if="feedback"
          ><view class="soft">{{ feedback }}</view
          ><view class="primary spaced" @tap="next">下一题</view></template
        >
        <view v-else class="primary spaced" @tap="submit">确认答案</view>
      </template>
    </view>
    <view class="card">
      <view class="sectiontitle">离线发音包</view>
      <view class="muted spaced"
        >英音、美音和例句共 3,060 段，约 50
        MB。可分批下载，已完成的包可直接播放。</view
      >
      <view class="ghost" @tap="audio">{{
        downloading ? "暂停下载" : "下载或续传发音包"
      }}</view>
      <view v-if="packProgress" class="small spaced">{{ packProgress }}</view>
    </view>
    <view v-if="pending" class="card between" @tap="sync"
      ><text>{{ syncError || "回到小程序或恢复网络后自动同步" }}</text
      ><text class="green">同步 ›</text></view
    >
  </view>
</template>
<script setup lang="ts">
import { ref, computed } from "vue";
import { onLoad, onShow } from "@dcloudio/uni-app";
import { api, downloadVoices, play, toast } from "../../service";
import {
  offlineOwner as owner,
  revision,
  notebook,
  loadWords,
  remember,
  localAudio,
  pauseDownload,
  downloading,
  packProgress,
  syncPending,
  syncError,
} from "../../offline";
type Mode = "study" | "spelling";
const words = ref<ReturnType<typeof loadWords>>([]),
  mode = ref<Mode>("study"),
  shown = ref(false),
  answer = ref(""),
  feedback = ref(""),
  last = ref(-1);
const book = computed(() => {
  revision.value;
  return notebook(owner.value);
});
const pending = computed(() => book.value.pending.length);
const position = computed(
  () =>
    (last.value >= 0 ? last.value : book.value[mode.value]) %
    (words.value.length || 1),
);
const word = computed(() => words.value[position.value]);
onLoad((p) => {
  if (p?.mode === "spelling") mode.value = "spelling";
});
onShow(() => {
  words.value = loadWords();
  sync();
});
function sync() {
  void syncPending(api);
}
function next() {
  last.value = -1;
  feedback.value = "";
  answer.value = "";
  shown.value = false;
}
function switchMode(v: Mode) {
  mode.value = v;
  next();
}
function rate(grade: number) {
  try {
    remember({ kind: "study", wid: word.value.id, grade });
    shown.value = false;
    sync();
  } catch {
    toast("记录未保存，请检查手机空间");
  }
}
function normalize(s: string) {
  return s.normalize("NFKC").trim().toLowerCase().replace(/\s+/g, " ");
}
function submit() {
  if (feedback.value || !answer.value.trim()) return;
  const term = word.value.term,
    index = position.value;
  try {
    remember({
      kind: "spelling",
      wid: word.value.id,
      answer: answer.value.trim(),
    });
  } catch {
    toast("记录未保存，请检查手机空间");
    return;
  }
  last.value = index;
  feedback.value =
    normalize(answer.value) === normalize(term)
      ? "答对了"
      : "正确拼写：" + term;
  sync();
}
function voice(kind: string) {
  const path = localAudio(word.value.id, kind);
  if (path) void play(path);
  else toast("请先下载此词的发音包");
}
function audio() {
  if (downloading.value) pauseDownload();
  else void downloadVoices();
}
</script>
<style scoped>
.offline-page {
  padding: 22rpx 18rpx;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}
.practice {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.term {
  font-weight: 700;
  font-size: 48rpx;
  color: #105c46;
  overflow-wrap: anywhere;
}
</style>
