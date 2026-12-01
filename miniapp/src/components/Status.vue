<template>
  <view v-if="signedOut" class="card center"><button class="primary" @tap="enter">登录并继续学习</button></view>
  <view v-else-if="s.error || !s.o" class="card empty" @tap="s.refresh()">
    {{ s.error ? s.error + " · 点击重试" : "正在打开学习手册…" }}
  </view>
</template>
<script setup lang="ts">
import { useData, signedOut, signIn, guarded } from "../service";
const s = useData();
const enter = guarded(signIn);
</script>
