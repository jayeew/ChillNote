<template>
  <view class="screen screen-extra">
    <Hero
      type="study"
      :title="titles[kind]"
      sub="工业冷水机 · 制冷 · 热泵 专业英语"
      secondary
    />
    <view class="body">
      <view class="back" @tap="back">‹ 返回</view>
      <Status />
      <view v-if="s.o" class="card stack fluid-section">
        <Heading :icon="icons[kind] || 'book'" :title="titles[kind]" />
        <template v-if="kind === 'settings' && prefs">
          <view class="small muted">每日任务数量从下一学习日生效。</view>
          <view class="listline between" @tap="editAvatar">
            更换头像
            <image
              :src="asset(s.o.settings.avatar) || '/static/art/avatar.png'"
              class="art"
              mode="aspectFill"
            />
          </view>
          <view class="listline">
            昵称
            <input class="input" v-model="prefs.name" maxlength="20" />
          </view>
          <view v-for="f in fields" :key="f.key" class="listline between">
            <text>{{ f.label }}</text>
            <picker
              :range="f.labels"
              @change="prefs[f.key] = f.values[Number($event.detail.value)]"
            >
              <view class="pill">
                {{ f.labels[f.values.indexOf(prefs[f.key])] }} ﹀
              </view>
            </picker>
          </view>
          <view class="listline between">
            记忆模式
            <switch
              :checked="prefs.memory"
              color="#168a61"
              @change="prefs.memory = $event.detail.value"
            />
          </view>
          <view class="listline between">
            积压时减少次日新词
            <switch
              :checked="prefs.reduce"
              color="#168a61"
              @change="prefs.reduce = $event.detail.value"
            />
          </view>
          <view class="listline">
            <view class="bold">优先学习专题</view>
            <view class="chiprow">
              <view
                v-for="c in categories"
                :key="c"
                class="pill"
                :class="{ active: prefs.preferred.includes(c) }"
                @tap="prefCat(c)"
              >
                {{ c }}
              </view>
            </view>
          </view>
          <view class="listline between">
            站内学习提醒
            <switch
              :checked="prefs.remind"
              color="#168a61"
              @change="prefs.remind = $event.detail.value"
            />
          </view>
          <picker
            v-if="prefs.remind"
            mode="time"
            :value="prefs.reminder"
            @change="prefs.reminder = $event.detail.value"
          >
            <view class="pill">提醒时间　{{ prefs.reminder }}</view>
          </picker>
          <view class="primary" @tap="save">保存设置</view>
          <view class="ghost" @tap="logout">退出登录</view>
        </template>
        <template v-else-if="kind === 'garden'">
          <Garden :peak="s.o.peak" />
          <view v-for="(v, i) in phases" :key="v" class="between listline">
            <text>{{ phaseNames[i] }}</text>
            <text class="tag">
              {{ v }} 个已掌握词 · {{ s.o.peak >= v ? "已解锁" : "待成长" }}
            </text>
          </view>
        </template>
        <template v-else-if="kind === 'awards' || kind === 'messages'">
          <template v-if="kind === 'awards'">
            <view
              v-for="(a, idx) in achievements"
              :key="a[0]"
              class="row inset"
            >
              <image
                :src="asset('/media/badges/' + idx + '.png')"
                class="art"
                mode="aspectFit"
              />
              <view class="grow">{{ a[0] }}</view>
              <text class="tag">{{ a[1] ? "已达成" : "待解锁" }}</text>
            </view>
          </template>
          <view
            v-for="m in s.o.unlocked.filter(
              (x) => x.kind === (kind === 'awards' ? 'reward' : 'message'),
            )"
            :key="m.id"
            class="inset"
          >
            <view>{{ m.body }}</view>
            <view
              v-if="m.media && m.media.toLowerCase().includes('.mp3')"
              class="ghost"
              @tap="play(m.media)"
            >
              播放语音留言
            </view>
            <image
              v-else-if="m.media"
              :src="asset(m.media)"
              mode="widthFix"
              style="width: 100%"
            />
            <view v-if="m.kind === 'reward'" class="ghost" @tap="redeem(m)">
              {{
                m.redeemed === 2 ? "已核销" : m.redeemed ? "待核销" : "申请兑换"
              }}
            </view>
          </view>
        </template>
        <template v-else-if="kind === 'calendar'">
          <picker
            mode="date"
            fields="month"
            :value="month"
            @change="month = $event.detail.value.slice(0, 7)"
          >
            <view class="ghost">{{ month }} ﹀</view>
          </picker>
          <view class="calendar">
            <text
              v-for="d in dates"
              :key="d"
              :class="{
                marked: s.o.activity.includes(
                  month + '-' + String(d).padStart(2, '0'),
                ),
              }"
            >
              {{ d }}
            </text>
          </view>
          <view class="muted">绿色日期已打卡</view>
          <view class="sectiontitle">各专题掌握进度</view>
          <view class="listline between" v-for="c in categories" :key="c">
            {{ c }}
            <text class="tag">
              {{
                s.words.filter(
                  (w) => w.category === c && s.o.mastered.includes(w.id),
                ).length
              }}
              / {{ s.words.filter((w) => w.category === c).length }}
            </text>
          </view>
        </template>
        <template v-else-if="kind === 'history'">
          <view v-if="!s.o.history.length" class="empty">
            完成一次测验后，这里会记录成绩。
          </view>
          <view
            v-for="x in s.o.history.slice().reverse()"
            :key="x.id"
            class="listline between"
            @tap="history(x.id)"
          >
            {{ x.day }}
            <text>{{ x.correct }} / {{ x.total }}　查看解析 ›</text>
          </view>
        </template>
        <template v-else>
          <input v-model="query" class="input" placeholder="搜索词条或内容" />
          <template v-if="kind === 'favorite'">
            <view class="chiprow">
              <view
                v-for="f in folders"
                :key="f"
                class="pill"
                :class="{ active: folder === f }"
                @tap="folder = f"
              >
                {{ f }}
              </view>
            </view>
            <view class="actions">
              <view class="pill" @tap="editFolder(false)">新建分组</view>
              <template v-if="!['全部', '我的收藏'].includes(folder)">
                <view class="pill" @tap="editFolder(true)">改名</view>
                <view class="pill" @tap="deleteFolder">删除分组</view>
              </template>
            </view>
            <view class="actions">
              <view
                class="ghost"
                @tap="
                  go('study', {
                    kind: folder === '全部' ? 'favorite' : 'favorite:' + folder,
                  })
                "
              >
                收藏复习
              </view>
              <view class="ghost" @tap="exam('custom', 'favorite')">
                收藏测验
              </view>
            </view>
          </template>
          <view
            v-if="kind === 'wrong'"
            class="ghost"
            @tap="exam('wrong', 'wrong')"
          >
            开始错词强化
          </view>
          <view v-if="kind === 'wrong'" class="chiprow">
            <view
              v-for="(n, i) in ['待巩固', '已攻克']"
              :key="n"
              class="pill"
              :class="{ active: cleared === i }"
              @tap="cleared = i"
            >
              {{ n }}
            </view>
            <picker
              :range="wrongTypes"
              @change="wrongType = wrongTypes[$event.detail.value]"
            >
              <view class="pill">{{ wrongType }} ﹀</view>
            </picker>
            <view
              class="pill"
              @tap="
                wrongOrder = wrongOrder === '错次优先' ? '最近优先' : '错次优先'
              "
            >
              {{ wrongOrder }}
            </view>
          </view>
          <view v-if="!entries.length" class="empty">
            这里还没有符合条件的内容
          </view>
          <view
            v-for="(a, i) in entries.slice(0, limit)"
            :key="i"
            class="listline"
          >
            <view class="between">
              <view class="bold wrap" @tap="detail(a)">{{ a.title }}</view>
              <text v-if="a.wid" class="tag" @tap="detail(a)">词条 ›</text>
            </view>
            <view
              v-if="kind === 'wrong'"
              class="tag"
              @tap="retryOriginal(a.wid)"
            >
              重做原题 ›
            </view>
            <view class="small">{{ a.text }}</view>
            <view v-if="a.more" class="muted">{{ a.more }}</view>
            <view v-if="kind === 'favorite'" class="actions">
              <view class="pill" @tap="group(a.wid)">添加分组</view>
              <view class="pill" @tap="remove(a)">移出{{ a.folder }}</view>
            </view>
          </view>
          <view v-if="entries.length > limit" class="ghost" @tap="limit += 30">
            加载更多
          </view>
        </template>
      </view>
    </view>
  </view>
