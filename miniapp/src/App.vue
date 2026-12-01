<script setup lang="ts">
import { onHide, onShow, onLaunch } from "@dcloudio/uni-app";
import { stopSound, api, signedOut, useData } from "./service";
import { syncPending, notebook, offlineOwner } from "./offline";
const flush = async () => {
  if (signedOut.value || !offlineOwner.value || !notebook().pending.length) return;
  await syncPending(api);
  if (!signedOut.value && !notebook().pending.length) await useData().refresh();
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
