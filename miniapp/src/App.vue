<script setup lang="ts">
import { onHide } from "@dcloudio/uni-app";
import { stopSound } from "./service";
onHide(stopSound);
</script>
<style lang="scss">
@import "./theme.scss";
</style>
