# TVBox / 影视仓 多仓订阅源合并器

把多个影视订阅源录入清单，自动抓取、去重、合并、定期更新，输出**一个多仓订阅地址**给影视仓 / TVBox 直接用。

GitHub Actions 每天跑一次，产物自动提交回仓库并发布到 Pages，全程零服务器、零费用。

---

## 一、先看结论：为什么不是「把所有站点拼进一个 JSON」

调研同类项目时，两个成熟项目给出了同一方向的结论，直接决定了本项目的产物形态：

- `guxia66898/tvbox-hub` 实测过 6418 个站点的大合并配置：**能导入，但能播的没几个**。根因是 `per-site jar` 不是所有客户端都支持、大量 jar 早已失效、不同作者站点质量差异极大。它最终放弃大合并，改成「单源直出」。
- `Lightconer/tvbox-ysc-config` 同时产出「多仓订阅 + 单仓聚合 + 每源独立单仓」，其中推荐使用的是带切换能力的多仓。

所以本项目的默认产物是**多仓**：每一项都是一个自洽单仓，App 里能逐个切换；「全部合集」只是可选项，且会明确标注风险。

真正难的不是合并，而是合并后还能用。下面这些细节决定了成败，都已经实现：

| 问题 | 不处理的后果 | 本项目做法 |
| --- | --- | --- |
| `spider: "./jar/pg.jar;md5;xxx"` 是相对配置地址解析的 | 配置被搬到别处后，全部 type:3 站点报废 | 合并时按来源地址**绝对化** |
| 不同源的全局 spider 不同 | type:3 站点加载错 jar，点开报错 | **spider 投票** + 给需要它的站点**补写 per-site jar** |
| key 重复 | 客户端按 key 索引，重复的互相覆盖 | key 全局唯一化，冲突自动改名并报告 |
| 源返回 HTML 挑战页 / 带注释的 JSON | 解析失败，整轮构建中断 | 容错解析（BOM / `//` / `/* */` / 尾逗号 / Base64 / 多段拼接）+ 单源失败不影响整体 |
| 上游接口时好时坏 | 某天全线失败 | 多地址回退 + 上次成功快照兜底 + 连续失败计数 |
| jar 已失效却看不出来 | 配置能下、能导入，播放全挂 | jar 可达性抽查，并在报告中点名 |

## 二、产物长什么样

构建完成后 `dist/` 下会生成：

```
dist/
├── multi.json        # ★ 多仓订阅入口，影视仓填这个
├── all.json          # 全部合集（单仓，所有站点合并去重）
├── live.json         # 直播单仓（如果源里有 lives）
├── site/<源id>.json  # 每个配置源一个自洽单仓（多仓里的每一项）
├── status.json       # 机器可读的抓取状态 + 测活/衰减/熔断/TLS 审计
├── adult.json        # 成人站单仓（命中关键词的站单独出，默认不进 multi）
├── mirrors.json      # 每个产物的多通道候选地址（raw/ghproxy/jsDelivr/Gitee）
├── shield.json       # shields.io 徽章数据
├── report.md         # 人看的体检报告（去重明细、冲突、告警）
└── index.html        # 单文件体检面板，浏览器直接打开
```

`multi.json` 结构就是影视仓认的多仓格式：

```json
{
  "urls": [
    { "name": "全部合集", "url": "https://xxx.github.io/repo/all.json" },
    { "name": "某源A",   "url": "https://xxx.github.io/repo/site/xxx.json" },
    { "name": "直播",     "url": "https://xxx.github.io/repo/live.json" }
  ]
}
```

## 三、快速开始

### 本地跑

```bash
npm install
npm run build          # 抓取 → 去重 → 合并 → 写入 dist/ + 报告
npm run check          # 只检查每个源是否可达、能否解析，不写产物
npm run list           # 看当前清单
npm run test           # 58 个单元测试（离线，不需要外网）
```

仓库自带 `fixtures/` 示例源（含单仓、多仓、循环引用、坏源），`npm run build` 开箱即跑，方便先看产物形态。

