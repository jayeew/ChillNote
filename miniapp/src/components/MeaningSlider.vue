<template>
  <view class="archery">
    <image class="character" src="/static/art/archer-girl.png" mode="aspectFit" />
    <view class="lane">
      <view class="track" />
      <movable-area class="arrow-area">
        <movable-view class="arrow-thumb" direction="horizontal" :disabled="revealed"
          :inertia="false" :out-of-bounds="false" :x="revealed ? travel : 0"
          @touchstart="measure" @change="move">
          <view class="arrow"><view class="feather" /><view class="shaft" /><text class="tip">♥</text></view>
        </movable-view>
      </movable-area>
      <text class="caption">{{ revealed ? "已揭晓" : "给嘉意发射爱心才能知道答案哦" }}</text>
    </view>
    <image class="character" src="/static/art/target-boy.png" mode="aspectFit" />
  </view>
</template>
<script setup lang="ts">
import { getCurrentInstance, onMounted, ref } from "vue";
const props = defineProps<{ revealed: boolean }>();
const emit = defineEmits<{ (event: "reveal"): void }>();
const instance = getCurrentInstance();
const travel = ref(0);
function measure() {
  const query = uni.createSelectorQuery().in(instance!.proxy!);
  query.select(".arrow-area").boundingClientRect();
  query.select(".arrow-thumb").boundingClientRect();
  query.exec(([area, thumb]) => {
    if (area && thumb) travel.value = area.width - thumb.width;
  });
}
onMounted(measure);
function move(event: { detail: { source: string; x: number } }) {
  if (!props.revealed && event.detail.source === "touch" &&
      travel.value > 0 && event.detail.x >= travel.value - 1) emit("reveal");
}
</script>
<style scoped>
.archery {
  display: flex;
  align-items: center;
  padding: 12rpx 8rpx;
  margin: 14rpx 0;
  border: 1rpx solid #f6d9df;
  border-radius: 22rpx;
  background: linear-gradient(105deg, #fffcf6, #fff2f5);
}
.character { width: 125rpx; height: 116rpx; flex: none; }
.lane { flex: 1; min-width: 0; position: relative; text-align: center; }
.track {
  position: absolute; left: 17px; right: 17px; top: 18px; height: 8px;
  border-radius: 8px; background: linear-gradient(90deg, #fae5ce, #ffaac0 55%, #ec4a85);
}
.arrow-area { width: 100%; height: 44px; }
.arrow-thumb {
  width: 44px; height: 44px; display: flex; align-items: center; justify-content: center;
}
.arrow {
  display: flex; position: relative; align-items: center; justify-content: center;
  width: 37px; height: 27px; border-radius: 16px; background: #fff;
  border: 1px solid #f5b9c8; box-shadow: 0 2px 6px #9d365624;
}
.feather { width: 6px; height: 7px; border-left: 2px solid #ce5674; transform: skewX(24deg); }
.shaft { width: 14px; height: 2px; margin-left: -5px; background: #bd4b69; }
.tip { color: #e44978; font-size: 18px; line-height: 1; margin-left: -4px; transform: rotate(-90deg); }
.caption { color: #96546b; font-size: 20rpx; }
</style>
