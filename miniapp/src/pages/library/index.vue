<template>
  <view class="screen screen-library">
    <Hero
      type="library"
      title="行业词库"
      :sub="'查词 · 学词 · 积累专业词汇，\n让制冷空调英语更简单！'"
    />
    <view class="body">
      <view class="searchbox">
        <Ico n="search" />
        <input
          v-model="query"
          placeholder="搜索英文、中文、缩写或冷媒代号"
          confirm-type="search"
          @confirm="limit = 20"
        />
        <view class="primary" @tap="limit = 20">搜索</view>
      </view>
      <view class="filters">
        <view
          v-for="(f, i) in filters"
          :key="f"
          class="pill"
          :class="{ active: filter === f }"
          @tap="choose(f)"
        >
          <Ico
            v-if="i"
            :n="['', 'crown', 'star', 'book', 'cycle'][i]"
            :size="23"
          />
          {{ f }}
        </view>
      </view>
      <Status />
      <template v-if="s.o">
        <view class="card">
          <Heading
            icon="layers"
            title="按主题分类学习"
            hint="🌱 选择主题，系统掌握行业词汇"
          />
          <view class="grid three">
            <view
              v-for="(c, i) in cats"
              :key="c"
              :class="['cat', 'tone' + i, { selected: category === c }]"
              @tap="setCat(c)"
            >
              <image
                class="catart"
                :src="'/static/art/equip' + (i + 1) + '.png'"
                mode="aspectFit"
              />
              <view>
                <view class="bold">{{ catLabels[i] }}</view>
                <text>{{ numbers[c] }} 个词</text>
                <view class="row">
                  <view class="bar">
                    <view :style="{ width: done(c) + '%' }" />
                  </view>
                  <text>{{ done(c) }}%</text>
                </view>
              </view>
            </view>
          </view>
          <view class="more" @tap="showCats = !showCats">
            {{ showCats ? "收起专题" : "全部 25 个专题" }} ﹀
          </view>
          <view v-if="showCats" class="chiprow">
            <view
              v-for="c in Object.keys(numbers)"
              :key="c"
              class="pill"
              :class="{ active: c === category }"
              @tap="setCat(c)"
            >
              <image
                v-if="s.categoryArt[c]"
                :src="asset(s.categoryArt[c])"
                mode="aspectFit"
                style="
                  width: 40rpx;
                  height: 40rpx;
                  display: inline-block;
                  vertical-align: middle;
                "
              />
              {{ c }}
            </view>
          </view>
        </view>
        <view class="card fluid-section">
          <Heading icon="book" :title="'词汇列表（' + results.length + '）'">
            <picker :range="sorts" @change="sort = Number($event.detail.value)">
              <text class="pill">{{ sorts[sort] }} ﹀</text>
            </picker>
          </Heading>
          <view v-if="category" class="tag" @tap="category = ''">
            {{ category }}　×
          </view>
          <view v-if="!results.length" class="empty">还没有符合条件的词条</view>
          <view
            v-for="w in results.slice(0, limit)"
            :key="w.id"
            class="wordrow"
            @tap="go('study', { id: w.id })"
          >
            <image :src="pic(w)" class="thumb" mode="aspectFit" />
            <view class="grow">
              <view class="wordname">
                {{ w.term }}
                <text class="tag">
                  {{ s.o.learned.includes(w.id) ? "已学" : w.level }}
                </text>
              </view>
              <view class="row">
                <text>{{ w.meaning }}</text>
                <view
                  class="pronounce"
                  @tap.stop="speak(w, s.o.settings.accent)"
                >
                  <Ico n="sound" :size="24" />
                </view>
              </view>
              <view class="excerpt">{{ w.note }}</view>
            </view>
            <view class="star" @tap.stop="toggle(w.id)">
              {{ s.fav(w.id) ? "★" : "☆" }}
            </view>
          </view>
          <view v-if="limit < results.length" class="more" @tap="limit += 20">
            加载更多词条 ﹀
          </view>
        </view>
      </template>
    </view>
  </view>