### fork 后交给 Actions

1. 新建仓库并推上去（或 fork 本项目）。
2. 仓库 **Settings → Pages → Source** 选 **GitHub Actions**。
3. 编辑 `sources.yaml`，把示例源换成真实地址。
4. 在 **Actions → 构建订阅源 → Run workflow** 手动触发一次。
5. 拿到地址填进影视仓：`https://pettryi.github.io/ysyzidong/multi.json`

之后每天北京时间 05:30 自动更新。产物发布到 GitHub Pages（`https://pettryi.github.io/ysyzidong/`），健康账本自动提交回仓库用于缓存兜底。

## 四、录入源：sources.yaml

```yaml
baseUrl: https://pettryi.github.io/ysyzidong
outputDir: dist
cacheDir: .cache

options:
  groupBy: source        # source=按源分仓(推荐) | type=按接口类型分仓 | none=不分仓
  timeoutMs: 15000
  retries: 2
  offlineFallback: true  # 抓不到就用上次成功快照
  maxDepth: 3            # 多仓递归深度
  keyConflict: rename    # 撞 key：rename 改名保留 | drop 丢弃 | keep 原样
  failOnError: false     # true 时任一源失败就让构建失败（CI 门禁用）
  jarCheck: true
  includeMerged: true    # 多仓里是否附带「全部合集」
  # 新增测活/分层旋钮（详见 docs/strategy.md）：
  # probeKeywords / probeMinBody / allowEmptyResult / mediaVerify / mainMinProbeKind
  # fullKeepUnverified / guardMinMainSites / guardMinAllSites / mainTopN / dailyTopN / weeklyTopN
  # adultNameMask / blacklistNames / blacklistJarClasses / invalidKeywords / badKeywords

sources:
  - name: 某源A
    url: https://example.com/api/config.json
    priority: 10

  - name: 某多仓
    url: https://example.com/api/multi.json   # 会自动递归展开子仓
    priority: 5

  - name: 带备用地址的源
    urls:                                     # 依次尝试，第一个成功的生效
      - https://primary.example.com/config.json
      - https://backup.example.com/config.json
```

要点：

- `priority` 越大越优先。去重合并时，高优先级源的名称和字段会被保留，站点也归到它的仓里。
- `url` 支持在线地址和本地文件（`./fixtures/x.json`）。本地文件里的相对 spider/jar 会按本机路径绝对化，**正式使用请用在线地址**。
- 支持中文域名，会自动转 punycode。
- `add` / `remove` 命令可以直接改清单（保留原有注释）：

```bash
npm run add -- https://example.com/config.json --name 某接口 --priority 8
npm run remove -- 某接口
```

> `add` / `remove` 会重写整个 YAML，注释会保留，但行内注释前的对齐空格会被规整。介意的话直接手改文件。

## 五、去重与合并规则

**站点身份**，两级指纹：

1. `key + api`（主）：生态里同一站点被多次转抄时，这两个字段基本一起保留。
2. `api + ext`（次）：抓「同一站点但 key 被改过」的源时靠它兜住。`ext` 是 JSON 字符串还是对象、键顺序不同，都视为同一个。

命中的站点合并为一条，保留高优先级源的值，缺失字段从其他源补齐；`name`/`api`/`playerType` 等关键字段不一致时写入报告，不静默丢弃。

其余配置段各按最稳的键去重：

- `parses` → `type + url`
- `lives` → `url`
- `ijk` → `group + type + url`
- `flags` / `ads` / `hosts` / `doh` → 值本身
- `rules` → `host`
- `spider` / `logo` / `wallpaper` → 取优先级最高的非空值

**清洗**：剔除以 `127.0.0.1`、内网 IP 为接口的站点（对外必然不可用），归一化 `type` 与各种布尔开关，保留所有未知字段（生态里站点字段一直在长，丢字段等于丢功能）。

## 六、自洽性评估

报告和面板里每个仓都有评分与判定。判定规则取自社区事实标准：

