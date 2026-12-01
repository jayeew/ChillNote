import { defineStore } from "pinia";
import { onShow, onHide } from "@dcloudio/uni-app";
import {
  downloadAudio,
  localAudio,
  saveCatalog,
  cachedCatalog,
  cacheStudyPlan,
  offlineOwner,
  notebook,
  setOwner,
  syncPending,
} from "./offline";
import { ref } from "vue";
let origin = import.meta.env.VITE_API_ORIGIN || "";
// #ifdef MP-WEIXIN
origin = origin || "http://127.0.0.1:8173";
// #endif
export function downloadVoices() {
  return downloadAudio(origin);
}
export function asset(url: string) {
  return url?.startsWith("/media/") ? origin + url : url;
}
export function toast(s: string) {
  uni.showToast({ title: s, icon: "none", duration: 2400 });
}
function raw(
  path: string,
  method: any,
  data: any,
  token: string,
): Promise<any> {
  return new Promise((resolve, reject) =>
    uni.request({
      url: origin + "/api" + path,
      method,
      data,
      header: { Authorization: "Bearer " + token },
      success: (r) =>
        r.statusCode < 300
          ? resolve(r.data)
          : reject(
              Object.assign(
                new Error(
                  typeof (r.data as any)?.detail === "string"
                    ? (r.data as any).detail
                    : "请求未完成",
                ),
                { status: r.statusCode },
              ),
            ),
      fail: () => reject(new Error("无法连接学习服务，请检查网络后重试")),
    }),
  );
}
export const signedOut = ref(!!uni.getStorageSync("signed-out"));
let authEpoch = 0;
let loginTask: Promise<string> | null = null;
async function login() {
  if (!loginTask)
    loginTask = (async () => {
      const epoch = authEpoch;
      let device = uni.getStorageSync("device"),
        code = "";
      if (!device) {
        device = "";
        for (let i = 0; i < 8; i++)
          device += Math.random().toString(36).slice(2);
        uni.setStorageSync("device", device);
      }
      // #ifdef MP-WEIXIN
      if (import.meta.env.VITE_WX_LOGIN === "1") {
        const r: any = await uni.login({ provider: "weixin" });
        code = r.code;
      }
      // #endif
      const r = await raw("/login", "POST", { device, code }, "");
      if (epoch !== authEpoch) throw Error("已退出登录");
      uni.setStorageSync("token", r.token);
      return r.token;
    })().finally(() => (loginTask = null));
  return loginTask;
}
export async function api(path: string, method = "GET", data?: any) {
  if (signedOut.value) throw Error("请先登录");
  const epoch = authEpoch;
  const token = uni.getStorageSync("token") || (await login());
  try {
    return await raw(path, method, data, token);
  } catch (e: any) {
    if (e.status !== 401 || epoch !== authEpoch || signedOut.value) throw e;
    const current = uni.getStorageSync("token");
    if (current && current !== token) return raw(path, method, data, current);
    uni.removeStorageSync("token");
    return raw(path, method, data, await login());
  }
}
export async function signOut() {
  const token = uni.getStorageSync("token");
  authEpoch++;
  signedOut.value = true;
  uni.setStorageSync("signed-out", true);
  setOwner("");
  for (const key of ["token", "activeExam", "examIntent"]) uni.removeStorageSync(key);
  useData().$reset();
  tab("home");
  if (token) await raw("/logout", "POST", {}, token).catch(() => {});
}
export async function signIn() {
  await login();
  uni.removeStorageSync("signed-out");
  signedOut.value = false;
  await useData().refresh();
}
let catalogRequest: { version: string; promise: Promise<any> } | undefined;
async function getCatalog(version: string) {
  const cached = cachedCatalog(version);
  if (cached) return cached;
  if (catalogRequest?.version === version) return catalogRequest.promise;
  const promise = api("/catalog").then(cat => {
    try { saveCatalog(cat); } catch { toast("手机空间不足，离线词库未更新"); }
    return cat;
  }).finally(() => { if (catalogRequest?.promise === promise) catalogRequest = undefined; });
  catalogRequest = { version, promise };
  return promise;
}
let refreshSequence = 0;
let latestRefresh: Promise<void> | undefined;
export const useData = defineStore("learn", {
  state: () => ({
    o: null as any,
    words: [] as any[],
    pairs: [] as any[],
    abbr: [] as any[],
    catalogVersion: "",
    sources: [] as any[],
    categoryArt: {} as Record<string, string>,
    error: "",
  }),
  actions: {
    async refresh() {
      const request = this.refreshLatest();
      latestRefresh = request;
      await request;
      while (latestRefresh && latestRefresh !== request) {
        const latest = latestRefresh;
        await latest;
        if (latest === latestRefresh) break;
      }
    },
    async refreshLatest() {
      if (signedOut.value) return;
      const epoch = authEpoch;
      const sequence = ++refreshSequence;
      const current = () => epoch === authEpoch && sequence === refreshSequence && !signedOut.value;
      try {
        if (offlineOwner.value && notebook().pending.length) await syncPending(api);
        let o = await api("/overview");
        if (!current()) return;
        const changedOwner = offlineOwner.value !== o.offlineOwner;
        setOwner(o.offlineOwner);
        if (changedOwner && notebook().pending.length) {
          await syncPending(api);
          o = await api("/overview");
        }
        if (!current()) return;
        if (this.catalogVersion !== o.catalogVersion || !this.words.length) {
          const cat = await getCatalog(o.catalogVersion);
          if (!current()) return;
          this.sources = cat.sources;
          this.words = cat.words;
          this.pairs = cat.pairs;
          this.abbr = cat.abbr;
          this.categoryArt = cat.categoryArt || {};
          this.catalogVersion = cat.version;
        }
        this.o = o;
        try { cacheStudyPlan(o); } catch { toast("手机空间不足，离线计划未更新"); }
        this.error = "";
      } catch (e: any) {
        if (!current()) return;
        this.error = e.message;
        toast(e.message);
      }
    },
    word(id: string) {
      return this.words.find((w) => w.id === id);
    },
    fav(id: string) {
      return !!this.o?.bookmarks.some((x: any) => x.wid === id);
    },
    async toggle(id: string, specific?: string) {
      if (!specific && this.fav(id)) {
        await api("/favorite/" + id, "DELETE");
        await this.refresh();
        toast("已取消收藏");
        return;
      }
      const folder = specific || "我的收藏";
      const marked = this.o.bookmarks.some(
        (x: any) => x.wid === id && x.folder === folder,
      );
      await api("/favorite/" + id, "PUT", { folder, enabled: !marked });
      await this.refresh();
      toast(marked ? "已移出分组" : "已收藏");
    },
  },
});
export function useScreen() {
  const s = useData();
  onShow(() => s.refresh());
  onHide(stopSound);
  return s;
}
export function guarded(fn: Function) {
  const busy = ref(false);
  return async (...args: any[]) => {
    if (busy.value) return;
    busy.value = true;
    try {
      return await fn(...args);
    } catch (e: any) {
      toast(e.message || "操作未完成");
    } finally {
      busy.value = false;
    }
  };
}
export function tab(name: string) {
  uni.switchTab({ url: "/pages/" + name + "/index" });
}
export function go(name: string, params: Record<string, string> = {}) {
  const query = Object.keys(params)
    .map((k) => k + "=" + encodeURIComponent(params[k]))
    .join("&");
  uni.navigateTo({ url: "/pages/" + name + "/index?" + query });
}
export function extra(kind: string) {
  go("extra", { kind });
}
export function exam(mode = "daily", scope = "all") {
  uni.setStorageSync("examIntent", { mode, scope });
  tab("exam");
}
export function back() {
  if (getCurrentPages().length > 1) uni.navigateBack();
  else tab("home");
}
let player: any;
export function stopSound() {
  if (player) {
    player.stop();
    player.destroy();
    player = null;
  }
}
export async function play(url: string, speed = 1) {
  stopSound();
  if (!url) {
    toast("该发音暂未生成");
    return;
  }
  player = uni.createInnerAudioContext();
  player.src = asset(url);
  player.playbackRate = speed;
  player.onError(() => toast("发音加载失败，请重试"));
  player.play();
}
export async function speak(w: any, kind: string) {
  try {
    const cached = localAudio(w.id, kind);
    if (cached) return play(cached, useData().o?.settings.speed || 1);
    const r = await api("/audio/" + w.id + "/" + kind);
    await play(r.url, useData().o?.settings.speed || 1);
  } catch (e: any) {
    toast(e.message);
  }
}
export async function uploadAvatar() {
  const pick: any = await uni.chooseImage({
    count: 1,
    sizeType: ["compressed"],
  });
  return new Promise((resolve, reject) =>
    uni.uploadFile({
      url: origin + "/api/avatar",
      filePath: pick.tempFilePaths[0],
      name: "file",
      header: { Authorization: "Bearer " + uni.getStorageSync("token") },
      success: (r) =>
        r.statusCode === 200
          ? resolve(r)
          : reject(Error("请使用 3 MB 以内的图片")),
      fail: () => reject(Error("未能上传头像")),
    }),
  );
}
export const cats = [
  "冷水机组与制冷系统",
  "压缩机与润滑回油",
  "蒸发器冷凝器与换热器",
  "制冷剂家族与工质名称",
  "热泵与供热技术",
  "电气电机与变频驱动",
];
export const catLabels = [
  "机组类型",
  "压缩机",
  "换热器",
  "制冷剂",
  "热泵技术",
  "控制电气",
];
export function pic(w: any) {
  if (w.picture) return asset(w.picture);
  if (w.term === "compressor") return "/static/art/compressor.png";
  if (w.term === "expansion valve") return "/static/art/valve.png";
  let i = cats.indexOf(w.category);
  return i < 0
    ? "/static/icons/snow.png"
    : "/static/art/equip" + (i + 1) + ".png";
}
export function pct(v: any) {
  return v == null ? "—" : v + "%";
}
export const phases = [0, 10, 50, 100, 300, 500, 1020];
export const phaseNames = [
  "种子",
  "萌芽",
  "长叶",
  "含苞",
  "盛开",
  "繁花",
  "毕业花园",
];
