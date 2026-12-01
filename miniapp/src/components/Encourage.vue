<template>
  <view class="encourage" @tap="onTap">
    <Ico n="heart" :size="57" />
    <view class="encopy">
      <view class="bold">{{ title || "来自嘉意的小鼓励" }} ♡</view>
      <text>{{ msg }}</text>
    </view>
    <image class="bunny" src="/static/art/bunny.png" mode="aspectFit" />
    <text
      v-for="heart in hearts"
      :key="heart.id"
      class="floating-heart"
      aria-hidden="true"
      :style="heart.style"
      @animationend="removeHeart(heart.id)"
    >♥</text>
  </view>
</template>
<script setup lang="ts">
import { ref } from "vue";
import Ico from "./Ico.vue";
import { extra } from "../service";
const props = defineProps<{ msg: string; title?: string; openMessages?: boolean }>();
const colors = ["#f54f78", "#ff7895", "#e84270", "#fc6979"];
const hearts = ref<{ id: number; style: Record<string, string> }[]>([]);
let nextId = 0;

function onTap(event: any) {
  if (props.openMessages) return extra("messages");
  const point = event.changedTouches?.[0] || event.touches?.[0] || event;
  const x = point.clientX ?? event.detail?.x;
  const y = point.clientY ?? event.detail?.y;
  const drift = Math.round(Math.random() * 50 - 25);
  hearts.value.push({
    id: ++nextId,
    style: {
      left: x == null ? "50%" : x + "px",
      top: y == null ? "65%" : y + "px",
      color: colors[nextId % colors.length],
      fontSize: (25 + Math.random() * 11) + "px",
      "--drift": drift + "px",
      "--sway": (-drift / 2) + "px",
    },
  });
}

function removeHeart(id: number) {
  hearts.value = hearts.value.filter(heart => heart.id !== id);
}
</script>

<style scoped>
.floating-heart {
  position: fixed;
  z-index: 100;
  pointer-events: none;
  line-height: 1;
  text-shadow: 0 1px 3px #ad22454a;
  animation: float-heart 1.15s ease-out both;
}
@keyframes float-heart {
  0% { opacity: .85; transform: translate(-50%, -65%) scale(.5); }
  18% { opacity: 1; transform: translate(-50%, -32px) scale(1.14); }
  60% { opacity: 1; transform: translate(calc(-50% + var(--sway)), -80px) scale(1); }
  100% { opacity: 0; transform: translate(calc(-50% + var(--drift)), -145px) scale(.78); }
}
</style>