- 有全局 `spider`
- 至少 90% 的 type:3 站点**不带自己的 jar**（全靠全局 spider）
- jar 实测可达

同时满足为 🟢 自洽；有全局 spider 但比例 60–90% 为 🟡 可用；其余 🔴 偏弱并给出原因。这一项是判断「源能不能真的播」最实用的信号。

## 七、站点测活与失败保护

合并之后的站点不一定还活着，所以构建里带了一层「三态测活 + 跨运行衰减」，规则刻意保守：**宁可留着不确定的，也不误杀能用的**。

**三态判定**

- `alive`：接口出数据（XML 能解析出 list，或 JSON 有 list/class）
- `dead`：只有 404 / 410 / 永久 DNS 失败（ENOTFOUND）才判死
- `uncertain`：403、人机验证页、超时、证书错误、200 但返回 HTML——都不算死

内容校验链：XML 接口补 `ac=videolist`、JSON 补 `ac=detail`，拿到真视频后再按「详情 → 取链 → 媒体探测」走（`mediaVerify` 控制），支持多关键词兜底、嵌套信封识别与 HTTP/HTTPS 互切。

爬虫站（type:3）分两级还原：

- `ext` 里直接带地址 → 拿地址探接口
- `ext` 是 `./lib/xxx.json` 这类规则文件路径（XBPQ / XYQHiker 这类通用壳全这么配）→ 按**该站点所属配置源的地址**拼出绝对地址、抓下规则文件，从「首页推荐链接 → 片单链接加前缀 → 分类链接」里取域名，再探该域名首页；首页是有内容的 HTML 就判 `alive`，空壳页与验证页仍归 `uncertain`

还原不出来的直接标 `uncertain` 并保留，不会被剔掉。3xx 会跟随（最多 3 跳，覆盖 http→https、补尾斜杠、跳 www 这类常态），判死的站同轮复探一次，复探不再死就降级为 `uncertain`。

**跨运行失败记忆**（`.cache/site-state.json`）

- 只存 URL 的 SHA-256 指纹前 20 位，账本即使公开也反推不出源地址
- 连续 3 天不达标 → `watch`：退主订阅，全量里保留
- 连续 7 天不达标 → `out`：全量也剔掉
- 中间任何一天 `alive` → 立刻回捞，并记 `recoveredAt`
- 同一天多次运行只算一天，跑得勤也不会把站快速判死

**回归熔断**：与上一次构建（`.cache/status-previous.json`）比，站点数跌幅超过 20% 就只写 `status.json`、保留旧产物，避免上游一次故障把订阅清空。

**原子写**：产物先写 `.tmp` → 回读校验 → 留 `.bak` 再改名，校验不过就回滚，客户端不会拉到半截 JSON。

**TLS**：默认严格校验证书；证书异常时按 host 降级一次重试，并把 host 与错误记进 `status.json` 的 `tlsDowngraded`，不静默忽略。

**成人站分流**：命中成人关键词的站点单独输出 `adult.json`（单仓），默认**不**塞进多仓订阅（`adultIncludeInMulti: false`），避免公开仓库踩合规。

**分发候选索引**：`mirrors.json` 为每个产物列出 raw / ghproxy / jsDelivr / Gitee 四个候选地址并做短超时可达性探测，但固定标 `verified: false`——可达不等于内容已验证。

`status.json` 对应字段：`totals`、`liveness`（含 `unresolved` 无法探测数）、`decay`、`breaker`、`tlsDowngraded`、`adult`、`jars`、`mirrors`。Actions 每次运行会把测活报告与 TLS 审计写进构建摘要。

## 八、命令一览

| 命令 | 作用 |
| --- | --- |
| `npm run build` | 抓取 → 去重 → 合并 → 测活 → 写产物（`--no-jar-check` 跳过 jar 检查，`--skip-probe` 跳过测活） |
| `npm run check` | 只做可达性与解析检查 |
| `npm run list` | 列出清单 |
| `npm run add -- <url>` | 添加源（`--name`、`--priority`、`--id`） |
| `npm run remove -- <名称/id/地址>` | 移除源 |
| `npm run test` | 离线单元测试 |
| `npm run typecheck` | TypeScript 类型检查 |

