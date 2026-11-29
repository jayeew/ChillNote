<template>
  <view class="screen screen-profile">
    <Hero
      type="profile"
      :avatar="asset(o?.settings.avatar)"
      :title="o?.settings.name || '梦聪'"
      sub="每天进步一点点～"
    />
    <view class="body">
      <Status />
      <template v-if="o">
        <view class="card fluid-section">
          <Heading
            icon="chart"
            title="我的学习数据"
            hint="🌱 坚持学习，遇见更好的自己！"
          />
          <view class="grid four">
            <view
              v-for="(v, i) in stats"
              :key="v[0]"
              :class="['bigstat', 'tone' + i]"
            >
              <Ico :n="v[2]" :size="39" />
              <view>{{ v[0] }}</view>
              <view class="count">
                {{ v[1] }}
                <text>{{ v[3] }}</text>
              </view>
            </view>
          </view>
        </view>
        <view class="card fluid-section">
          <Heading
            icon="calendar"
            title="本周学习情况"
            :hint="'本周共学 ' + o.weekly + ' 词'"
          />
          <view class="row">
            <view class="axis">
              <text>{{ chartMax }}</text>
              <text>{{ chartMax / 2 }}</text>
              <text>0</text>
            </view>
            <view class="plot">
              <view v-for="(n, i) in o.week" :key="i" class="col">
                <text>{{ n }}</text>
                <view
                  :style="{
                    height: (n / chartMax) * 105 + 'rpx',
                  }"
                />
                <text>周{{ "一二三四五六日"[i] }}</text>
              </view>
            </view>
            <view class="summary">
              <view class="row bold">
                <Ico n="calendar" :size="26" />
                本周小结
              </view>
              <view>✓ 学习 {{ o.week.filter((x) => x > 0).length }} 天</view>
              <view>✓ 共学习 {{ o.weekly }} 词</view>
            </view>
          </view>
        </view>
        <view class="card grid four">
          <view
            v-for="(a, i) in links"
            :key="a[0]"
            :class="['quick', 'tone' + i]"
            @tap="extra(a[0])"
          >
            <Ico :n="a[2]" :size="43" />
            {{ a[1] }} ›
          </view>
        </view>
        <Encourage
          title="嘉意专属留言"
          :msg="
            o.unlocked.filter((x) => x.kind === 'message').slice(-1)[0]?.body
          "
        />
        <Garden :peak="o.peak" />
        <view class="card between" @tap="extra('calendar')">
          <text>学习日历与专题进度</text>
          <text>查看 ›</text>
        </view>
        <view class="card between" @tap="extra('history')">
          <text>考试历史</text>
          <text>查看 ›</text>
        </view>
      </template>
    </view>
  </view>
</template>
<script setup lang="ts">
import { computed } from "vue";
import { useScreen, extra, pct, asset } from "../../service";
import Ico from "../../components/Ico.vue";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Encourage from "../../components/Encourage.vue";
import Garden from "../../components/Garden.vue";
import Status from "../../components/Status.vue";
const s = useScreen(),
  o = computed(() => s.o),
  chartMax = computed(
    () => 2 * Math.ceil(Math.max(2, ...(o.value?.week || [])) / 2),
  ),
  stats = computed(() => [
    ["累计学习", o.value.total, "layers", "词"],
    ["已掌握", o.value.master, "crown", "词"],
    ["连续打卡", o.value.streak, "calendar", "天"],
    ["平均正确率", pct(o.value.accuracy), "ring", ""],
  ]),
  links = [
    ["favorite", "我的收藏", "heart"],
    ["notes", "学习笔记", "notes"],
    ["awards", "成就徽章", "award"],
    ["settings", "学习设置", "settings"],
  ];
</script>
<style scoped>
.axis {
  height: 116rpx;
  margin-top: 11rpx;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  color: #678275;
  font-size: 16rpx;
}

.plot {
  height: 165rpx;
  flex: 2;
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  background: repeating-linear-gradient(
    to top,
    transparent 0,
    transparent 31rpx,
    #eaf1ed 32rpx
  );
  border-bottom: 1rpx solid #d0dfd7;
}
.col {
  text-align: center;
  font-size: 16rpx;
  color: #507366;
}
.col view {
  min-height: 2rpx;
  width: 31rpx;
  background: linear-gradient(#8ad995, #49b77d);
  border-radius: 9rpx 9rpx 0 0;
}
.summary {
  background: #edf8ef;
  border-radius: 16rpx;
  padding: 13rpx;
  font-size: 19rpx;
  line-height: 1.85;
}
.quick {
  font-size: 20rpx;
}
</style>
