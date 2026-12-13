# 订阅源建设与测活策略：跨仓萃取、对比与本次迭代

本文汇总账号下各仓库（`ysyzidong`/`yingshicang` TS 流水线、`tvbox-subscribe` Python 流水线、`bendihua`、`tvbox-subscribe-adult`）里关于 TVBox / 影视仓订阅源建设、自动测活与代码治理的策略，判断谁的口径更合理，并记录本次落到 `ysyzidong` 的迭代。

## 一、五类策略萃取与对比

### 1. 多源聚合 + 分层订阅

| 维度 | Python 仓（tvbox-subscribe） | TS 仓（本仓） | 结论 |
| --- | --- | --- | --- |
| 聚合 | 单仓/多仓递归展开，多仓里再带子仓 | 同左，循环引用不炸 | 两者一致 |
| 分层产物 | 电视纯净版、TopN、全量、画质池、客户端版本、猫影视分组 | 多仓/全部合集/分源单仓/分类版(type)/直播/成人独立仓/每日精选/每周高质量精选 | 本仓产物分层更全；画质池证据保留为排序指标，产物改为每日/每周精选仓 |
| 排序 | 按探测类型（vod>empty>spider）+ 延迟排序取 TopN | 原先保持源顺序 | **移植 Python 的排序键**（`rankKey`），主订阅按「内容层级 → 响应耗时」排序 |

### 2. 内容级测活：搜索 → 详情 → 取链 → 媒体探测

**关键要求：必须区分「空结果」和「错误页」。** 空结果说明站活着只是没数据；错误页（验证码/登录墙/空壳/失败码）才是无效。

- Python `classify_content`：识别 vod 条目字段、CMS 结构标志字段、失败码（-1/400/500）、最小响应长度、无效/异常关键词；空列表 + CMS 元信息判标准空结果，列表无视频字段判 invalid。
- 本仓旧版：只要 `list` 是数组就判 `ok`，偏宽。
- **本次移植**：`judgeContent` 升级为 vod/empty/invalid 三分类，加入视频条目字段识别、失败码、最小体长、人机验证/风控关键词；空结果与错误页分开记账。
- 媒体探测：`probeMedia` 升级为深验——搜索 → 详情 → 取播放地址 → 逐级解析 m3u8，认 TS 分片魔数 `0x47`、AES-128 密钥，逐级收集 `RESOLUTION`；非 m3u8 看 2xx-3xx 可取流。

### 3. 去重归一化 + 排序取 Top N

- 归一化：host 小写、路径大小写保留、剥代理前缀与探活参数、类名（csp_）区分大小写。本仓 `normalize.ts`/`urlkey.ts` 已具备，保留。
- 去重：key+api 指纹合并，冲突可配 drop/first；空指纹不误并。本仓逻辑更稳，保留。
- **排序**：新增 `rankKey`，主订阅与全量合集按「内容层级 vod>empty>spider>fail，同级延迟升序」排，支持 `mainTopN` 取前 N。

### 4. 失败保护：缓存回退 / 连续失败计数 / 黑名单 / 熔断 / 心跳保活

| 机制 | 本仓现状 | 本次补强 |
| --- | --- | --- |
| 缓存回退 | 源抓取失败时回退上次成功账本（`lastVia`），测活不覆盖成功记录 | 保留 |
| 连续失败计数 | 站点三态账本：`watch`（连续不达标天数）/`out`（连续 N 天死）/`recovered`；源账本 `okStreak`/`failStreak` | 保留 |
| 黑名单 | 原先无 | **新增** `blacklistNames`（站名/key）、`blacklistJarClasses`（jar/spider 类名），命中不进任何产物 |
| 熔断 | 站点数骤降超阈值（默认 20%）时保留旧订阅，只写状态 | 保留 |
| 心跳保活 | 规则文件壳站抓文件抽域名探首页；镜像通道探测（ghproxy/jsDelivr/gitee） | 保留 |
| 保守口径 | `uncertain`（403/验证码/超时/不可还原）不累加失败天数，避免反爬抖动误杀 | **本仓比 Python 更合理，保留**；Python 对 uncertain 记 `uncertain_streak` 但不踢，口径接近但不够干净 |

### 5. jar / js / py 代码治理：md5 pin / http 无 pin 剔除 / TLS / 日志脱敏

- md5 pin：预收集 `url;md5;xxx`，统一/继承 pin；http 且无 pin 可选剔除（`jarDropHttpNoPin`，默认关）。本仓 `jargovern.ts` 已具备。
- 死 jar 修复：拆 `classes.dex` 扫 `com/github/catvod/spider/*` 类名，找「可达 + 裸 https + dex 真带该类」的 jar 顶替；候选按被依赖次数 → 体积排序；代理地址与明文 http 不当替代品；找不到原样保留并记账。本仓 `jarfix.ts` 比 Python 的「类名黑名单直接剔除」更合理，**保留本仓口径**。
- TLS：证书严格校验，失败按 host 降级一次并记入 TLS 审计；`HostState` 记账。保留。
- **日志/名称脱敏**：新增 `adultNameMask`，代号非空时成人站名整体替换。**GitHub 公开发布默认留空（`''`），成人站按原始站名不变**，该开关仅在需要内部代号化时显式填写。
- 指纹账本只存哈希前 20 位，不落源地址。保留。