</template>
<script setup lang="ts">
import { ref, computed, watch } from "vue";
import { onReachBottom } from "@dcloudio/uni-app";
import {
  useScreen,
  asset,
  cats,
  catLabels,
  pic,
  go,
  extra,
  guarded,
  speak,
} from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Ico from "../../components/Ico.vue";
import Status from "../../components/Status.vue";
const s = useScreen(),
  query = ref(""),
  category = ref(""),
  filter = ref("全部"),
  filters = ["全部", "核心词汇", "已收藏", "缩写", "易混词"],
  sorts = ["默认排序", "英文 A–Z", "进阶优先"],
  sort = ref(0),
  limit = ref(20),
  showCats = ref(false);
const numbers = computed(() => {
  const n: any = {};
  s.words.forEach((w) => (n[w.category] = (n[w.category] || 0) + 1));
  return n;
});
function done(c: string) {
  return Math.round(
    (s.words.filter((w) => w.category === c && s.o.mastered.includes(w.id))
      .length *
      100) /
      numbers.value[c],
  );
}
function choose(f: string) {
  if (f === "缩写" || f === "易混词")
    return extra(f === "缩写" ? "abbr" : "pairs");
  filter.value = f;
  if (f === "全部") {
    category.value = "";
    query.value = "";
  }
}
function setCat(c: string) {
  category.value = c === category.value ? "" : c;
}
const results = computed(() => {
  const q = query.value.trim().toLowerCase();
  const a = s.words.filter(
    (w) =>
      (!category.value || w.category === category.value) &&
      (filter.value !== "核心词汇" || w.level === "核心") &&
      (filter.value !== "已收藏" || s.fav(w.id)) &&
      [w.term, w.meaning, w.abbr, w.aliases].some((v) =>
        v.toLowerCase().includes(q),
      ),
  );
  if (sort.value === 1) a.sort((x, y) => x.term.localeCompare(y.term));
  if (sort.value === 2) a.sort((x, y) => y.level.localeCompare(x.level));
  return a;
});
watch([query, filter, category, sort], () => (limit.value = 20));
onReachBottom(() => (limit.value += 20));
const toggle = guarded((id: string) => s.toggle(id));
</script>
<style scoped>
.searchbox,
.filters,
.cat,
.wordrow {
  display: flex;
  align-items: center;
}
.searchbox {
  background: #fff;
  border: 2rpx solid #a3d9bf;
  border-radius: 70rpx;
  padding: 5rpx 6rpx 5rpx 22rpx;
  gap: 12rpx;
}
.searchbox input {
  flex: 1;
  min-width: 0;
  font-size: 23rpx;
}
.searchbox .primary {
  padding: 8rpx 25rpx;
}
.filters {
  justify-content: space-between;
  gap: 4rpx;
  margin: 13rpx 0;
}
.filters .pill {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4rpx;
  white-space: nowrap;
  flex: 1;
  padding: 8rpx 1rpx;
}
.cat {
  border: 2rpx solid transparent;
  padding: 10rpx 5rpx;
  gap: 6rpx;
  border-radius: 18rpx;
  min-height: 105rpx;
  font-size: 20rpx;
}
.cat.selected {
  border-color: #188f65;
}
.catart {
  width: 37%;
  height: 82rpx;
  mix-blend-mode: multiply;
}
.cat > view {
  flex: 1;
}
.cat text {
  font-size: 16rpx;
}
.cat .bar {
  height: 7rpx;
}
.cat .row {
  gap: 4rpx;
}
.more {
  text-align: center;
  font-size: 19rpx;
  color: #36806b;
  padding-top: 10rpx;
}
.pronounce {
  padding: 4rpx 10rpx;
}
.wordrow {
  border: 1rpx solid #dceee4;
  border-radius: 18rpx;
  padding: 8rpx;
  gap: 12rpx;
  margin-top: 8rpx;
}
.thumb {
  width: 98rpx;
  height: 93rpx;
  background: #f0f8f4;
  border-radius: 14rpx;
}
.wordname {
  font-size: 25rpx;
  color: #0c4736;
  font-weight: 700;
  overflow-wrap: anywhere;
}
.excerpt {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #576961;
  font-size: 18rpx;
}
.star {
  color: #de9c2c;
  padding: 11rpx;
  font-size: 35rpx;
}
</style>
