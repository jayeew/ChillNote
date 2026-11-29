<template>
  <view class="heading">
    <view class="headingname">
      <Ico :n="icon" :size="33" />
      {{ title }}
    </view>
    <text v-if="hint" class="hint">{{ hint }}</text>
    <slot />
  </view>
</template>
<script setup lang="ts">
import Ico from "./Ico.vue";
defineProps<{ icon: string; title: string; hint?: string }>();
</script>