</template>
<script setup lang="ts">
import { setOwner } from "../../offline";
import { ref, computed, watch } from "vue";
import { onLoad } from "@dcloudio/uni-app";
import {
  useScreen,
  back,
  go,
  exam,
  tab,
  api,
  asset,
  play,
  uploadAvatar,
  toast,
  guarded,
  phases,
  phaseNames,
} from "../../service";
import Hero from "../../components/Hero.vue";
import Heading from "../../components/Heading.vue";
import Garden from "../../components/Garden.vue";
import Ico from "../../components/Ico.vue";
import Status from "../../components/Status.vue";
const s = useScreen(),
  kind = ref("favorite"),
  query = ref(""),
  limit = ref(30),
  folder = ref("全部"),
  prefs = ref<any>(null),
  titles: any = {
    favorite: "我的收藏",
    wrong: "错题本",
    notes: "学习笔记",
    settings: "学习设置",
    garden: "我的学习小花园",
    pairs: "易混词辨析",
    abbr: "缩写与代号",
    awards: "成就与奖励",
    messages: "专属留言",
    history: "考试历史",
    calendar: "学习日历与专题进度",
  },
  icons: any = {
    favorite: "heart",
    settings: "settings",
    garden: "flower",
    wrong: "target",
    awards: "award",
  };