## 二、本次迭代清单

### 新增文件

- `src/quality.ts`：画质证据分层（4k / 1080p / 720p / sd），从结构化字段与 m3u8 `RESOLUTION` 取最高档；泛指词（HD/高清/超清）不算证据。
- `src/blacklist.ts`：站名 / jar 类名黑名单命中判定；成人站名脱敏。

### 改动文件

- `src/probe.ts`：
  - 内容三分类（vod/empty/invalid），失败码、最小体长、验证/风控关键词识别；
  - 多关键词搜索兜底（`probeKeywords`，换词再判，避免单一词空结果误杀）；
  - 爬虫脚本下载后正则抠真实 `api.php`（两级还原）；
  - 深媒体校验：m3u8 逐级、TS 魔数 0x47、AES-128、RESOLUTION 收集；
  - 结果补 `latencyMs` / `probeKind` / `qualityTier` / `resolution`，导出 `rankKey`。
- `src/normalize.ts`：剔除无任何可用接口的占位/分组行（无 api、无类名、无脚本引用）。
- `src/build.ts`：黑名单前置剔除；主/全量按 `rankKey` 排序；`mainTopN` 截断；成人站名脱敏；出 `daily.json`（每日精选）与 `weekly.json`（每周高质量精选）；状态补精选仓统计。
- `src/curate.ts`：精选挑选——每日按「层级→延迟」排序；每周先准入「存活且拿到真视频/媒体可达」，再按「稳定性→层级→延迟→画质」排序取 Top N。
- `src/config.ts`：新增 `probeKeywords / probeMinBody / allowEmptyResult / mainTopN / dailyTopN / weeklyTopN / adultNameMask / blacklistNames / blacklistJarClasses / invalidKeywords / badKeywords`。
- `src/merge.ts`：补齐 `headers / proxy / danmaku` 全局段的收集、去重与产物输出（对照肥猫规范）。
- 测试：新增 `test/strategy.test.ts`（画质识别、脚本抠接口、排序键、黑名单、脱敏）、`test/merge.test.ts`（全局段合并去重）；补充占位行剔除用例。

### 配置示例（`sources.yaml`）

```yaml
options:
  probeKeywords: [电影, 热门, 新片]
  probeMinBody: 20
  allowEmptyResult: true
  mainTopN: 0              # 主订阅按 层级→延迟 排序后保留 N 站；0=不限
  dailyTopN: 60            # 每日精选：当日按 层级→速度 取前 N 站
  weeklyTopN: 60           # 每周高质量精选：准入后按 稳定性→层级→速度→画质 取前 N 站
  adultNameMask: ''        # 成人站脱敏代号；GitHub 默认留空，保留原始站名
  blacklistNames: []       # 站名/key 黑名单关键词
  blacklistJarClasses: []   # jar/spider 类名黑名单
```

## 二·补、肥猫源的规范参考（对照模板）

上游源「肥猫」（站名 `🐼┃QQ频道：肥猫宝贝┃`）是这批源里结构最规范的一份，拆解其构建方式作为对照模板：

**站点层：精简、语义化**

- 每站只带必要字段：`key`（稳定短标识）、`name`（emoji 分组前缀）、`type`（3=csp）、`api`（`csp_<语义类名>`）；可选 `searchable / quickSearch / changeable / filterable`、`playerType`、`style`、`timeout`、`ext`。
- 代理地址、解析参数、临时状态不塞进站点；脚本参数结构化进 `ext`（如 `site_urls / threadinfo / url_key / categories`）。
- 爬虫类名语义化、不混淆（`Douban / YGP / Config / PanMarket / Alllive / Duopan`），站名与类名可对应。

**命名分组：emoji 前缀做视觉归类**

- 🐼 影视主站 / 预告 / 配置；🎮 游戏直播；⚡ 多盘聚合；网盘应用用 `ext.categories` 聚合网盘链接。

**全局段：分层完整、职责单一**

| 段 | 作用 |
| --- | --- |
| `spider` | jar 容器，`地址;md5;hash` 做 pin |
| `parses` | 解析器独立列出，带 `type/url/ext.flag` 站点识别 |
| `lives` | 直播源，含 `epg/ua/timeout/playerType` |
| `rules` | 站点域名 + 正则去广告 / 去中断 |
| `hosts` | 域名改写映射 |
| `doh` | DNS 兜底，带 `ips` |
| `headers` | 按 host 加请求头（如 UA） |
| `proxy` | 走代理的域名清单 |
| `ads` | 广告域名拦截清单 |
| `danmaku` | 弹幕代理地址 |

**对照本仓的差距与本次补齐**