`build` 还支持 `--config <file>`、`--base-url <url>`。

## 九、代码结构

```
src/
├── main.ts / cli.ts     # 入口与命令
├── config.ts            # 读 sources.yaml、baseUrl 解析
├── fetch.ts             # 抓取：多地址回退、重试分级、SSRF 拦截、快照兜底
├── parse.ts             # 容错 JSON 解析（状态机剥注释，不误伤 URL 里的 //）
├── resolve.ts           # 单仓/多仓识别与递归展开（限深、限节点、防循环）
├── normalize.ts         # 站点清洗、spider/jar 绝对化、本地地址剔除
├── dedupe.ts            # 两级指纹去重、字段合并、key 唯一化
├── spider.ts            # spider 投票、per-site jar 分配、jar 可达性
├── merge.ts             # 非站点段合并、单仓配置组装
├── selfcheck.ts         # 自洽性评分
├── health.ts            # 源健康账本（连续失败计数）
├── report.ts            # Markdown 报告 + 单文件体检面板
├── build.ts             # 流水线编排
├── urlkey.ts            # URL 规范键与指纹（只小写 host，剥探活参数）
├── classify.ts          # 成人站识别（关键词 + 词边界，不误伤 javascript）
├── probe.ts             # 三态测活、TLS 降级、内容校验、媒体探测
├── sitestate.ts         # 站点状态账本：指纹、7 天衰减、回捞
├── jargovern.ts         # jar md5 pin 治理（预收集/统一/继承）
├── mirrors.ts           # 分发候选索引（raw/ghproxy/jsDelivr/Gitee）
└── output.ts            # 产物写入（含原子写与回滚）
```

## 十、常见问题

**某个源一直失败？**
很多源做了地区或频率限制，Actions 的出口网络和你本地不同，可能一边通一边不通。配置 `urls` 备用地址，或多试几次；失败源会记录在 `status.json` 和报告里，不影响其他源。

**自动提交会不会死循环？**
不会。push 触发只监听 `sources.yaml`、`src/`、`test/` 等路径，自动提交只改 `.cache/`（健康账本），且带 `[skip ci]`。

**jar 检查很慢？**
默认最多检查 80 个，并发 8。可用 `--no-jar-check` 或 `jarCheckLimit` 调整。检查结果只做提示，**不会自动删站点**——jar 可能只是临时抽风。

**为什么我的站点合并后少了？**
打开 `dist/report.md` 的「去重结果」，每一组都写清了保留谁、合并了谁；字段冲突也逐条列出。如果确认是误合并，把 `keyConflict` 改为 `keep` 或调整源顺序再试。

**国内访问 raw 慢？**
用 Pages 地址（`https://<用户>.github.io/<仓库>/multi.json`），或自行加 `ghproxy` 之类的加速前缀——脚本本身也会在解析子仓时剥离常见代理前缀，避免同一源被重复录入。

## 十一、免责声明

本项目只做**配置的结构合并与可用性检查**，不存储、不分发任何影视内容；聚合的接口均来自互联网公开分享，版权归原作者所有，仅供学习与技术交流，请勿商用。

思路参考并致谢：

- [guxia66898/tvbox-hub](https://github.com/guxia66898/tvbox-hub)：自洽单仓判定、spider 投票、per-site jar 分配、jar 可达性、健康计数
- [Lightconer/tvbox-ysc-config](https://github.com/Lightconer/tvbox-ysc-config)：多产物形态、多地址回退、容错解析、状态徽章
- [tengxiaobao/tvbox-source-aggregator](https://gitee.com/tengxiaobao/tvbox-source-aggregator)（Gitee）：`key|api` 去重、key 冲突加后缀、parses/lives 去重口径

本项目为 TypeScript 独立实现，未复制上述项目的源码。