onLoad((o) => (kind.value = o?.kind || "favorite"));
watch(
  () => s.o?.settings,
  (v) => {
    if (v && !prefs.value) prefs.value = { ...v };
  },
  { immediate: true },
);
const month = ref(new Date().toLocaleDateString("sv-SE").slice(0, 7)),
  dates = computed(() => {
    const [y, m] = month.value.split("-").map(Number);
    return Array.from({ length: new Date(y, m, 0).getDate() }, (_, i) => i + 1);
  });
const categories = computed(() => [...new Set(s.words.map((w) => w.category))]);
function prefCat(c: string) {
  const a = prefs.value.preferred;
  prefs.value.preferred = a.includes(c)
    ? a.filter((k: string) => k !== c)
    : [...a, c];
}
const editAvatar = guarded(async () => {
  await uploadAvatar();
  await s.refresh();
  toast("头像已更新");
});
function logout() {
  uni.showModal({
    title: "退出登录？",
    content: "已保存的学习记录会保留。",
    success: guarded(async (r: any) => {
      if (r.confirm) {
        await api("/logout", "POST");
        setOwner("");
        uni.removeStorageSync("token");
        uni.removeStorageSync("activeExam");
        s.$reset();
        tab("home");
      }
    }),
  });
}
const fields = [
  {
    key: "timezone",
    label: "学习时区",
    labels: ["北京时间", "东京", "伦敦", "纽约"],
    values: [
      "Asia/Shanghai",
      "Asia/Tokyo",
      "Europe/London",
      "America/New_York",
    ],
  },
  {
    key: "new",
    label: "每日新词",
    labels: [5, 10, 15, 20, 30],
    values: [5, 10, 15, 20, 30],
  },
  {
    key: "review",
    label: "复习上限",
    labels: ["15", "30", "50", "不限"],
    values: [15, 30, 50, 0],
  },
  {
    key: "accent",
    label: "默认发音",
    labels: ["英音", "美音"],
    values: ["uk", "us"],
  },
  {
    key: "speed",
    label: "播放速度",
    labels: ["0.75×", "1×", "1.25×"],
    values: [0.75, 1, 1.25],
  },
];
const folders = computed(() => [
  "全部",
  ...new Set<string>([
    ...s.o.settings.folders,
    ...s.o.bookmarks.map((x: any) => x.folder),
  ]),
]);
const achievements = computed(() => [
  ["首次学习", s.o.total > 0],
  ["连续打卡七天", s.o.bestStreak >= 7],
  ["掌握一百个词", s.o.peak >= 100],
  ["首次到期复习", s.o.reviewed],
  ["考试满分", s.o.history.some((x: any) => x.correct === x.total)],
  ["全词库掌握", s.o.peak === 1020],
]);
const entries = computed(() => {
  let list: any[] = [];
  if (!s.o) return list;
  if (kind.value === "abbr")
    list = s.abbr.map((a) => ({
      title: a[0] + " · " + a[1],
      text: a[2],
      more: a[3] + "　" + a[4],
      wid: a[5],
    }));
  if (kind.value === "pairs")
    list = s.pairs.map((a) => ({
      title: a[2] + " / " + a[3],
      text: a[4],
      more: a[5],
      wid: a[6]?.split(",")[0],
    }));
  if (kind.value === "notes")
    list = s.o.notes.map((x: any) => ({
      wid: x.wid,
      title: s.word(x.wid)?.term,
      text: x.body,
    }));
  if (kind.value === "wrong")
    list = wrongList.value
      .filter(
        (x) =>
          x.cleared === cleared.value &&
          (wrongType.value === "全部题型" ||
            x.history.some((a: any) => a.type === wrongType.value)),
      )
      .sort((a, b) =>
        wrongOrder.value === "错次优先"
          ? b.count - a.count
          : b.history[b.history.length - 1].day.localeCompare(
              a.history[a.history.length - 1].day,
            ),
      )
      .map((x: any) => ({
        wid: x.wid,
        title: s.word(x.wid)?.term,
        text: "累计错 " + x.count + " 次",
        more: x.history
          .map(
            (a: any) =>
              a.day +
              " · " +
              a.prompt +
              "　作答 " +
              a.answer +
              "　正确 " +
              a.solution,
          )
          .join(" ／ "),
      }));
  if (kind.value === "favorite")
    list = s.o.bookmarks
      .filter((x: any) => folder.value === "全部" || x.folder === folder.value)
      .map((x: any) => ({
        ...x,
        title: s.word(x.wid)?.term,
        text: s.word(x.wid)?.meaning,
        more: x.folder,
      }));
  return list.filter((x) =>
    [x.title, x.text, x.more]
      .join(" ")
      .toLowerCase()
      .includes(query.value.trim().toLowerCase()),
  );
});
function editFolder(rename: boolean) {
  uni.showModal({
    title: rename ? "重命名分组" : "新建分组",
    editable: true,
    content: rename ? folder.value : "",
    success: guarded(async (r: any) => {
      if (r.confirm && r.content?.trim()) {
        await api("/folders", "PUT", {
          name: r.content.trim(),
          previous: rename ? folder.value : "",
        });
        await s.refresh();
        folder.value = r.content.trim();
      }
    }),
  });
}
function deleteFolder() {
  uni.showModal({
    title: "删除分组？",
    content: "此组内的收藏关联将被移除。",
    success: guarded(async (r: any) => {
      if (r.confirm) {
        await api("/folders", "PUT", {
          previous: folder.value,
          name: folder.value,
          remove: true,
        });
        folder.value = "全部";
        await s.refresh();
      }
    }),
  });
}
const wrongTypes = [
  "全部题型",
  "英译中",
  "中译英",
  "听音辨词",
  "例句填空",
  "看图识词",
  "拼写",
];
const wrongList = ref<any[]>([]),
  cleared = ref(0),
  wrongType = ref("全部题型"),
  wrongOrder = ref("错次优先");