- 原先合并只收 `spider/parses/lives/flags/ads/rules/hosts/doh`，`headers / proxy / danmaku` 三个全局段在合并时被丢弃。本次已在 `src/merge.ts` 补齐：随源收集、按内容去重、写进各产物（`all/multi/分源单仓`）。
- 站点字段暂不做白名单剥离：上游非标残留字段（如 `indexs/group/status/resource/click/ua` 等）保留，避免误删功能；后续如需要更干净的产物，可再加一个「字段白名单清洗」开关。

## 三、本次全量测活筛查结果（2026-12-13）

- 配置源：10/10 可用。**移除** `饭太硬`、`讴歌` 两个上游源——连续 19 次抓取失败且从未成功（`failStreak=19, everOk=false`），账本与源配置同步剔除残留记录。
- 站点：原始 7107 → 去重后全量 3147（主订阅 3078、成人独立仓 121）。
- 测活 3268 站：alive 132、dead 231、uncertain 2905、空结果 8、不可还原 510、规则还原 32；画质证据 4K×6 / 1080P×2 / 720P×1。
- 衰减账本：跟踪 4056、watch 21、out 0、dead 334；本次未触发熔断（3866 → 3147，降幅 18.6% < 20% 阈值）。
- jar：可达 96 / 死 40，定向替换 203 处，无解 43 处（保持原样并记账）。

> 说明：本仓按保守口径设计，`uncertain` 不直接剔除，`out`（连续 N 天死）才从全量合集移除；死站先记 `watch`，跨日由 CI 账本累积衰减，避免单次反爬/限流误杀。

## 四、空内容站点漏过的根因与分级置信度改造（2026-12-13 第二轮）

### 4.1 现象与根因

实测多个站点点进去仍是空内容，复盘链路定位到四处机制缺口：

1. **全量产物几乎不剔站**：旧 `shouldDrop` 对 `full` 口径只有 `out` 才剔除，`uncertain / empty / unresolved / 单次 dead` 全部进 `all.json`。上一轮统计 3415 个 uncertain 站，正是空壳主要来源。
2. **内容链路没走到可播**：旧 `probeDepth=basic` 只验入口接口能否返回结构化数据；「搜索→详情→取链→媒体探测」整条链路在 full 深度才跑，basic 下完全不验是否真有可播内容。
3. **信封识别不全**：分类器只认顶层 `list/data/videos/results/result` 数组；嵌套信封 `data.list / data.items / records / vod_list`，以及返回 JS 注释体、HTML 壳的响应区分不足。
4. **空结果/未验证爬虫站照样进精选**：每日精选只排序不做准入，`empty / spider / fail` 可能混进精选仓。

### 4.2 参考的更科学做法

成熟的影视源 / IPTV 校验普遍按 **分层置信度** 判定，而不是只看 HTTP 200：

- **可达性 → 内容 → 媒体** 三段式：入口可达只是第一层；必须从列表拿到真实视频条目，再进详情取播放链，最后探测媒体（m3u8 可解析 / TS 魔数 `0x47` / AES-128 密钥 / 分辨率 / 直链 2xx）才算可用。
- **内容断言而非状态码**：断言列表含视频条目且字段完整、条数达标；空列表、错误响应码、无 vod 字段一律不算可用。
- **跨轮稳定性**：连续多轮存活才进精选；单轮 uncertain 降权，持久失败进黑名单 / 熔断。
- **分级出仓**：高置信（真出内容 + 媒体可达）进主订阅与精选；低置信只留在全量合集并排在最后，不污染主力仓。

### 4.3 本次落地的改造（仅 `ysyzidong`）

- **嵌套信封识别**：`collectArrays` 递归深 3 收集所有数组，覆盖 `data.list / items / records / vod_list` 等；空列表判定同步扩充。
- **置信度分层**：`verified`（真视频且媒体可达）> `usable`（真视频，媒体未验/未过）> `low`（结构正常但空列表）> `unverified`（爬虫不可还原 / 失败 / 内容无效）。
- **准入门槛**：`mainMinProbeKind=vod`，主订阅与每日/每周精选只放真视频；`fullKeepUnverified=true` 时全量合集保留未验证站并按层级排在最后；`guardMinMainSites / guardMinAllSites` 保底，筛完低于阈值自动放宽，避免误杀到空仓。
- **媒体轻量校验**：`mediaVerify=true`，对拿到真视频的 http CMS 站再走「详情→取链→媒体探测」，不再绑定 full 深度；媒体可达在排序中优先。
- **精选准入**：每日精选与每周精选同口径，必须存活且拿到真视频或媒体可达，空结果 / 未验证爬虫站不再进入精选。
- **状态可观测**：`status.json` 的 `liveness.confidence` 输出 verified/usable/low/unverified 计数，便于下一轮复核。

### 4.4 与其他仓库的取舍

- 保留本仓保守口径：`uncertain` 单轮不直接判死、反爬/验证码/超时归不确定；`out` 才从全量移除，跨日账本累积衰减，避免抖动误杀。
- 借鉴 Python 仓 `mainMinProbeKind=vod`、`allow_empty_result`、保底站点数、csp 无 jar 不入库等口径；媒体探测复用本仓已有 m3u8 逐级 / TS 魔数 / AES-128 逻辑。

