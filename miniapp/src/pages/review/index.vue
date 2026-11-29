<template>
  <view class="screen screen-review">
    <Hero
      type="review"
      title="高效复习，巩固每一个词！"
      sub="智能安排复习计划，重点强化错题与薄弱词。"
    />
    <view class="body">
      <Status />
      <template v-if="o">
        <view class="card fluid-section">
          <Heading
            icon="clipboard"
            title="今日复习"
            hint="❄ 智能复习 + 错题强化，记得更牢！"
          />
          <view class="row">
            <view class="reviewnums">
              <view>
                <Ico n="book" :size="47" />
                <view>
                  待复习
                  <view class="count">
                    {{ o.left.review }}
                    <text>个词</text>
                  </view>
                </view>
              </view>
              <view>
                <Ico n="target" :size="47" />
                <view>
                  错题待巩固
                  <view class="count pink">
                    {{ o.wrong.length }}
                    <text>个</text>
                  </view>
                </view>
              </view>
            </view>
            <image
              class="rabbit"
              mode="aspectFit"
              src="/static/art/review-bunny.png"
            />
          </view>
          <view class="grid three spaced">
            <view
              class="quick tone0"
              @tap="go('study', { kind: o.left.review ? 'review' : 'free' })"
            >
              <text class="reviewcta">
                {{ o.left.review ? "开始智能复习" : "开始自由复习" }} ›
              </text>
              <view class="muted">智能间隔 · 科学复习</view>
            </view>
            <view class="quick tone2" @tap="exam('wrong', 'wrong')">
              错词强化 ›
              <view class="muted">集中攻克易错词</view>
            </view>
            <view class="quick tone3" @tap="go('study', { kind: 'favorite' })">
              收藏复习 ›
              <view class="muted">复习我的收藏词</view>
            </view>
          </view>
        </view>
        <view class="card fluid-section">
          <Heading
            icon="chart"
            title="复习进度与记忆计划"
            hint="🌱 按记忆间隔安排复习"
          />
          <view class="between inset">
            <view class="row">
              <view
                class="reviewring"
                :style="{
                  background:
                    'conic-gradient(#28ad75 ' + reviewPercent + '%, #e1ece5 0)',
                }"
              >
                <view><Ico n="book" :size="31" /></view>
              </view>
              <view>
                今日已复习
                <view class="count">
                  {{ o.tasks.review.length - o.left.review }}
                  <text>/ {{ o.tasks.review.length }} 个</text>
                </view>
              </view>
            </view>
            <view>
              <view>下次复习（智能间隔）</view>
              <text class="tag">明天 · {{ o.tomorrow }} 个词</text>
            </view>
          </view>
        </view>
        <view class="card fluid-section">
          <Heading
            @tap="extra('wrong')"
            icon="target"
            title="错题本"
            :hint="'共 ' + o.wrong.length + ' 个错词待巩固'"
          />
          <view v-if="o.wrong.length" class="grid three">
            <view
              v-for="r in o.wrong.slice(0, 3)"
              :key="r.wid"
              class="inset small"
              @tap="extra('wrong')"
            >
              <text class="bold">{{ s.word(r.wid)?.term }}</text>
              <view>{{ s.word(r.wid)?.meaning }}</view>
              <text class="pink">错 {{ r.count }} 次</text>
            </view>
          </view>
          <view v-else class="soft muted">
            今天还没有错题。小考中答错的词会收录在这里。
          </view>
        </view>
        <view v-if="pair" class="card fluid-section" @tap="extra('pairs')">
          <Heading
            icon="layers"
            title="易混词辨析"
            hint="区分易混词，避免再次出错！"
          />
          <view class="row">
            <image
              class="art"
              src="/static/art/books-bulb.png"
              mode="aspectFit"
            />
            <view class="quick tone0 grow">{{ pair[2] }}</view>
            <text class="tag">VS</text>
            <view class="quick tone2 grow">{{ pair[3] }}</view>
          </view>
          <view class="detailtext spaced">{{ pair[4] }}</view>
        </view>
      </template>
    </view>
  </view>
</template>
<script setup lang="ts">
import { computed } from "vue";
import { useScreen, go, exam, extra } from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Ico from "../../components/Ico.vue";
import Status from "../../components/Status.vue";
const s = useScreen(),
  o = computed(() => s.o),
  reviewPercent = computed(() =>
    o.value?.tasks.review.length
      ? 100 * (1 - o.value.left.review / o.value.tasks.review.length)
      : 0,
  ),
  pair = computed(
    () => s.pairs[Math.floor(Date.now() / 86400000) % s.pairs.length],
  );
</script>
<style scoped>
.reviewcta {
  display: inline-block;
  padding: 5rpx 13rpx;
  color: white;
  border-radius: 100rpx;
  background: linear-gradient(130deg, #61c996, #138c63);
}
.reviewring,
.reviewring > view {
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
}
.reviewring {
  width: 78rpx;
  height: 78rpx;
}
.reviewring > view {
  width: 57rpx;
  height: 57rpx;
  background: white;
}

.reviewnums {
  display: flex;
  flex: 1;
  background: linear-gradient(110deg, #e6f6ee, #fff0ef);
  padding: 19rpx 6rpx;
  border-radius: 20rpx;
  font-size: 20rpx;
  font-weight: 600;
}
.reviewnums > view {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10rpx;
  flex: 1;
}
.rabbit {
  width: 24%;
  height: 112rpx;
}
.quick .muted {
  font-size: 17rpx;
  font-weight: 400;
  margin-top: 8rpx;
}
</style>
