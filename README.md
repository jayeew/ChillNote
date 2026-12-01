# 制冷空调词汇学习

在 WSL 中开发的微信小程序。六个主界面共用 uni-app / Vue 3 源码，可在浏览器操作，也可编译为微信小程序。FastAPI 管理学习会话与判分，Vue 3 / Element Plus 管理端维护内容。

## 在这台电脑打开

- [手机尺寸的浏览器预览](http://localhost:4173/preview.html)
- [内容管理](http://localhost:4174/)　登录凭据保存在项目根目录私有的 `.env` 文件中，字段为 `ADMIN_TOKEN`。
- [本地 API 文档](http://localhost:8173/docs)
- 六张浏览器实测截图在 `design/actual/`，原参考图在 `design/reference/`。

当前工作区使用 MySQL 8.0.46，监听本机 13316 端口，数据库文件在 `data/mysql/`。WSL 重启后在项目目录执行以下命令，可恢复数据库、学习端和管理端。

```bash
./scripts/start-local.sh
```

有 systemd 用户实例时，脚本以 `chillnote-miniapp`、`chillnote-api`、`chillnote-admin` 三个用户服务运行。使用 `journalctl --user -u chillnote-api` 查看 API 日志。只需重新启动 API 时使用 `systemctl --user restart chillnote-api`。数据跨进程重启保留。移动到新目录后需要重建 Python 虚拟环境。

## Windows 微信开发者工具

已在 Windows 微信开发者工具中导入 `C:\workspace\ChillNote\mp-weixin`，项目名为“制冷空调词汇学习”，使用工具提供的测试号。打开项目列表即可继续使用。开发时修改 WSL 源码，重新构建后可用以下命令同步文件，保留 Windows 工程已选定的 AppID。

```bash
(cd miniapp && npm run build:mp-weixin)
rsync -a --exclude=project.config.json miniapp/dist/build/mp-weixin/ /mnt/c/workspace/ChillNote/mp-weixin/
```

六页模拟器截图位于 `design/actual-wechat/`，并排对照图位于 `design/wechat-comparison.jpg`。

### 首次手动导入

现成的导入目录为 `miniapp/dist/build/mp-weixin/`，其中含有 `app.json`、编译后的 WXML/WXSS 和 `project.config.json`。Windows 文件选择框可直接粘贴下列路径。

```text
\\wsl.localhost\Ubuntu-24.04\home\jayee\workspace\ChillNote\miniapp\dist\build\mp-weixin
```

本机开发构建连接 WSL 上的 `http://127.0.0.1:8173`。在开发者工具的本地设置中允许本次 HTTP 联调。浏览器与工具分别使用各自的本地开发身份。真机上的 127.0.0.1 指向手机，需要改用手机能访问的 API 地址再构建。

修改源码后执行以下命令重新生成导入文件。

```bash
cd miniapp
npm ci
npm run build:mp-weixin
```

持续开发可运行 `npm run dev:mp-weixin`，此时导入 `dist/dev/mp-weixin/`。浏览器端构建命令为 `npm run build:h5`。平台构建方式见 [uni-app CLI 文档](https://uniapp.dcloud.net.cn/quickstart-cli.html)。

## 第一次体验

1. 从首页开始新词学习。初始任务为 30 个新词，复习与错题数量从零开始。学习卡片可以播放英音、美音和英文例句，支持收藏、笔记和三种熟悉度。未记住的词会在本轮复现。
2. 学过至少一个词后进入每日小考。可用已学词少于十个时，按实际题量开考。每日小考即时判分，正式周测和自定义考试提交后判分。错题收录历史作答，并可针对错词重新练习。
3. 在词库中试搜 `EEV`、`R-134a` 或“压缩机”。支持 25 个专题、缩写代号、易混词、排序和每次加载 20 项。收藏夹支持自建分组，笔记可以再次编辑或清空。
4. 打开“我的”查看学习日历、每周学习词数、专题掌握度、考试历史、成就和花园。花园依据历史最高掌握词数显示七个阶段。每日任务数量调整从次日生效。
5. 管理端可以编辑词义与专业说明、上传设备图片、维护两张辅助索引、配置文字或媒体留言及兑换奖励。配置可按日期、连续打卡、掌握阈值、每日抽选、完成任务和考试满分触发。

## 词库与媒体

直接导入所附 XLSX 的“专业词库”工作表，保存 HVAC 稳定编号、原文、英美 IPA、双语例句、别名、专业说明和参考来源。共 **1,020 个词条、25 个专题、647 个核心词、373 个进阶词、191 个缩写与代号、35 组易混词**。原文件保留在 `data/source/`。

47 张设备专图按真实 HVAC 编号关联，另有 25 张专题插画、七阶段花园和六枚成就徽章。页头、设备图、背景与界面文字独立渲染。外置素材目录 `data/media/` 由 API 提供，避免计入小程序主包。图片生成及素材映射说明见 `design/artwork.md`。

3,060 个本地 MP3 覆盖所有词条的英音、美音和例句。开发版采用 eSpeak NG 和 LAME，声音具有明显的合成音色。音标与例句取自 Excel，自动合成的行业缩写及冷媒代号仍适合逐条校听。文件名含正文摘要，可按缺失文件增量生成。

```bash
.venv/bin/alembic upgrade head
.venv/bin/python -m backend.importer
.venv/bin/python scripts/generate_audio.py
.venv/bin/python -m pytest -q backend/tests
```

重导会按编号更新词库正文和辅助索引，覆盖管理员对相应内容的编辑。用户学习记录、收藏、笔记和题目快照保留。仅启动现有工作区时，启动脚本不会重导非空词库。

## 换一台 WSL 或部署

开发环境使用 Python 3.12、Node 22、npm。全新工作区的 `scripts/start-local.sh` 会从 `.env.example` 初始化一份本地配置和随机管理员凭据。模板默认 SQLite，若要连接已有 MySQL，请先设置 `DATABASE_URL=mysql+pymysql://用户名:密码@主机:端口/数据库?charset=utf8mb4`。本机留存的 MySQL 运行文件位于 `.runtime/mysql/`，无需 sudo。

仓库包含 Docker Compose 与 Nginx 配置。以下为准备新部署的命令。本次已实测 WSL MySQL，Docker 镜像拉取在本机网络被拒绝，Compose 生产部署仍待目标服务器联调。

```bash
(cd admin && npm ci && npm run build)
# 在私有 .env 中设置 MYSQL_PASSWORD、MYSQL_ROOT_PASSWORD、ADMIN_TOKEN、
# WX_APP_ID、WX_APP_SECRET 等，数据库密码可使用随机十六进制字符串。
docker compose --env-file .env -f infra/compose.yaml up -d db
docker compose --env-file .env -f infra/compose.yaml run --build --rm api alembic upgrade head
docker compose --env-file .env -f infra/compose.yaml run --rm api python -m backend.importer
docker compose --env-file .env -f infra/compose.yaml up -d --build
```

网关监听服务器回环地址 8180，需在前置 HTTPS 网关配置实际域名、证书和访问策略。备份应包括数据库逻辑备份、`data/media/`、原工作簿和私有配置。生产 Compose 强制关闭开发登录。本次 ECS 部署在现有 HTTPS 虚拟主机下挂载独立路径，MySQL 使用独立卷，API 由 systemd 管理。管理台位于 https://www.myscience.cloud/chillnote/admin/ 。路由配置见 `infra/chillnote-location.conf`，服务配置见 `infra/chillnote.service`。生产密钥由服务器的 `/etc/chillnote.env` 提供。

构建连接线上服务的微信预览包：

```bash
cd miniapp
(set -a; . ./.env.preview; npm run build:mp-weixin)
WX_APP_ID=wxef25b1930a23806d node ../scripts/release-mp.mjs
```

## 验收范围

WSL 中已验证数据库导入、管理端构建、微信小程序编译、六页 H5 交互，以及 320、375、390 像素宽度下的代表性页面。自动化测试使用隔离数据库；另以实际 MySQL 验证并发重复提交。截图来自 Chromium 移动视口。Windows 微信开发者工具已完成六页布局和考试交互验证。iOS / Android 真机、正式微信登录及授权仍待验证。

开发版提供站内提醒配置。微信订阅消息发送需真实模板、用户授权和平台联调。管理台覆盖词条、索引、素材、填空题人工编审、留言与奖励。生产备份恢复演练及微信审核发布仍待完成。

## 离线学习

首次联网登录并加载首页后，从首页进入“离线学习与练习”。本机保存全部词条、专业释义和例句。可选择下载英音、美音及例句录音，完整音频约 50 MB。每个发音包独立保存，可暂停并续传。学习熟悉度和单题拼写练习会按账号暂存在本机，回到小程序、恢复网络或前台重试时自动同步。清除微信小程序数据会删除缓存和未同步记录。

离线学习优先延续当天在线词单，学完可进入自由学习。单题拼写计入答题数及离线拼写数；完整提交的测验按交卷学习日计入考试历史和后台场数。旧版未保存交卷时间的记录按最后可查的判分日回填。

移动端回归验收可在构建 H5 后运行 `PYTHONPATH=. .venv/bin/python scripts/check_study_ui.py`。该脚本使用独立的 SQLite 测试库，需要 Playwright 和 Chromium；可通过 `CHILLNOTE_TEST_CHROMIUM` 指定本地浏览器。

部署或更新 MP3 后运行 `python3 scripts/package_audio.py`，由现有媒体路由提供 `data/media/offline/` 下的 ZIP 和清单。
