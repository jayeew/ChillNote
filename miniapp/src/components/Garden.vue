<template>
  <view class="garden card" @tap="extra('garden')">
    <image
      class="gardenbg"
      :src="gardenUrl"
      @error="failed = true"
      mode="aspectFill"
    />
    <Heading
      icon="flower"
      title="我的学习小花园"
      hint="用学习的坚持，让小花慢慢长大～"
    />
    <view class="gardenpanel">
      <view class="row">
        <text class="bold">小花成长进度</text>
        <text class="tag">Lv.{{ level + 1 }} {{ phaseNames[level] }}</text>
      </view>
      <view class="row">
        <view class="bar"><view :style="{ width: progress + '%' }" /></view>
        <text>{{ peak }} / {{ next }} 词</text>
      </view>
      <text>
        {{
          level === 6
            ? "全词库里程碑已解锁！"
            : "再掌握 " + (next - peak) + " 个词，解锁下一阶段"
        }}
      </text>
    </view>
  </view>
</template>
<script setup lang="ts">
import { computed, ref } from "vue";
import Heading from "./Heading.vue";
import { asset, extra, phases, phaseNames } from "../service";
const p = defineProps<{ peak: number }>();
const level = computed(() => phases.filter((n) => n <= p.peak).length - 1);
const failed = ref(false);
const gardenUrl = computed(() =>
  failed.value
    ? "/static/art/garden.jpg"
    : asset("/media/garden/stage-" + level.value + ".jpg"),
);
const next = computed(() => phases[Math.min(6, level.value + 1)]);
const progress = computed(() => Math.min(100, (p.peak / next.value) * 100));
</script>
