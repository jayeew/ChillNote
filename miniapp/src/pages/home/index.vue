<template>
  <view class="screen screen-home">
    <Hero
      type="home"
      :title="(o?.settings.name || '梦聪') + '，今天也要加油呀！'"
      sub="每天记住几个单词，慢慢积累大大的进步。"
      :action="allDone ? '继续自由学习' : '开启今日学习'"
      @start="start"
    />
    <view class="body">
      <Status />
      <view class="card between" @tap="go('offline')"
        ><text>离线学习与练习</text><text class="green">发音缓存 ›</text></view
      >
      <template v-if="o">
        <view class="card fluid-section">
          <Heading
            icon="clipboard"
            title="今日学习任务"
            hint="❄ 围绕工业冷水机、制冷与热泵的核心词汇"
          />
          <view class="grid four">
            <view
              v-for="(t, i) in tasks"
              :key="t[0]"
              :class="['task', 'tone' + i]"
              @tap="open(t[0])"
            >
              <Ico :n="t[2]" :size="53" />
              <view>{{ t[1] }}</view>
              <view class="count">
                {{ o.left[t[0]] }}
                <text>{{ i === 3 ? "题" : "个" }}</text>
                <text class="chev">›</text>
              </view>
            </view>
          </view>
        </view>
        <view class="card fluid-section">
          <Heading
            icon="chart"
            title="学习进度概览"
            hint="🌱 坚持学习，词汇量不断提升！"
          />
          <view class="grid four">
            <view v-for="(v, i) in stats" :key="v[0]" class="stat">
              <view class="statlabel">
                <Ico :n="v[2]" :size="28" />
                {{ v[0] }}
              </view>
              <view class="count">
                {{ v[1] }}
                <text>{{ i === 0 ? "天" : i === 3 ? "" : "个" }}</text>
              </view>
            </view>
          </view>
        </view>
        <view v-if="o.settings.remind" class="card row small">
          <Ico n="calendar" />
          今日学习提醒　{{ o.settings.reminder }}
        </view>
        <Encourage
          :msg="
            o.unlocked.filter((x) => x.kind === 'message').slice(-1)[0]?.body
          "
        />
        <Garden :peak="o.peak" />
      </template>
    </view>
  </view>
</template>
<script setup lang="ts">
import { computed } from "vue";
import { useScreen, go, exam, tab, pct } from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Ico from "../../components/Ico.vue";
import Encourage from "../../components/Encourage.vue";
import Garden from "../../components/Garden.vue";
import Status from "../../components/Status.vue";
const s = useScreen(),
  o = computed(() => s.o),
  tasks = [
    ["new", "新词学习", "book"],
    ["review", "复习", "cycle"],
    ["wrong", "错词强化", "target"],
    ["quiz", "每日小考", "clipboard"],
  ];
const stats = computed(() => [
  ["连续打卡天数", o.value.streak, "calendar"],
  ["累计学习词汇", o.value.total, "layers"],
  ["已掌握词汇", o.value.master, "crown"],
  ["今日正确率", pct(o.value.todayAccuracy), "ring"],
]);
const allDone = computed(
  () => o.value && tasks.every((t) => !o.value.left[t[0]]),
);
function open(kind: string) {
  if (kind === "quiz") exam();
  else if (kind === "wrong") exam("wrong", "wrong");
  else go("study", { kind });
}
function start() {
  if (s.error) return go("offline");
  if (o.value) {
    const t = tasks.find((t) => o.value.left[t[0]]);
    if (t) open(t[0]);
    else tab("library");
  }
}
</script>
