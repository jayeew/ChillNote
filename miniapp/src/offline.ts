// Public vocabulary is shared. Personal progress and pending writes belong to one account.
import { ref } from "vue";

export const offlineOwner = ref<string>(
  uni.getStorageSync("offline-owner") || "",
);
export const revision = ref(0);
export const syncError = ref("");
export const packProgress = ref(uni.getStorageSync("offline-audio-status") || "");
export const downloading = ref(false);
let stopRequested = false;
let syncing: Promise<void> | undefined;
const cacheKey = "offline-words-v1";
type Word = {
  id: string;
  term: string;
  meaning: string;
  en: string;
  zh: string;
  note: string;
  level?: string;
  category?: string;
};
type Action = {
  id: string;
  at: number;
  wid: string;
  kind: "study" | "spelling";
  grade?: number;
  answer?: string;
};
type StudyPlan = {
  day: string; endsAt: number; timezone: string; ids: string[]; done: string[];
  progress: Record<string, [string, number, string]>; mistakes: Record<string, number>;
  settings: { new: number; review: number; reduce: boolean; preferred: string[] };
};
type Notebook = { study: number; spelling: number; pending: Action[]; plan?: StudyPlan };
export function setOwner(owner: string) {
  if (owner === offlineOwner.value) return;
  uni.setStorageSync("offline-owner", owner);
  offlineOwner.value = owner;
  syncError.value = "";
}
export function saveCatalog(cat: any) {
  if (!cat.words?.length || !cat.version) return;
  const words = [...cat.words].sort((a, b) => a.id.localeCompare(b.id));
  const old = uni.getStorageSync(cacheKey);
  const slot = old?.slot === 1 ? 0 : 1;
  const count = Math.ceil(words.length / 80);
  for (let i = 0; i < count; i++)
    uni.setStorageSync(cacheKey + slot + "-" + i, JSON.stringify(words.slice(i * 80, (i + 1) * 80)));
  const { version, abbr, pairs, sources, categoryArt } = cat;
  const metadata = { version, abbr, pairs, sources, categoryArt };
  uni.setStorageSync(cacheKey + slot + "-meta", metadata);
  uni.setStorageSync(cacheKey, { slot, count, version: cat.version });
  if (old) {
    for (let i = 0; i < old.count; i++) uni.removeStorageSync(cacheKey + old.slot + "-" + i);
    uni.removeStorageSync(cacheKey + old.slot + "-meta");
  }
  revision.value++;
}
export function loadWords(): Word[] {
  const meta = uni.getStorageSync(cacheKey);
  const result: Word[] = [];
  for (let i = 0; i < (meta?.count || 0); i++) {
    const part = uni.getStorageSync(cacheKey + meta.slot + "-" + i);
    if (!part) return [];
    result.push(...JSON.parse(part));
  }
  return result;
}
export function cachedCatalog(version: string) {
  const meta = uni.getStorageSync(cacheKey);
  if (!version || meta?.version !== version) return;
  try {
    const info = uni.getStorageSync(cacheKey + meta.slot + "-meta");
    const words = loadWords();
    if (info?.version === version && words.length) return { ...info, words };
  } catch {}
}
export function notebook(owner = offlineOwner.value): Notebook {
  return (
    uni.getStorageSync("offline-log-" + owner) || {
      study: 0,
      spelling: 0,
      pending: [],
    }
  );
}
function save(owner: string, book: Notebook) {
  uni.setStorageSync("offline-log-" + owner, book);
  revision.value++;
}
export function cacheStudyPlan(o: any) {
  if (!o.day || !o.pendingStudy) return;
  const book = notebook(o.offlineOwner);
  const old = book.plan;
  const done = old?.day === o.day ? old.done : [];
  const { timezone, new: amount, review, reduce, preferred } = o.settings;
  book.plan = { day: o.day, endsAt: o.dayEndsAt, timezone,
    ids: [...o.tasks.new, ...o.tasks.review],
    done: [...new Set([...done, ...[...o.tasks.new, ...o.tasks.review]
      .filter(id => !o.pendingStudy.new.includes(id) && !o.pendingStudy.review.includes(id))])],
    progress: { ...o.reviewState }, mistakes: Object.fromEntries(o.wrong.map((w: any) => [w.wid, w.count])),
    settings: { new: amount, review, reduce, preferred } };
  save(o.offlineOwner, book);
}

