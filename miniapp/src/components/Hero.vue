<template>
  <view :class="['hero', 'hero-' + type]" :style="{ paddingTop: safe + 'px' }">
    <image
      class="herobg"
      :style="{ top: safe + 'px', height: 'calc(100% - ' + safe + 'px)' }"
      mode="aspectFill"
      :src="
        type === 'home'
          ? '/static/art/hero.jpg'
          : '/static/art/hero-compact.jpg'
      "
    />
    <view class="heroblend" :style="{ top: safe + 'px' }" />
    <view class="brand" @tap="secondary && back()">
      <Ico n="snow" :size="45" />
      <view>
        <view class="brandname">制冷空调词汇学习</view>
        <view class="brandsub">工业冷水机 · 制冷 · 热泵 专业英语</view>
      </view>
    </view>
    <view class="greeting" :class="{ personal: type === 'profile' }">
      <image
        v-if="type === 'profile'"
        class="avatar"
        :src="avatar || '/static/art/avatar.png'"
      />
      <view>
        <view class="headline">{{ title }}</view>
        <view class="subtitle">{{ sub }}</view>
      </view>
    </view>
    <view v-if="type === 'home'" class="herobtn primary" @tap="$emit('start')">
      ▶　{{ action }} 〉
    </view>
  </view>
</template>
<script setup lang="ts">
import Ico from "./Ico.vue";
import { back } from "../service";
withDefaults(
  defineProps<{
    type: string;
    title: string;
    sub: string;
    action?: string;
    avatar?: string;
    secondary?: boolean;
  }>(),
  { action: "开启今日学习" },
);
defineEmits(["start"]);
let safe = 0;
// #ifdef MP-WEIXIN
safe = uni.getMenuButtonBoundingClientRect().top;
// #endif
</script>
