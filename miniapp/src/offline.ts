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
};
type Action = {
  id: string;
  at: number;
  wid: string;
  kind: "study" | "spelling";
  grade?: number;
  answer?: string;
};
type Notebook = { study: number; spelling: number; pending: Action[] };
export function setOwner(owner: string) {
  if (owner === offlineOwner.value) return;
  uni.setStorageSync("offline-owner", owner);
  offlineOwner.value = owner;
  syncError.value = "";
}
export function saveWords(words: Word[]) {
  if (!words.length) return;
  const sorted = words
    .map(({ id, term, meaning, en, zh, note }) => ({
      id,
      term,
      meaning,
      en,
      zh,
      note,
    }))
    .sort((a, b) => a.id.localeCompare(b.id));
  // Two generations keep the previous complete catalog available if storage fills.
  const old = uni.getStorageSync(cacheKey);
  const slot = old?.slot === 1 ? 0 : 1;
  const parts = [];
  for (let i = 0; i < sorted.length; i += 80)
    parts.push(JSON.stringify(sorted.slice(i, i + 80)));
  if (
    old?.count === parts.length &&
    parts.every(
      (v, i) => uni.getStorageSync(cacheKey + old.slot + "-" + i) === v,
    )
  )
    return;
  parts.forEach((v, i) => uni.setStorageSync(cacheKey + slot + "-" + i, v));
  uni.setStorageSync(cacheKey, { slot, count: parts.length });
  if (old)
    for (let i = 0; i < old.count; i++)
      uni.removeStorageSync(cacheKey + old.slot + "-" + i);
  revision.value++;
}
export function loadWords(): Word[] {
  const meta = uni.getStorageSync(cacheKey);
  const result: Word[] = [];
  for (let i = 0; i < (meta?.count || 0); i++)
    result.push(
      ...JSON.parse(uni.getStorageSync(cacheKey + meta.slot + "-" + i)),
    );
  return result;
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
