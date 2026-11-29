<script setup lang="ts">
import { onHide, onShow, onLaunch } from "@dcloudio/uni-app";
import { stopSound, api } from "./service";
import { syncPending } from "./offline";
const flush = () => {
  void syncPending(api);
};
let retry: ReturnType<typeof setInterval>;
onShow(() => {
  flush();
  clearInterval(retry);
  retry = setInterval(flush, 60000);
});
onLaunch(() => {
  uni.onNetworkStatusChange(({ isConnected }) => {
    if (isConnected) flush();
  });
});
onHide(() => {
  clearInterval(retry);
  stopSound();
});
</script>
<style lang="scss">
@import "./theme.scss";
</style>
