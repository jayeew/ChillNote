<template>
  <view class="screen screen-study">
    <Hero
      type="study"
      :title="(s.o?.settings.name || '梦聪') + '，今天也要加油呀！'"
      sub="每天记住几个单词，慢慢积累大大的进步。"
      secondary
    />
    <view class="body">
      <Status />
      <view v-if="failure" class="card fluid-section empty" @tap="init">
        {{ failure }} · 重试
      </view>
      <view v-else-if="w" class="card fluid-section">
        <Heading icon="book" :title="title">
          <view v-if="session" class="row studyprogress">
            <text>{{ session.seen.length }} / {{ total }}</text>
            <view class="bar">
              <view
                :style="{
                  width: (session.seen.length / total) * 100 + '%',
                }"
              />
            </view>
          </view>
        </Heading>
        <view class="termcard inset">
          <view class="grow">
            <view class="term wrap">{{ w.term }}</view>
            <view
              v-for="k in ['uk', 'us']"
              :key="k"
              class="phon"
              @tap="speak(w, k)"
            >
              <text class="tag">{{ k === "uk" ? "英音" : "美音" }}</text>
              <text>{{ w[k] }}</text>
              <view class="speaker"><Ico n="sound" :size="27" /></view>
            </view>
            <view v-if="reveal" class="meaning">
              <text>中文释义　</text>
              {{ w.meaning }}
            </view>
          </view>
          <image v-if="reveal" class="machine" mode="aspectFit" :src="pic(w)" />
        </view>
        <view v-if="!reveal" class="primary spaced" @tap="reveal = true">
          揭晓释义
        </view>
        <template v-else>
          <view class="inset">
            <Heading icon="layers" title="专业释义" />
            <view class="detailtext">{{ w.note }}</view>
          </view>
          <view class="inset">
            <Heading icon="notes" title="专业例句">
              <view @tap="speak(w, 'example')"><Ico n="sound" /></view>
            </Heading>
            <view class="detailtext">
              <text
                v-for="(part, i) in exampleParts"
                :key="i"
                :class="{ highlight: part.match }"
              >
                {{ part.text }}
              </text>
            </view>
            <view class="soft small spaced">
              <text class="green">例句翻译　</text>
              {{ w.zh }}
            </view>
          </view>
          <view class="inset">
            <Heading icon="book" title="同专题词汇" />
            <view class="grid three">
              <view
                v-for="x in related"
                :key="x.id"
                class="related"
                @tap="go('study', { id: x.id })"
              >
                {{ x.term }}
                <view>{{ x.meaning }}</view>
              </view>
            </view>
          </view>
          <view class="actions">
            <view class="ghost" @tap="toggle">
              {{ s.fav(w.id) ? "★ 已收藏" : "☆ 收藏" }}
            </view>
            <view class="ghost" @tap="writeNote">✎ 记笔记</view>
          </view>
          <view v-if="session" class="actions">
            <view
              v-for="(label, i) in ['不认识', '有印象', '认识']"
              :key="label"
              :class="['rate', 'tone' + [2, 1, 0][i]]"
              @tap="grade(i)"
            >
              {{ label }}
            </view>
          </view>
        </template>
      </view>
      <view v-else-if="session" class="card fluid-section empty">
        <Ico n="book" :size="60" />
        <view class="sectiontitle">
          {{ total ? "本轮学习已完成" : "当前没有待学词条" }}
        </view>
        <view class="muted">本轮完成 {{ session.seen.length }} 个不同词条</view>
        <view class="ghost spaced" @tap="back">返回</view>
      </view>
      <Encourage
        v-if="s.o"
        :msg="
          s.o.unlocked.filter((x) => x.kind === 'message').slice(-1)[0]?.body
        "
      />
      <view v-if="id && w" class="card">
        <Heading icon="book" title="音标与参考资料" />
        <view class="muted">{{ w.basis }}</view>
        <view
          class="listline small"
          v-for="r in s.sources.filter((x) => w.sources.includes(x[0]))"
          :key="r[0]"
          @tap="copySource(r[3])"
        >
          {{ r[0] }} · {{ r[1] }}　›
        </view>
      </view>
      <view class="back" @tap="back">‹ 返回上一页</view>
    </view>
  </view>
