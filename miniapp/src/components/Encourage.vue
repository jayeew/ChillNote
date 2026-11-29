<template>
  <view class="encourage" @tap="extra('messages')">
    <Ico n="heart" :size="57" />
    <view class="encopy">
      <view class="bold">{{ title || "来自嘉意的小鼓励" }} ♡</view>
      <text>{{ msg }}</text>
    </view>
    <image class="bunny" src="/static/art/bunny.png" mode="aspectFit" />
  </view>
</template>
<script setup lang="ts">
import Ico from "./Ico.vue";
import { extra } from "../service";
defineProps<{ msg: string; title?: string }>();
</script>