watch(
  kind,
  async (k) => {
    if (k === "wrong") {
      try {
        wrongList.value = await api("/wrong");
      } catch (e: any) {
        toast(e.message);
      }
    }
  },
  { immediate: true },
);
const retryOriginal = guarded(async (wid: string) => {
  const e = await api("/wrong/" + wid + "/retry", "POST");
  history(e.id);
});
function detail(a: any) {
  if (a.wid) go("study", { id: a.wid });
}
function history(id: string) {
  uni.setStorageSync("activeExam", id);
  tab("exam");
}
const save = guarded(async () => {
  await api("/settings", "PUT", prefs.value);
  await s.refresh();
  toast("设置已保存");
});
const remove = guarded(async (a: any) => {
  await s.toggle(a.wid, a.folder);
});
function group(wid: string) {
  uni.showModal({
    title: "添加到分组",
    editable: true,
    placeholderText: "分组名称",
    success: guarded(async (r: any) => {
      if (r.confirm && r.content?.trim()) {
        await api("/favorite/" + wid, "PUT", {
          folder: r.content.trim(),
          enabled: true,
        });
        await s.refresh();
      }
    }),
  });
}
const redeem = guarded(async (m: any) => {
  if (!m.redeemed) {
    await api("/redeem/" + m.id, "POST");
    await s.refresh();
    toast("兑换申请已提交");
  }
});
</script>
<style scoped>
.calendar {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 5rpx;
  text-align: center;
}
.calendar text {
  padding: 9rpx;
  background: #f2f8f4;
  border-radius: 10rpx;
}
.calendar .marked {
  background: #17865b;
  color: white;
}
</style>
