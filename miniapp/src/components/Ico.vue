<template>
  <image
    :src="'/static/icons/' + n + '.png'"
    class="ico"
    mode="aspectFit"
    :style="{ width: size + 'rpx', height: size + 'rpx' }"
  />
</template>
<script setup lang="ts">
withDefaults(defineProps<{ n: string; size?: number }>(), { size: 32 });
</script>