function localDay(stamp: number, p: StudyPlan) {
  try {
    const parts = new Intl.DateTimeFormat("en-US", { timeZone: p.timezone,
      year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(stamp);
    const part = (key: string) => parts.find(x => x.type === key)!.value;
    return [part("year"), part("month"), part("day")].join("-");
  } catch {
    const offset = Math.floor((stamp - p.endsAt) / 86400000) + 1;
    return new Date(Date.parse(p.day + "T00:00:00Z") + offset * 86400000).toISOString().slice(0, 10);
  }
}
export function rollStudyPlan(words: Word[]) {
  const owner = offlineOwner.value;
  const book = notebook(owner);
  const p = book.plan;
  const now = Date.now();
  if (!owner || !p || !words.length) return;
  const day = localDay(now, p);
  if (day <= p.day) return;
  const due = Object.keys(p.progress).filter(id => p.progress[id][0] <= day)
    .sort((a, b) => p.progress[a][0].localeCompare(p.progress[b][0]) ||
      p.progress[a][1] - p.progress[b][1] || (p.mistakes[b] || 0) - (p.mistakes[a] || 0) ||
      a.localeCompare(b));
  const opts = p.settings;
  const amount = opts.reduce && opts.review && due.length > 2 * opts.review ? Math.ceil(opts.new / 2) : opts.new;
  const rank = (w: Word) => (opts.preferred.includes(w.category || "") ? 0 : 2) + (w.level === "核心" ? 0 : 1);
  const fresh = words.filter(w => !p.progress[w.id]).sort((a, b) => rank(a) - rank(b) || a.id.localeCompare(b.id));
  const days = (Date.parse(day) - Date.parse(p.day)) / 86400000;
  book.plan = { ...p, day, endsAt: p.endsAt + days * 86400000, done: [],
    ids: [...fresh.slice(0, amount).map(w => w.id), ...due.slice(0, opts.review || undefined)] };
  save(owner, book);
}
export function remember(
  action: Pick<Action, "wid" | "kind" | "grade" | "answer">,
) {
  const owner = offlineOwner.value;
  if (!owner) throw Error("请先联网登录一次");
  const book = notebook(owner);
  const id =
    Date.now().toString(36) +
    "-" +
    Math.random().toString(36).slice(2) +
    "-" +
    Math.random().toString(36).slice(2);
  book.pending.push({ ...action, at: Date.now(), id });
  book[action.kind]++;
  if (book.plan) {
    const p = book.plan;
    const grade = action.grade;
    if (grade != null) {
      const dateAfter = (days: number) => new Date(Date.parse(p.day + "T00:00:00Z") + days * 86400000).toISOString().slice(0, 10);
      const previous = p.progress[action.wid];
      let [due, stage, promoted] = previous || [dateAfter(1), 0, ""];
      if (grade < 2) {
        stage = Math.max(0, stage - (2 - grade));
        due = dateAfter(1);
      } else if (!previous || (due <= p.day && promoted !== p.day)) {
        stage = Math.min(5, stage + 1);
        due = dateAfter([1, 1, 3, 7, 15, 30][stage]);
        promoted = p.day;
      }
      p.progress[action.wid] = [due, stage, promoted];
      if (action.kind === "spelling" && grade === 0)
        p.mistakes[action.wid] = (p.mistakes[action.wid] || 0) + 1;
    }
    if (action.kind === "study" && !p.done.includes(action.wid)) p.done.push(action.wid);
  }
  save(owner, book);
}
export function syncPending(
  send: (path: string, method: string, data: any) => Promise<any>,
) {
  if (syncing) return syncing;
  const owner = offlineOwner.value;
  if (!owner || !notebook(owner).pending.length) return Promise.resolve();
  syncing = (async () => {
    while (owner === offlineOwner.value) {
      const actions = notebook(owner).pending.slice(0, 40);
      if (!actions.length) break;
      const response = await send("/offline/sync", "POST", { owner, actions });
      const ack = new Set(response.accepted);
      if (!actions.every((a) => ack.has(a.id)))
        throw Error("服务器未确认本批记录");
      const latest = notebook(owner);
      latest.pending = latest.pending.filter((a) => !ack.has(a.id));
      save(owner, latest);
    }
    syncError.value = "";
  })()
    .catch(() => {
      syncError.value = "记录已保存在手机，联网后重试";
    })
    .finally(() => {
      syncing = undefined;
    });
  return syncing;
}
export function localAudio(wid: string, kind: string) {
  // #ifdef MP-WEIXIN
  const index = Math.floor((Number(wid.split("-")[1]) - 1) / 50);
  const pack = uni.getStorageSync("offline-pack-" + index);
  if (pack) {
    const path =
      wx.env.USER_DATA_PATH + "/" + pack + "/" + wid + "-" + kind + ".mp3";
    try {
      wx.getFileSystemManager().accessSync(path);
      return path;
    } catch {}
  }
  // #endif
  return "";
}
export function pauseDownload() {
  stopRequested = true;
}
export async function downloadAudio(base: string) {
  // #ifdef MP-WEIXIN
  if (downloading.value) return;
  downloading.value = true;
  stopRequested = false;
  const fs = wx.getFileSystemManager(),
    root = wx.env.USER_DATA_PATH;
  try {
    const res = await uni.request({
      url: base + "/media/offline/manifest.json",
    });
    if (res.statusCode !== 200 || !Array.isArray(res.data) || !res.data.length)
      throw Error("无法获取发音包目录");
    const packs = res.data as string[];
    for (const [i, name] of packs.entries()) {
      if (stopRequested) {
        packProgress.value = "已暂停，可继续下载";
        return;
      }
      if (!/^\d+-[a-f0-9]{16}$/.test(name)) throw Error("发音包目录无效");
      const key = "offline-pack-" + i,
        old = uni.getStorageSync(key);
      packProgress.value =
        "正在检查或下载 " + (i + 1) + " / " + packs.length + " 包";
      const folder = root + "/" + name;
      if (old === name) {
        try {
          fs.accessSync(folder + "/complete");
          continue;
        } catch {}
      }
      const file = await uni.downloadFile({
        url: base + "/media/offline/" + name + ".zip",
      });
      if (file.statusCode !== 200) throw Error("下载中断，可继续下载");
      try {
        try {
          fs.accessSync(folder);
        } catch {
          fs.mkdirSync(folder, true);
        }
        await new Promise<void>((resolve, reject) =>
          fs.unzip({
            zipFilePath: file.tempFilePath,
            targetPath: folder,
            success: () => resolve(),
            fail: reject,
          }),
        );
        fs.writeFileSync(folder + "/complete", "1");
        uni.setStorageSync(key, name);
        if (old && old !== name) {
          try {
            fs.rmdirSync(root + "/" + old, true);
          } catch {}
        }
      } finally {
        try {
          fs.unlinkSync(file.tempFilePath);
        } catch {}
      }
    }
    packProgress.value = "全部发音已缓存";
    uni.setStorageSync("offline-audio-status",packProgress.value);
  } catch {
    packProgress.value = "下载未完成，请检查网络和手机空间后继续";
  } finally {
    downloading.value = false;
  }
  // #endif
  // #ifndef MP-WEIXIN
  packProgress.value = "请在微信小程序中下载发音包";
  // #endif
}