</template>
<script setup lang="ts">
import { ref, computed } from "vue";
import { onLoad } from "@dcloudio/uni-app";
import {
  useScreen,
  api,
  guarded,
  go,
  back,
  pic,
  speak,
  stopSound,
  toast,
} from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Ico from "../../components/Ico.vue";
import Status from "../../components/Status.vue";
import Encourage from "../../components/Encourage.vue";
const s = useScreen(),
  session = ref<any>(null),
  id = ref(""),
  kind = ref("new"),
  failure = ref(""),
  reveal = ref(true),
  total = computed(() => new Set(session.value?.queue).size);
const w = computed(() =>
    s.word(id.value || session.value?.queue[session.value.cursor]),
  ),
  related = computed(() =>
    s.words
      .filter((x) => x.category === w.value?.category && x.id !== w.value?.id)
      .slice(0, 3),
  ),
  title = computed(() =>
    id.value ? "词条详情" : kind.value === "new" ? "今日新词学习" : "词汇复习",
  );
const exampleParts = computed(() => {
  if (!w.value) return [];
  const en = w.value.en,
    t = w.value.term;
  const i = en.toLowerCase().indexOf(t.toLowerCase());
  return i < 0
    ? [{ text: en, match: false }]
    : [
        { text: en.slice(0, i), match: false },
        { text: en.slice(i, i + t.length), match: true },
        { text: en.slice(i + t.length), match: false },
      ];
});
async function init() {
  try {
    failure.value = "";
    if (!s.o) await s.refresh();
    if (id.value) {
      if (!s.word(id.value)) throw Error("词条未找到");
    } else session.value = await api("/study", "POST", { kind: kind.value });
    reveal.value = !!id.value || !s.o.settings.memory;
  } catch (e: any) {
    failure.value = e.message;
  }
}
onLoad((p) => {
  id.value = p?.id || "";
  kind.value = p?.kind || "new";
  init();
});
const toggle = guarded(() => s.toggle(w.value.id)),
  grade = guarded(async (v: number) => {
    stopSound();
    session.value = await api("/study/" + session.value.id, "POST", {
      cursor: session.value.cursor,
      grade: v,
    });
    reveal.value = !s.o.settings.memory;
    await s.refresh();
    uni.pageScrollTo({ scrollTop: 0, duration: 0 });
  });
function copySource(url: string) {
  uni.setClipboardData({ data: url });
}
function writeNote() {
  const wid = w.value.id;
  uni.showModal({
    title: "学习笔记",
    editable: true,
    confirmText: "保存",
    cancelText: "取消",
    placeholderText: "写下你的理解",
    content: s.o.notes.find((n: any) => n.wid === wid)?.body || "",
    success: guarded(async (r: any) => {
      if (r.confirm) {
        await api("/note/" + wid, "PUT", { body: r.content || "" });
        await s.refresh();
        toast("笔记已保存");
      }
    }),
  });
}
</script>
<style scoped>
.highlight {
  background: #d9f5e5;
  font-weight: 650;
  color: #17553b;
  border-radius: 8rpx;
}
.studyprogress {
  width: 42%;
  font-size: 20rpx;
  color: #117f55;
}
.termcard {
  display: flex;
  align-items: center;
  gap: 8rpx;
  background: linear-gradient(140deg, #fefffc, #eff9ef);
  min-height: 215rpx;
}
.term {
  font-size: 48rpx;
  font-weight: 750;
  color: #064538;
  line-height: 1.12;
  margin: 4rpx 0 12rpx;
}
.machine {
  width: 36%;
  height: 170rpx;
  mix-blend-mode: multiply;
}
.phon {
  display: flex;
  align-items: center;
  gap: 8rpx;
  font-size: 22rpx;
  margin-top: 6rpx;
  overflow-wrap: anywhere;
}
.speaker {
  display: flex;
  align-items: center;
  justify-content: center;
  background: white;
  border: 1rpx solid #addcc5;
  border-radius: 40rpx;
  width: 49rpx;
  height: 33rpx;
}
.meaning {
  margin-top: 9rpx;
  background: #fff0df;
  border-radius: 30rpx;
  padding: 6rpx 10rpx;
  font-weight: 700;
}
.meaning text {
  font-size: 17rpx;
  font-weight: 400;
}
.related,
.rate {
  text-align: center;
  border-radius: 24rpx;
  padding: 9rpx 6rpx;
}
.related {
  background: #dff5e9;
  font-size: 17rpx;
  overflow-wrap: anywhere;
}
.rate {
  font-size: 25rpx;
  font-weight: 650;
}
.empty .ico {
  margin: auto;
}
</style>
