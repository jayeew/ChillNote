<template>
  <view v-if="s.error || !s.o" class="card empty" @tap="s.refresh()">
    {{ s.error ? s.error + " · 点击重试" : "正在打开学习手册…" }}
  </view>
</template>
<script setup lang="ts">
import { useData } from "../service";
const s = useData();
</script>
