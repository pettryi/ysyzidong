# -*- coding: utf-8 -*-
"""
动漫共和国 (com.sdmnfowa.soad.p1 / 真实代码命名空间 com.yy.myuko.*)
    —— 影视仓 / TVBox Python 源

逆向依据: APK v1.0.20 (versionCode 121, compileSdk 36, minSdk 24, targetSdk 35)
        2026-12-18 静态协议分析 (apkanalyzer 无 java 不可用, 自写 AXML/ARSC/DEX 解析器)
        素材: /workspace/re/newapp/app.apk

★ 文件瘦身说明 (2026-12-23, 补丁64)
    本文件把「长注释 / 长 docstring」原文搬到了同包的
    《动漫共和国_源码注释存档.md》, 源码里对应位置只留一行指针 —— 内容一字未改。
    另: 弹窗页面用 gzip+base64 内嵌 (运行时解回, 页面内容一字未改);
    官方图标缩到 128x128; 一段重复了 4 遍的代码块已删。详见 配置与说明 6.42。

★ 本次改动 (2026-12-23, 补丁65/66) —— 相对原版《py_动漫共和国.py》
    补丁65 **多播放通道**: 站方 detail.player 是**多条**通道 (日语 newup-jp /
            国语 cn / 英语 en …), 原版只取 player 列表的第一条 -> 多通道的片子
            在壳子里只剩一条线(另一种语言/版本直接消失)。
            现在**每个通道 × 每个清晰度档位 = 一条线路**; 多通道时线路名带通道名
            ("日语 1080P 高清" / "国语 1080P 高清"), 单通道保持原名不变(向后兼容)。
    补丁66 **反检测加固**: 福利领取由"一次连领 20 条"改为 **一次一条 + 60 秒最小
            间隔 + 当天不重复 + 跳过服务端已领标记 + 本地记账**; 广告任务由
            "失败重开会话连打 3 次"改为 **单会话 / 单上报 / 单提交**。
            原因: 站方风控把"脚本批量领取福利活动奖励"判成作弊, 会员时长和金币
            会被收回 (2026-12-23 用户实测收到《福利活动奖励收回通知》)。
    补丁66 **新增一个 ext 开关 (默认关, 必须显式打开才生效)**:
            auto_redeem  金币够套餐价时自动兑换一次会员 (走"购买" payMethod=3,
                         不受站方"福利活动奖励收回"规则影响)
    【补丁67 2026-12-23】**ad_unlock 开关已彻底删除**: 实测站方广告链在服务端
            根本走不通 (claimReward 恒 pending / 平台签名接口 denyReason=disabled /
            广告位 placementId 全空), 开着只有副作用 —— 白打几次广告接口请求 +
            多一条"伪造广告上报"的记录。现在**源完全不会碰广告接口**, 想走广告
            只能自己用官方 App 看。
    除以上几处外, 其余部分与原版保持一致, 未作改动。

════════════════════════════════════════════════════════════════════════════
一、这是哪个 App (已验证)
════════════════════════════════════════════════════════════════════════════
* 应用名 (android:label): 动漫共和国
* APK 包名:      com.sdmnfowa.soad.p1   (随机名 -> 广告投放壳包)
* 真实代码命名空间: com.yy.myuko.*  (App/Koin/Compose) + com.zhuque.player.* (播放器 SDK)
* 入口: com.yy.myuko.app.MainActivity (另有 MainActivityTinker / PcScanLinkActivity / ShareLinkActivity)
* UI: Jetpack Compose (Kotlin); 网络: Ktor + OkHttp
* 能力: 短剧/动漫点播 (剧集列表 / 搜索 / 详情 / 播放 / 弹幕 / 追剧 / 下载 / 投屏 /
        会员 VIP / 皮肤商店 / 福利 / 评论 / 短剧日历)
* 性质: 广告投放 (DSP) 白牌壳 —— 声明了 openadsdk.permission.TT_PANGOLIN (穿山甲/Pangle),
        内置 快手广告 SDK / 百度广告 SDK (assets/bdxadsdk.jar) / 腾讯优量汇
        (assets/gdt_plugin/gdtadv2.jar) / 华为 HMS; <queries> 里点名 抖音
        com.ss.android.ugc.aweme、小红书 com.xingin.xhs、B站 tv.danmaku.bili、
        快手 com.kuaishou.nebula
* 但壳里完整内置了动漫共和国的内容业务 (com.yy.myuko.business.* / shared.domain.*),
  所以本源打的是它的内容面 API, 不是广告 SDK。

════════════════════════════════════════════════════════════════════════════
二、接口契约 (静态提取, 来自 libzhuque.so 内置的 op -> path 全量表)
════════════════════════════════════════════════════════════════════════════
基础路径: /api/v1/app/client/...  (另有 /api/v1/app/pc/... /api/v1/cast/... /
          /api/v1/danmaku/... /api/v1/download/... /api/v1/user/... /api/v1/member/...)

内容面 (本源用得上的):
    video/categoryList  video/search  video/searchSuggest  video/detail
    video/idMapping  video/{videoId}/viewerCount  video/subscribe
    video/mySubscriptions  video/engagement-counts
    home/recommend  home/hot  type/listActive
    filter/dimensions  filter/options
    resolve/episodes  resolve/qualities  resolve/exchange  resolve/sign
    download/episodes  download/quota
    comment/danmaku{,/liked,/unlike,/report,/delete,/config}  comment/{config,list,replies,
    create,delete,report,my,blacklist,blacklist/add,blacklist/remove}
    danmaku/curated  danmaku/coin-check
    favorite/{status,create,delete,batchDelete}  history/{upload,list,detail,delete,
    batchDelete,sync,batchUpload}
    vipCenter/{info,plans,task/*,wallet/info,coin/records,signIn/*,subscribe,subscribe/status}
    welfare/{hub,inviteInfo,bindInviteCode,claim}  membership/catalog
    banner/list  schedule/calendar  guide/listActive  config/resolve  config/batchSet
    ui/config  ui/version  notice/list  feedback/types  review/list
    auth/{login,register,status,refreshToken,negotiate,oauth,callback,loginConfig,
    generateCaptcha,verifyCaptcha,updateProfile,queryProfile,defaultAvatars,encryptKey,
    passwordPolicy,bindEmail,listEmailWhitelist,checkEmailWhitelist,resetPassword,
    changePassword,sendVerifyCode,exchangeLegacyToken}
    device/{heartbeat,list,delete,setPrimary,rename}
    ad/{getSlots,getSignature,reportNoFill,reportClose,getConfig,claimReward,getRewardStatus,
    reportEvent,prepareRewardSession,confirmRewardSession,reportRenderProof}
    cloudvod/ticket  push/token/report  benefit/{catalog,mine,buy,order/status,activate}
    popup/{rules,body}  feedback/{types,submit,replies,reply}
    review/{summary,list,submit,delete,like,report}  interaction/{liked-status,operate}
    episode/{like,like-count,batch-like-count,liked-status,batch-liked-status}
    skin/bubble-skin/catalog  vip/{info,redeem}  shop/category  member/rights/download-concurrency

请求头 (ZhuqueHeaderPolicy.allowedHeaders, 业务 HTTP 层白名单, 实证):
    x-ad-signature, host, content-type, user-agent, x-request-id, x-trace-id, traceparent,
    x-app-id, x-platform, x-device-id, x-device-fingerprint, x-fp-sign, x-fp-algo,
    authorization, x-challenge-token, x-app-signature, x-signature, x-nonce, x-timestamp
    禁带 (forbiddenHeaders): x-zhuque-bridge, x-forwarded-for, cookie, x-internal-test
    播放地址解析另有 X-Myuko-Lua-Trace (走 Lua 脚本)

鉴权 / 签名:
    * 传输: 信封。服务端按 {"data": "<b64>"} 解
      (libzhuque.so 原文: missing/invalid 'data' envelope), 响应同样包一层。
    * bootstrap: GET /api/v1/app/client/auth/bootstrap.jpg
        响应内容是一张 JPEG, 载荷藏在图里
        (libzhuque.so 原文: bootstrap: no JPEG EOI (FF D9) / payload length invalid)
        解出来是 BootstrapConfig:
            masterSecret, signSecret, keyVersion(Int), configVersion(Long), serverTime(Long),
            fpAlgo{version, algoName}, mbase64Table{version, tableStr}, probePubKeys,
            compressDeclare
            (实证: BootstrapConfig 的 getter 只有这 8 个, 本版没有 hmacSecret)
    * 每个 op 都要 x-signature / x-fp-sign 等签名字段, 密钥来自上面的 bootstrap。
      (libzhuque.so 原文: op dormant (no signSecret; bootstrap first) / sign rejected)
    * x-signature 算法【实证】(com.yy.myuko.api.secure.ApiSignatureSigner, classes7.dex):
        x-signature = MD5( str(ts) + nonce + appId + signSecret ) 小写 hex (32 字符)
      nonce = 32 位小写 hex (Uuid.random() 去 '-'), ts = 服务器时钟校正后的毫秒,
      appId = 315891530526580736, signSecret 来自 bootstrap。
      同批头: x-timestamp / x-nonce / x-app-id / x-platform。
      (native 那条路 ApiSignatureNativeLib.nativeSign 在本 APK 41 个 .so 里都没有
       JNI 实现, 所以 App 实际走的就是上面这条 MD5)
    * 业务 op 走**加密传输**: 服务端对未加密请求回 code=4106「请求未加密，请使用加密传输」。
      传输层用 native 加密 SDK (libmagic_cipher.so 的 magic_sdk_*), 本包又缺 libzhuque_license.so,
      纯 Python 复刻不了 => 需要 signSecret + 加密会话密钥 (见交付文档 6.9)。
    * 地址面: 寻址(Addressing) bootstrap 返回
        {"appId":"","deviceId":"","configVersion":"","endpoints":[]}
      服务端可用 L4(直连 IP) 兜底 (BootstrapManager.fetchL4First / fetchL4Capped),
      也支持 DoH 解析 (libaddressing_ffi.so: https://dns.google/dns-query)
    * 播放地址: resolve/episodes 返回的清晰度列表由 Lua 脚本生成
      (com.yy.myuko.feature.luaparser.lua4, 请求头 X-Myuko-Lua-Trace;
       app 原话: 脚本返回的清晰度列表为空或格式不正确)

★ 播放能播的三个前提 (2026-12-20 真服务端实测, 详见交付文档 6.14)
    1) User-Agent 必须是 Myuko Ktor Client (本文件已写死, ext user_agent 可覆盖):
       不是这个值 -> 服务端走兜底分支 -> resolve/qualities 只回 1080P (大写 P, 假档位),
       resolve/exchange 只给一段 20 秒的官方公告片。
    2) x-device-id 不能是被风控标记过的设备: 写死一个 id 狂刷, 服务端会把该设备
       降级成只给公告片 (不报错, 极难发现)。源每次运行随机生成一个 id,
       识别到公告片还会自动换一个 id 重取凭证再兑换。
    3) 播放凭证按集绑定: 换第 N 集就要带第 N 集的 episodeNum 去 resolve/qualities
       取凭证, 否则服务端回 code=4204 播放凭证校验失败。
    4) 只有**清晰度档位**是服务端能力; 音效预设 / 增强音量 / AI超分都是**播放器
       内核**能力 (见第 2 节注释), 本源不假装能做, 相关的无效透传已删除.

★ 本源的缓存口径 (影视仓里看到旧内容时先看这段)
    * **只缓存两处, 都是省请求, 不是存内容**:
        1) 分类 + 筛选维度 (_CAT_CACHE), 默认 600 秒。影视仓每次进首页都会打
           type/listActive + 6 个 categoryList, 不缓存会很难受;
           ext cat_cache_ttl=0 可关 (关掉后每次都是最新)。
        2) 弹幕 (_DM_CACHE), 默认 900 秒, 同一集不重复拉;
           ext dm_cache_ttl=0 可关。
    * **完全不缓存**: 搜索 / 详情 / 分集 / 清晰度档位 / 播放地址 —— 每次实时请求,
      所以内容面不会拿到旧数据。
    * 另外三处**不是缓存**, 别误认: requests.Session (连接复用)、
      MIN_INTERVAL=0.8s (请求间隔, 防限流)、_BOOTSTRAP_TRIED (bootstrap 只拉一次)。
    * **影视仓(壳)自己也会缓存站点数据和源文件** —— 壳侧缓存才是"改了源没反应"
      的原因; 源管不了壳, 但日志第一行会自报 SOURCE_VERSION + 文件 md5, 对一下
      就知道壳跑的是不是这份新文件 (也可 python3 py_动漫共和国.py --version 手动看)。

    * **壳侧也缓存不住弹幕**: 弹幕 URL 每次都带随机 nonce (_n=...), 壳按 URL 缓存必然 miss;
      本机弹幕路由的响应也带 Cache-Control: no-store / Pragma: no-cache / Expires: 0。
★ 重要 (未验证 / 使用前提)
    1) 业务域名【本轮已解出, 且源能自动获取】。真域名不在 APK 里, 由 RDIC 寻址服务下发:
       GET http://<node>:8080/api/v1/resolve?app_id=2090385866238025728
       实测返回 endpoints{polyvision:[{protocol:https, host:qbfbf.zshtys888.com, port:443}]},
       源现在会自己查寻址 -> 再用 GET /api/v1/app/client/auth/bootstrap.jpg 探测选域名,
       不用用户配 base; 想固定就在 ext 里给 base / base_candidates。
    2) x-signature 已实证    2) x-signature 已实证 (MD5(ts+nonce+appId+signSecret)), 见上面"鉴权 / 签名"一节;
       但 x-fp-sign / x-app-signature / x-challenge-token 这几个头的算法仍在 native 里,
       本文件给的是占位值 (标 fp_algo=sha256)。signSecret/masterSecret 只能从
       bootstrap 的 JPEG 载荷里取 (源会自己解)。
       拿到 fp 算法后只改 _fp_sign 一个函数即可, 其它逻辑不用动。
    3) 因此: 不配 base / 密钥时, 源能加载、不会报错, 但列表为空; 日志会写明缺什么。

════════════════════════════════════════════════════════════════════════════
三、四项能力 (用户点名要的: 超帧 / 提高画质 / 音效 / 增强音量)
════════════════════════════════════════════════════════════════════════════
【已验证】
1) 提高画质 (清晰度) —— 服务端下发档位, 四项里唯一有真实服务端参数的。
     * 端点: GET /api/v1/app/client/resolve/qualities   (op resolve.qualities)
              GET /api/v1/app/client/resolve/episodes    (op resolve.episodes)
     * 档位字段: quality / qualityLabel / qualityRank
       (libmyuko_biz.so 是 Rust 实现, 源文件 biz_playback/src/quality.rs,
        quality_select.rs, quality_downgrade.rs; 另有 MYUKO_BIZ_PLAYBACK_OP_AUTO_QUALITY_GUARD)
     * 出现过的档位名: 蓝光画质(会员权益) / 4K超清 / 杜比视界 P5 / 原画(直出) / 自动切换画质
     * 设备侧过滤: ZhuquePlaybackGateway.filterDolbyVisionForDevice
       —— 主清单只有杜比视界 P5 档、本机无 DV 解码器 -> 无解码器会摘掉该档
     * 会员门槛: PlaybackError$Quality$VipRequired —— 该清晰度为会员专属，暂不可用
     * 降级: QualityFallbackText / PlaybackRecoveryPolicyKt (非网络失败自动降到别的档)
     => 源里的落法: 每个清晰度档位做成一条 TVBox 线路, 线路名挂档位标签;
        filters 里加一条「清晰度」维度。

2) 超帧 —— 不是服务端给 60/120fps 地址, 是客户端 AI 超分 + 容器帧率。
     * 客户端 AI 超分: com.yy.myuko.feature.videoplayer.player.SuperRes*
       (SuperResActivation / SuperResCapability / SuperResGpuGate / SuperResGpuMemory /
        SuperResA4kLevel / SuperResBadge / SuperResSweepLabelLayer)
       app 文案: AI 超分开启中… / AI 超分已开启 / 本机不支持 AI 超分 /
                 本机性能不足，已切回原画 / 已回直出，当前为原画 /
                 画质修复 / 画质重建; 模式 性能优先 / 质量优先
       徽章等级 L / M / S / VL, 另有 A4K 模式
       (SuperResCapability$Verdict: a4k_ / a4k_too_slow)
     * native 实现: libzhuque_maoplayer.so 的 mao_sr_* 系列
       (mao_sr_set_sweep_listener / mao_sr_single_pass_sharpen_allowed / mao_sr_sweep_arm ...)
       靠 GPU 超分 + 锐化 -> 服务端不可控
     * 帧率本身来自码流/清单: com.zhuque.player 内 DashManifestParser.parseFrameRate、
       TtmlParser.parseFrameAndTickRates; app 侧 MaoEngine.readDebugFrameRateHintDirectProp
       (日志: 直出面帧率提示) 只是读直出流里的帧率, 不是去要 60fps
     * 服务端能控的只有: 直出(原画)直链 vs 转码直链
     => 源里的落法: 暴露「原画(直出)」线路; AI 超分标注为客户端能力,
        TVBox/ExoPlayer 做不到, 在线路名上写明, 不假装能开。

3) 音效 —— 客户端音频 DSP, 7 档预设:
       com.yy.myuko.feature.videoplayer.audiofx.ImmersiveAudioPreset
       STANDARD=标准音效 / LIVE=沉浸现场 / CLEAR_VOICE=清晰人声 / SURROUND=立体环绕 /
       TEXTURE=超强质感 / DEEP_BASS=超重低音 / GENTLE=轻柔护耳
       (线上值: standard / live / clear_voice / surround / texture / deep_bass / gentle)
     * 面板: com.yy.myuko.shared.presentation.screen.episode.player.panel.av.AvSettingsPanel
       两个页签 AvTabs: PictureTab(画质) + AudioTab(音效); 顶部 AvSwitch: 自动切换画质/音质
     * 不支持时: AvAudioUnavailable —— 当前播放内核暂不支持音效 / 本机暂不支持音效处理
     * 杜比是媒体层: com.zhuque.player.effect.ZhuqueDolbyEffect (杜比环绕矩阵已挂载至 Session),
       MaoPlayerNative.nativeGetDolbyVisionInfo, mao_get_video_dolby_vision_profile
       => 服务端能给的只有杜比视界/Dolby Atmos 的片源与音轨; 音效预设本身在客户端
     * 预设带会员门槛: ImmersiveAudioPresetCardsKt 上标 SVIP / VIP / 限免

4) 增强音量 —— 客户端:
       com.yy.myuko.feature.videoplayer.audiofx.ImmersiveAudioPreference(preset=..., volumeBoost=...)
       UI: AvSettingsPanel.kt 的 BoostSlider -> setBoostPercent(Int) (百分比增益)
     * native 侧是 ffmpeg 音量处理链 (libzhuque_maoplayer.so: integrated_loudness /
       dialog_anchored_loudness / loudnessInfoV1 —— 这些是 EBU R128 响度元数据, 不是服务端参数)
     => 没有任何服务端 volume/gain/loudness 参数; 只能靠客户端播放器实现。
        TVBox/ExoPlayer 无此能力, 源里以线路名标注, 并把增益值通过 header 透传给自定义播放器。

════════════════════════════════════════════════════════════════════════════
四、影视仓站点 JSON 怎么填
════════════════════════════════════════════════════════════════════════════
    {
      "api": "py_动漫共和国.py",
      "ext": "{'base':'https://<业务域名>','app_id':'<appId>','sign_secret':'<signSecret>','hmac_secret':'<hmacSecret>','master_secret':'<masterSecret>','device_id':'<16位设备串>'}"
    }
  * api 必须与文件名一致, 文件名以 py_ 开头 (影视仓按此加载并实例化 Spider 类)。
  * ext 是 JSON 字符串; 也接受直接给 https://xxx 形式 (只当 base 用)。
  * 留空 ext 也能加载, 只是拿不到数据 (会打日志说明缺 base / 缺密钥)。
  * **零配置**: 默认情况下源里**没有任何"开关"型 ext** —— 缓存 / 弹幕预热 /
    看广告解锁 / 自愈 / 弹窗 一律在默认档自动跑; 下面列的只有**输入**(账号、密钥、
    域名)和**数值参数**(超时、间隔、TTL)。
    (例外: 补丁66 新增的开关 auto_redeem **默认是关的**, 必须显式写进 ext
     才生效 —— 见下。
  * 常见 ext 字段:
      base / base_url / host   业务域名 (必填)
      app_id                  bootstrap 下发的 appId
      sign_secret / hmac_secret / master_secret   bootstrap 下发的签名密钥
      device_id               x-device-id (不填则随机生成并复用)
      quality                 默认清晰度 (例如 蓝光画质 / uhd_4k), 空 = 服务端给几档出几档

      cat_cache_ttl           分类/筛选维度的本地缓存秒数, 0 = 不缓存


      timeout                 单请求超时秒 (默认 20)
      min_interval            两次请求最小间隔秒 (默认 0.8, 防服务端限流)
      bootstrap_keys         自动 bootstrap 用的候选密钥 (32 字节 hex, 逗号分隔);
                             配了源就自己去拉 auth/bootstrap 并解出签名密钥
      sign_template          固定 x-signature 的消息模板; 不填则用内置几种轮换试
      base_candidates        不填 base 时依次探测的业务域名 (默认 api.magpiebridge.io)
      user / email / account   会员账号 (邮箱), 看广告领会员换 4K 要用
      pass / password          会员账号密码 (服务端要求 RSA PKCS1v15 加密后上行)
      token / access_token     直接给登录态, 跳过登录

      ad_task                 会员任务码, 默认 watch_ad_vip (看广告领会员)
      ad_task_id              手动指定任务 id (一般不用, 源自己从任务表取)
      ad_token                App 抓包里的广告凭证 (单集 4K 解锁, 可选)

      auto_redeem            金币够套餐价时自动兑换一次会员 (默认关; 走"购买"
                             payMethod=3, 不受站方"福利活动奖励收回"规则影响)

════════════════════════════════════════════════════════════════════════════
五、弹幕 (本机路由, 与用户已验证的「短剧之家」源同形)
════════════════════════════════════════════════════════════════════════════
* playerContent 除 {parse,url,header} 外额外返回:
      {"danmaku":[{"name":"动漫共和国弹幕","url":"http://127.0.0.1:9979/dr_dm?vid=<videoId>&ep=<分集唯一串>&fmt=xml&_n=<nonce>"}]}
  播放器/壳去这个本机地址取, 拿到的是**标准 B 站 XML**:
      <d p="毫秒,模式,字号,颜色,0,0,0,0">文本</d>
  模式: 1=滚动 4=底部 5=顶部; 变体 fmt=json 与 /dr_dm_debug 供排错。
  _n 是每次都变的 nonce —— 壳按 URL 缓存, 加 nonce 才能保证每次都重新取;
  ep 用**分集唯一串** (兑换令牌), 不用线路码 (线路码所有集都是 "cn", 会串到第 1 集)。
* 弹幕数据来自 op comment.danmaku (comment/danmaku), 与其它接口同域名同签名;
  时间单位自动判断 (出现 >3600 的值按毫秒算)。
* 【2026-12-20 实测】请求体用 App 的形状 {videoId, playerName:"cn", episodeNum:N},
  服务端才返回**按集**的整集弹幕 (仙逆第 1 集 3973 条, 时间轴与正片 1546s 吻合);
  只传 videoId 只有视频级的 6 条小池。episodeNum 取自 resolve/episodes 的 episodeNum。
* 【2026-12-20 实测】整集弹幕 780KB 的响应是服务端换的 **ECSM 分块流**
  ("ECSM"+块长+块数+每块[长度][密文]), 链 = Blowfish(16)->ChaCha20(44)->RC4(16);
  源里已实现解密 (按 key 长度枚举候选链 + 首块明文首字节判定, 命中后缓存复用)。
* 影视仓传回的分集串有三种形态 (整条 "集名$url" / 只传 url / episodeId), 都认。

════════════════════════════════════════════════════════════════════════════
六、自检与测试
════════════════════════════════════════════════════════════════════════════
    python3 /workspace/output/py_动漫共和国.py --selftest
    python3 /workspace/re/test_full.py          # 107 项全量测试 (本地契约 mock)
    python3 /workspace/re/sim_client.py /workspace/output/py_动漫共和国.py --no-requests --concurrent

★ 会员专属清晰度: 服务端对该档不下发分集时, 线路仍会列出并标 [VIP],
  点播放返回明确文案 ("该清晰度需要会员..."), 不黑屏。

════════════════════════════════════════════════════════════════════════════
七、逆向结论速查 (2026-12-19 更新, 供排错)
════════════════════════════════════════════════════════════════════════════
1) 业务域名 (未完全实锤, 但证据最强):
     https://api.magpiebridge.io      (备选 https://openapi.magpiebridge.io)
   - nginx/1.18.0 Ubuntu; /api/ 前缀整体 403, 其它路径 404
     => 出口 IP / 地区白名单。**在用户手机 (国内移动网络) 上是通的, 境外出口被挡**
   - 源里已内置这两个候选, ext 不给 base 时会自动逐个探测 (只看状态码)。
   - 注意: 这条是"最强候选 + 已验证 403 白名单行为", 不是"已验证能取到数据"。

2) 寻址层 (RDIC, Rust + UniFFI, libaddressing_ffi.so):
   - init_config 已完整解出: 4 个节点 (101.32.65.111 / 43.162.221.241 /
     43.162.187.126 / 42.194.164.97), 端口 http:8080 tcp:8443 udp:8444
   - sni = 2090385866238025728.addressing
   - signing_public_key (Ed25519 32B), tls_ca_cert (自签 CA), client_policy
     (probe_order = tcp -> https -> udp -> doh)
   - 8443 是自定义帧协议 (不是 HTTP/DoT): TLS 握手成功但 ALPN 全被拒, 无应答
   - 8080 前置是 istio-envoy; 带 addressing 的 Host 一律 "503 DNS resolution
     failure" (Istio 上游 service 已解析不到), 带 resource.app.xiaoxiangkj.com
     的 Host 才 403 -> 说明 8080 的 HTTP 面只服务业务域名, 寻址只走 8443/8444
   - DNS TXT 兜底域: 2090385866238025728.{aiappai.net,adappad.com,acappac.com}

3) bootstrap 载荷格式 (已从 Kotlin 字节码完整还原, 本源已实现):
   - 响应是一张 JPEG, EOI(FFD9) 之后追加:
       [magic 4B][payloadLen int32BE][IV 16B][ciphertext][HMAC 32B]
     长度必须自洽: len(tail) == 56 + payloadLen
   - 校验: HMAC-SHA256(key, IV || ciphertext) == 尾部 32B
   - 解密: AES-256-CBC(key, IV, ciphertext) 去 PKCS7 -> JSON = BootstrapConfig
     {masterSecret, signSecret, hmacSecret, mbase64Table, fpAlgo, keyVersion,
      configVersion, endpoints}
   - 候选密钥来自 native 的 BootstrapManager.candidateKeyGroups
     (带 slots / unixSeconds 时间窗), **dex 与 .so 字符串层都取不到**
     => 源里做成 ext bootstrap_keys 覆盖口

4) 签名 (libzhuque.so 实证):
   - 规范化串字面量: "v=1;k=;t=;n=;src=n;s=x-zq-cg"
     => v=版本1, k=密钥版本(keyVersion), t=时间戳, n=nonce, src=n, s=x-zq-cg
     这是内置模板里排第一的那个; 拒签会自动轮换下一个。
   - 服务端原文: "semantic op dormant (no signSecret; bootstrap first)"
                  "semantic op not provisioned (appId)"
                  "sign rejected" / "signature length is not 64 bytes"
     => x-signature 是 64 位 hex (HMAC-SHA256); 另有 "signature is not valid
        base64url" 说明另有一处 base64url 形式的签名
   - 自定义字母表 (疑为 base32): dndmososvavavcpkghvptdtswshtzbi
   - 另有魔数 ZQDS1

5) 还卡在 native 的两件事 (静态取不到, 需要真机 dump):
   a. bootstrap 候选密钥表
   b. x-signature 的确切拼串 (上面是"最强候选", 不是"已验证")
   -> 所以源里把签名做成模板轮换 + ext sign_template 覆盖, 拿到真算法只改
      _sign_body 一个函数即可。
════════════════════════════════════════════════════════════════════════════
八、2026-12-19 追加: BuildConfig 全量解出 + native 反汇编结论
════════════════════════════════════════════════════════════════════════════
APK 的 BuildConfig (com.yy.myuko.core.platform.MyukoBuildConfigAndroid.<clinit>)
全量解出:
    api.security.appId         = 315891530526580736
    addressing.appId           = 2090385866238025728
    addressing.initConfigB64   = eyJib290c3RyYXBfbm9kZXMiOi...  (RDIC 寻址配置)
    api.appconfig.payload0..3  = 3a881c742789416a / 997ade9f1b84679a /
                                  60b97b4906521e31 / 859a046e3fe1b4ab  (各 8 字节)
    api.appconfig.payloadV     = 9b538b49                            (4 字节)
    hotplug.appSecret          = sk_624f03925e1099ce9660ecfdd9317ce8bef098938340bfce6cd5203886480b35
    api.bootstrap.enabled / api.encryptedTransport.enabled / api.signRetry.enabled / ...

* bootstrap 的真实路径是 **/api/v1/app/client/auth/bootstrap.jpg** (不是 .../bootstrap)。
  L4 语义通道则是 /api/v1/app/client/auth/bootstrap.fetch
  + 头 X-ZQ-Semantic-Op: bootstrap.fetch
* bootstrap 请求服务端是"跳过 API 签名"的, 但**必须带 appId**,
  否则服务端回 "semantic op not provisioned (appId)"。
* native (libmagic_cipher.so) 已反汇编的结论:
    - magic_sdk_assemble_bootstrap_version:
        v = (p[3]^0x48)<<24 | (p[0]^0x9b)<<16 | (p[1]^0x53)<<8 | (p[2]^0x8b)
        => payloadV(9b538b49) 解出 **0x01000000**, 即版本 1.0.0.0
    - magic_sdk_derive_bootstrap_candidate_keys(p0..p3, appId, T, labels):
        内部调 3 次 f(p0..p3, appId, slot, label);
        slot = T / 轮换窗口 (时间整除, 魔数 0x679024d03d165b7);
        labels 是 3 个标签串 (指针间距 0x40)
    - 该库 .rela.dyn 里的 GOT 加数是**运行时加密**的 (静态还原不出真实调用目标),
      所以"确切 hash 构造 + label 文本"静态取不到。
      => 源里改用**候选密钥族 + HMAC 判定**: 52281 个候选按常见构造穷举,
         bootstrap 的 HMAC-SHA256 校验是完美判定器 (匹配即命中, 不会误判), 命中即停。
         显式配的 ext bootstrap_keys 永远排在候选族前面。

"""

import base64 as _b64
import hashlib
import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
import zlib
import uuid
import http.server
import tempfile
import html as _html

try:
    import requests
    _SESSION = requests.Session()
except Exception:
    requests = None
    _SESSION = None

# --------------------------------------------------------------------------
# 0. App 标识 (全部来自 AndroidManifest.xml, 2026-12-18 解析)
# --------------------------------------------------------------------------
APP_NAME = "动漫共和国"
APP_PACKAGE = "com.sdmnfowa.soad.p1"
APP_VERSION = "1.0.20"
APP_VERSION_CODE = "121"
APP_NS = "com.yy.myuko"
PLATFORM = "android"
# 【2026-12-20 实测】App 真实 User-Agent。**必须**用它, 否则服务端走兜底分支:
#   resolve/qualities 只回 1080P (大写 P), resolve/exchange 只给官方公告片。
APP_UA = "Myuko Ktor Client"

# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
GET_ONLY_OPS = {"review.list", "video.viewerCount"}
OPS = {
    # --- 内容面 ---
    "video.categoryList": "/api/v1/app/client/video/categoryList",
    "video.search": "/api/v1/app/client/video/search",
    "video.searchSuggest": "/api/v1/app/client/video/searchSuggest",
    "video.detail": "/api/v1/app/client/video/detail",
    "video.idMapping": "/api/v1/app/client/video/idMapping",
    "video.viewerCount": "/api/v1/app/client/video/{videoId}/viewerCount",
    "video.subscribe": "/api/v1/app/client/video/subscribe",
    "video.mySubscriptions": "/api/v1/app/client/video/mySubscriptions",
    "video.engagementCounts": "/api/v1/app/client/video/engagement-counts",
    "home.recommend": "/api/v1/app/client/home/recommend",
    "home.hot": "/api/v1/app/client/home/hot",
    "type.listActive": "/api/v1/app/client/type/listActive",
    "filter.dimensions": "/api/v1/app/client/filter/dimensions",
    "filter.options": "/api/v1/app/client/filter/options",
    # --- 播放解析 (画质来源) ---
    "resolve.episodes": "/api/v1/app/client/resolve/episodes",
    "resolve.qualities": "/api/v1/app/client/resolve/qualities",
    "resolve.exchange": "/api/v1/app/client/resolve/exchange",
    "resolve.sign": "/api/v1/app/client/resolve/sign",
    "download.episodes": "/api/v1/download/episodes",
    "download.quota": "/api/v1/download/quota",
    # --- 弹幕 / 评论 ---
    "danmaku.list": "/api/v1/app/client/comment/danmaku",
    "comment.danmaku": "/api/v1/app/client/comment/danmaku",   # 同一路径的别名
    "danmaku.send": "/api/v1/app/client/comment/send",
    "danmaku.curated": "/api/v1/danmaku/curated",
    "danmaku.coinCheck": "/api/v1/app/client/comment/danmaku/coin-check",
    "comment.config": "/api/v1/app/client/comment/config",
    "comment.list": "/api/v1/app/client/comment/list",
    "comment.replies": "/api/v1/app/client/comment/replies",
    "comment.create": "/api/v1/app/client/comment/create",
    "comment.delete": "/api/v1/app/client/comment/delete",
    "comment.my": "/api/v1/app/client/comment/my",
    "comment.blacklist": "/api/v1/app/client/comment/blacklist",
    # --- 收藏 / 历史 ---
    "favorite.list": "/api/v1/app/client/favorite/list",
    "favorite.status": "/api/v1/app/client/favorite/status",
    "favorite.create": "/api/v1/app/client/favorite/create",
    "favorite.delete": "/api/v1/app/client/favorite/delete",
    "favorite.batchDelete": "/api/v1/app/client/favorite/batchDelete",
    "history.list": "/api/v1/app/client/history/list",
    "history.detail": "/api/v1/app/client/history/detail",
    "history.upload": "/api/v1/app/client/history/upload",
    "history.sync": "/api/v1/app/client/history/sync",
    # --- 会员 / 福利 ---
    "vip.info": "/api/v1/app/client/vipCenter/info",
    "vip.plans": "/api/v1/app/client/vipCenter/plans",
    "vip.subscribe": "/api/v1/app/client/vipCenter/subscribe",
    "vip.walletInfo": "/api/v1/app/client/vipCenter/wallet/info",
    "vip.coinRecords": "/api/v1/app/client/vipCenter/coin/records",
    "vip.signIn": "/api/v1/app/client/vipCenter/signIn",
    # 【补丁68】卡密兑换 (站方公告里发的兑换码): 实测 /api/v1/app/client/vip/redeem
    "vip.redeem": "/api/v1/app/client/vip/redeem",
    # 【补丁70 2026-12-23】重扒 APK (211MB, 14 个 dex) 挖到的、原来够不着的接口:
    #   能力插件任务(服务器下发的云探针拨测任务) / 风控判定 / devkey 注册 /
    #   热修强制事件 / 动态脚本观测 / 播放器(zhuque)配置 / 弹窗 / 权益商城 /
    #   互动 / 单集点赞 / 会员目录 / 账号状态 —— 原来只能靠路径猜, 现在有正式条目。
    "capability.tasks": "/api/v1/app/client/capability/tasks",
    "capability.report": "/api/v1/app/client/capability/report",
    "risk.report": "/api/v1/app/client/risk/report",
    "risk.twEcho": "/api/v1/app/client/risk/tw-echo",
    "security.devkey": "/api/v1/app/client/security/devkey/register",
    "hotfix.forcedEvent": "/api/v1/app/client/hotfix/forced-event",
    "hotplug.checkUpdate": "/api/v1/app/client/hotplug/check-update",
    "dynscript.observe": "/api/v1/app/client/dynscript/observe",
    "zhuque.config": "/api/v1/app/client/zhuque/config",
    "popup.rules": "/api/v1/app/client/popup/rules",
    "popup.body": "/api/v1/app/client/popup/body",
    "benefit.catalog": "/api/v1/app/client/benefit/catalog",
    "benefit.mine": "/api/v1/app/client/benefit/mine",
    "benefit.buy": "/api/v1/app/client/benefit/buy",
    "benefit.activate": "/api/v1/app/client/benefit/activate",
    "benefit.orderStatus": "/api/v1/app/client/benefit/order/status",
    "shop.category": "/api/v1/app/client/shop/category",
    "interaction.operate": "/api/v1/app/client/interaction/operate",
    "interaction.likedStatus": "/api/v1/app/client/interaction/liked-status",
    "episode.like": "/api/v1/app/client/episode/like",
    "episode.likedStatus": "/api/v1/app/client/episode/liked-status",
    "episode.likeCount": "/api/v1/app/client/episode/like-count",
    "membership.catalog": "/api/v1/app/client/membership/catalog",
    "auth.status": "/api/v1/app/client/auth/status",
    # 会员任务中心 (2026-12-20 实测: 「看广告领会员」= 4K 解锁的真路径)
    "vip.taskList": "/api/v1/app/client/vipCenter/task/list",
    "vip.taskConfig": "/api/v1/app/client/vipCenter/task/config",
    "vip.taskProgress": "/api/v1/app/client/vipCenter/task/progress",
    "vip.taskComplete": "/api/v1/app/client/vipCenter/task/complete",
    "welfare.hub": "/api/v1/app/client/welfare/hub",
    "welfare.claim": "/api/v1/app/client/welfare/claim",
    # --- 广告 / 发奖 (2026-12-20 从 Kotlin 层 AdApi 挖出来, native op 表里没有) ---
    "ad.getConfig": "/api/v1/app/client/ad/getConfig",
    "ad.getSlots": "/api/v1/app/client/ad/getSlots",
    "ad.prepareRewardSession": "/api/v1/app/client/ad/prepareRewardSession",
    "ad.claimReward": "/api/v1/app/client/ad/claimReward",
    "ad.getRewardStatus": "/api/v1/app/client/ad/getRewardStatus",
    "ad.getSignature": "/api/v1/app/client/ad/getSignature",
    "ad.confirmRewardSession": "/api/v1/app/client/ad/confirmRewardSession",
    "ad.reportEvent": "/api/v1/app/client/ad/reportEvent",
    "ad.reportClose": "/api/v1/app/client/ad/reportClose",
    "ad.reportNoFill": "/api/v1/app/client/ad/reportNoFill",
    "ad.reportRenderProof": "/api/v1/app/client/ad/reportRenderProof",
    "membership.catalog": "/api/v1/app/client/membership/catalog",
    # --- 运营 / 配置 ---
    "banner.list": "/api/v1/app/client/banner/list",
    "calendar.videos": "/api/v1/app/client/schedule/calendar",
    "guide.listActive": "/api/v1/app/client/guide/listActive",
    "config.resolve": "/api/v1/app/client/config/resolve",
    "ui.config": "/api/v1/app/client/ui/config",
    "ui.version": "/api/v1/app/client/ui/version",
    "notice.list": "/api/v1/app/client/notice/list",
    "feedback.types": "/api/v1/app/client/feedback/types",
    "review.list": "/api/v1/app/client/review/list",
    # --- 账号 / 设备 ---
    "auth.login": "/api/v1/app/client/auth/login",
    "auth.register": "/api/v1/app/client/auth/register",
    "auth.status": "/api/v1/app/client/auth/status",
    "auth.refreshToken": "/api/v1/app/client/auth/refreshToken",
    "auth.negotiate": "/api/v1/app/client/auth/negotiate",
    # 登录中心用到的三个 (2026-12-21 实测):
    "auth.sendVerifyCode": "/api/v1/app/client/auth/sendVerifyCode",
    "auth.resetPassword": "/api/v1/app/client/auth/resetPassword",
    "auth.changePassword": "/api/v1/app/client/auth/changePassword",
    "device.heartbeat": "/api/v1/app/client/device/heartbeat",
    "device.list": "/api/v1/app/client/device/list",
    # --- bootstrap (签名密钥的来源) ---
    "auth.bootstrap": "/api/v1/app/client/auth/bootstrap.jpg",
}

# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)

# --------------------------------------------------------------------------
# 3. 运行期状态
# --------------------------------------------------------------------------
# ---- 以下全部来自 APK 的 BuildConfig (MyukoBuildConfigAndroid) ----
DEFAULT_APP_ID = "315891530526580736"     # api.security.appId
ADDRESSING_APP_ID = "2090385866238025728"  # addressing.appId
# api.appconfig.payload0..3: 各 8 字节, 是 native 派生 bootstrap 候选密钥的输入
APP_CONFIG_SEED_HEX = ("3a881c742789416a"
                        "997ade9f1b84679a"
                        "60b97b4906521e31"
                        "859a046e3fe1b4ab")
# api.appconfig.payloadV: 4 字节, 经 native 的 magic_sdk_assemble_bootstrap_version
# (逐字节 XOR 0x9b/0x53/0x8b/0x48) 还原出版本号 = 0x01000000
APP_CONFIG_V_HEX = "9b538b49"

BASE_URL = ""             # 业务域名 (必须由 ext 提供)
APP_ID = DEFAULT_APP_ID   # appId (BuildConfig api.security.appId; ext 可覆盖)
SIGN_SECRET = ""          # bootstrap 下发的 signSecret
HMAC_SECRET = ""          # bootstrap 下发的 hmacSecret
MASTER_SECRET = ""        # bootstrap 下发的 masterSecret
# 【实证 2026-12-20】App 级固定密钥 (从 bootstrap 载荷里解出来的, 对所有安装一致)。
# bootstrap 自动解出时会覆盖这三个值; 这里做兜底, 让源在没有 bootstrap 时也能跑。
DEFAULT_SIGN_SECRET = "b7a599975b90ac560466466fa8a3021f"
DEFAULT_HMAC_SECRET = "b4db2eb0f842d51bed8171dad5c9cdfce0acf129f029198eb52a74b6782d5555"
DEFAULT_MASTER_SECRET = "7b94a2ab809388c89cdee6751701e638"
DEVICE_ID = ""            # x-device-id
# 源自身版本 (改文件后请顺手改这里): 影视仓侧若还在跑旧文件, 靠这个 + 文件 md5
# 在日志里对出来 (壳缓存源文件是影视仓侧的事, 源管不了)。
SOURCE_VERSION = "2026.12.23-slim-center34-mline1"
ACCESS_TOKEN = ""         # 登录态 (可选)
DEFAULT_QUALITY = ""      # 默认清晰度 (空 = 服务端给几档就出几档)
ENVELOPE_BODY = True      # POST 体是否用 {"data":"<b64>"} 信封
DM_TIME_UNIT = ""         # 弹幕时间单位 (ms/s), 空 = 自动判断
TIMEOUT = 20
MIN_INTERVAL = 0.8
CAT_CACHE_TTL = 600       # 分类 + 筛选维度的本地缓存秒数 (ext cat_cache_ttl, 0=不缓存)
BOOTSTRAP_KEYS = []       # ext: 候选密钥 (64 字节 hex = [aesKey32|macKey32],
                            # (长注释块已移入《动漫共和国_源码注释存档.md》: 逗号分隔或 JSON 数组); 见 _bootstrap_once 的半拆分说明 / 【实证 2026-12-19】slot=693 对应的)
DEFAULT_BOOTSTRAP_KEYS = [
    "81b6e29ce84c381310289c5e8eb291123a743a6e23ac0ed325a7836d2a64dfa9"
    "a61ab588de44a9872faa6fb82a0824025cbba3f393c6801ce4ca8044df2d66b1",
    "a8fe7c886106594d354d83dfc94401dbcec1a52c7303c4c62b173aafb0270e229c"
    "92f9c60ea5fa094e88d84aa39b30944913094a03274434a2be3d891f839e4e",
    "cb2523efc2fa8587cb139ec6a3ebdd067fafd0c7ab6c52392ae8b60e55f7dcfac3"
    "5257eb90f36240eb3f3d8a7bee0911cd66fc59031bdf00e64638329ce77117",
]
_BOOTSTRAP_TRIED = [False] # bootstrap 只试一次 (免得每个请求都重拉)
SIGN_TEMPLATES = []       # 签名消息模板候选 (被服务端拒就自动轮换)
SIGN_TEMPLATE_EXPLICIT = False  # ext 显式给了 sign_template (那就只用那一族)
TIME_OFFSET_MS = 0        # 服务器时钟偏移 (毫秒), ext time_offset_ms 可配
_CLOCK_SYNCED = [False]   # 心跳校时是否做过 (对齐 App 的 TimeOffsetState)
_CLOCK_TRIES = [0]        # 心跳校时尝试次数 (补丁39: 失败允许再试一次)
_HIST_LAST = {}           # "videoId|episodeNum" -> 上次上报时间戳 (频次自律)
HISTORY_GAP = 600         # 同一集 N 秒内不重复上报观看记录
APP_VERSION_HEADER = False  # 是否发 x-app-version (App 不带, 默认不发)
ACC_STORE_PASSWORD = True  # 是否把密码明文存本机 (关掉就靠 refreshToken 续期)
APP_ICON_B64 = "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBAUEBAYFBQUGBgYHCQ4JCQgICRINDQoOFRIWFhUSFBQXGiEcFxgfGRQUHScdHyIjJSUlFhwpLCgkKyEkJST/2wBDAQYGBgkICREJCREkGBQYJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCQkJCT/wAARCACAAIADASIAAhEBAxEB/8QAHQAAAgIDAQEBAAAAAAAAAAAABAUDBgABAgcICf/EAEAQAAIBAgQEBAMEBggHAAAAAAECAwQRAAUSIQYxQVETImFxFIGRCDJioRUjM1Kx8AcWQkNyotHhJEVzkpPBwv/EABsBAAEFAQEAAAAAAAAAAAAAAAUBAgMEBgAH/8QAMBEAAQQABAQDCAMBAQAAAAAAAQACAxEEEiExBRNBUSJhgQYycZGhscHwFNHxI+H/2gAMAwEAAhEDEQA/APm7hDhDNuOM8hybJqfxaiXzMzGyRIObueij/YXJx9U8FfZ94S4UpUkrqVM7zMAFqirS8at2SPkB6tc+2Ofs/cGQcJ8FU9bLEBmOcKtTNIR5ljO8ae1jq929MepYLYbChoD3jVUJpi45W7JdBTQ0sYighjhRdgkaBQPkMSYlnjsdY5HnjqaKnSnheOcvI19a6bW3wSzAUqlHVbp2upXtjuRdSEemBkkERLsbKBuewxLSTNNCpkXTKu0i/ut/O/zxE97WvDOp1+Se1pLb6KDGiwQFm2C7nHTjS5HriNENVLoUExRENM3QdQnuf4e+G4zFMw0Jld0+p7JYITK8MCPVgyhgbgi4wPP+0PtjcRaCUQOCEku0DdGHMr7j+FvXHM37VsR4HEsxEYlZ1TsREYnFhXGCKdbKT3OBjIkaPqV2cowiVer22v6cyfbBcNjEhHIgEYndK0uMY3FH5/4owwgB3QrbtpQnAE9PDVRmOohimRtisiBgfkcG1iSRaFdGTUNQ1C1xgbD2AEJrjqvNeNv6BeE+KqeSSgpY8kzEglJ6RLRsfxx8iPUWPvj5d4t4RzbgnOpsozin8Goj8ysN0lQ8nQ9VP+x3GPu6NPEa3Trjzz7QHAsHFnAtTXxQj9I5OjVUDgeZox+0j9ivm919cUcZhWkZmDVWsPO4GnbK+08CU1PFBGAqRIqKB0AFh/DBkMuoaTz/AI4HwwiyWokyw5gpGkbhACWIva+LsjmtAzGlWaHE6KMgMCDyOBHUoxU4Jik1jfmOeBZCzvPMW/UxssJPRWte/sb29wO+IZMQyAjmGrNeqkbEZLy9NV3FRSVlZTUbIyJUXdmYWBjXdrdyeXz9MSZsVSv+JQ+GzTLG9vuspPIj06HBuacRU9UMpgijYVMM6uQBewAINrdCNvnbE1NkUc7PUZkpdnsUpea9wW7+3L3xkeK4mUY1ryay+f09fyjOEiZySO6Usr1Mn/DRST9CY1uAffl+eO46DNYY6hRRHwpdLBPFQEOL3Nr9RYfLFqSnIAWwUDYADlgebL4YCJYpBBKW5lrLJ6Edb/XFPH8YkxbOW4AN/eqfh8LHCcw3SOCmzJZaRpKEtBCWZozMl2Y2F7crhdQ+eBatHp5GMsM0SE+VpF2t03Fx+eLRHR1ROuWqUXP7NIxpA7XO598TtTtY2GoH88JgOLy4QZWAEJcRhmTau3VRyQI1WKlj4j+I6Lf7qqDawHr1OJhF8DVTUR3FOQUJ6xndb+oGxHp64OqMmEEq1FAojZTdoOSN3t+6fyP54UfGpLPWhiVmad2ZW2ax5be1h8sXuDTvlxznuPvX/np9lDjWBsADRsmue5xDmq04ijZTHcsW7m2wwpxE2sGCcN+okZol/E1r39tre98F08dzrPTljW4WSIsLYjo016oRM1+YF+5FqSKPQtup544rEjmpZYJVDJMjRsp6gix/I4lZggJOBHcu1ziUNzbphNbKWSDe68uo7YvVK1JS0CmCRBTxp94G4A6nFMBBFwb4nFdPHl8tFHpCSG5Nt/UfPFXFQmYNF7KaGQRklDZlUxzZlPPT7Rs1xta/r88QU9WtKZYzEjx6GkKMLiRWvqVu+/8AEdsQzM0SMyxl2H9kGxOOKc0MMjzVkcM8UnOSmqG8SE9bjY29LbHAr2h5TcM2M+9pSt8MD3Sl3TqpuGqdIAKzwo1WxZSAFCi3O/YdL9MWSkFTXgSlmp6Yjy6dnlHf8K/mfTFe+Dy9aiOCHNpfg50UQtrDqjKbhWHIg39DtzwdUVuaU9VRUtTUiJXlKirhsyMSp0hwdxvbY8+hxhySjb9dlY3eKkp2djoijUknnYDAlDSmZvjaxAah90Rt/AXoo9e57+2IlqWrXWkqkEckLh5wN1ZR90qeqk/TSQcME0id1SXxARqueuFo1YUN0ttIFkRDe73sfbf+fbANfTwpOk8sYMbkIzgkPGTsGBB5XsPnfvgiuOmJJRzikRvlex/InEWazXi+CjRZZ6lWVVY2VV6sx7C49SbAYRKonkqctkD1DmenB2mIGpP8duY/F9e+K1xRFHUSPWmFGAszhlBB9/Taxt0OGFLW5pUT1lLT1QmRJAhq57KgsoDBQOe99hy6nAJo8vkqJIZ82lNHTxlZW1hBIx30qOQAA9Tva+FDjspWijZWVlUKto4REioVWTSBYRKLaVXtv/D1wdldOcwqI6dDovzPYDCqo+BlkWakjigiQeWSpqG8WY9LDc235W3OCsszCWimiqkj0uNzGx6crG2NrwFzThXMj9/U/wBeSC8RaRMHO91F55l7ZdUrFr1oy6lNrH1vhdhjVVFRxDmKBI1ViNKLfZQNyScDtRPBM8c40shsVwfhcWtDZD4kNeLJLdkOjsh2OCFnUrvse2IDDIsYkMbhCSAxGxIxziYgOTLIW3e92cgAbk9hgqLhajzWjE1YGinlH6p+TIOY+dt8BU0qJUF6ymnlVGvHHHpKt2LEn8uXviwUFU+YRvXyR+DCl44xfUbA+ZvUk2Hy9cY/2hxsj28prSG3uRVny8kZ4fCGf9Lt32QC8FItMyxzRSX+7ePSpbuxHmP1xD/VfMI6Mw1FXTrAo1O4DM9ue1zt7WxaPi28IUw2UGxYDcjESsaupipFXX4bl5ATzCWNvmxH0OMwyMPe1rDdonznC7Sehy3MKWt1VFSkqQp4bXFn8wVgD0NtsGV1SaancpJpnKkRAEai3IWB57kYMqZPBzWUTwyolTGrqbavMmzcr9CuBaqjjrJHmoyi1kKgxSaiNieR9L3FiOuOxMWSUtGwTQ7MLKymq/j6DSZA8/gWkXbUHHcDluMR5jk9fXZhJNFVpTwyRol1W7i17jfYbk98ZBRrl0dVPVOpqpIP1kmom5N9h+XLsMSrWSUc4jMU8i2s5K2JAHlcA7nYEH/D9Wsic4EtXXR0SSXhmvWn+EjrKfwr+VyGVvnY7+1sTnghZqYIJoQyi7BY9Sqe6k+YfXD+WO4Ey2KuLgqbg+oONsXI8NC2pVCsO4PL5c8Nog+JP5ruiqv6Ey/KaJWVlilf7tTKPvt1jcjkdj/N8DQzLOmtQQOW+LHVPHDLV0dTBNLDKqz3jXVpvs2w3+8L3HK+K21RTpMIkqVnV/uOAQT6MLbH8jjU+zmNDCYnuoHYdL+PRDOIwl45gFlF0lVJRTrPCQJF5XFxiR61p3eWZryMbk254FxmNiWNJutUGDiBSuNPWU0eQuImVzFF50J3BPf5nFONugxvWxGksbY1iGDDiIuN3afJLnrTZRVOvwH0MFa2xPTD6nSrjFFSymCKK2vwIlPlVFvYsTvuV6YTUtTSrXL8RJ5ILOUUFmdv7IsO3P6YYw5zFNXzzzRSQxU9KxGogs13Xt1NgLYyPtFIZpPACQzQnpZRjh7MjPFudV3xDxEvDNCKw0ktW7NpREIFjyDMT0uQPc4rP9ZeL8jqTUy5B8BFUsBee0zMQLttqW1zv+WLbX5YldlS1VRpchGmdLXVgUNl9h/qeuGGfZelfVUDGMmOnJblcEMAPysMC8CwZHOb7wVuV+VtAaqo5jxpmlNl9JW5pS2DOZI2hh80ZBtewJuCDa1+RxZRmUdetDm1IS6SRkOq7llI1C3fkSO9rc8S5nkcFfQx0sbvKUGmIEfs+W97dMPJqGnnMZZLGNgyspsQQb9MWxh3S3nULZfJI87raagonrZplWnMLBpOYtdTcW57XxV6njOvz+nfNMuoCkdFIrxmSMhyCeZuRt3F8X6TK42ZTGQqiQSaCLqG7jt1wqyvI4KCgakkd4i40yqB+0t1vbe+E5D4m5W7f0udJtQVGoOKeMp5Z58v4fSuptfnjjURhSRe4XW1iedwbHFkyjiZ88y+LOIKGWnCy/DyxSMCWU9VI7NaxPr74cZFl6ZfPmDeERHUENa1gAoty9bnAb0CfoGJ4dEJSlClbWVk030n26HofnipjYw1jXOHiKmikzDULMwr4IquhrNTGKRJIyyqSRupFxz2IPthJVLGlZKsLq8L2ljZTcFW7exBxFVvUO1MWk0zOzSzoAbI1wLhuRuAL2645WGNHZ1UKzcyOuDXs5hJb/kA0NviP/CqPEZWBvKO6s/Dc9BFltQJ2iDljrD2uy229+uK2bXNth0vjuFI3ZhJJ4YCkg2vc22HzxxjVxxBj3OvdCXvzNA7Lpo2XmLY5xLO6tpsb4ixMNkwrOV/XniOF5BmKyU9DUV0lMAXijjYrZr6bnkORIvjMrIzqrFPFK8CB9L2W87W56EPIfjawHS+PQaTLaLKKV0pYFiW3mI3Z/Uk7k++BXEZonsMBF2ruFieHcy6SDKWepy/wXGk/BqhQm+k3dbflgnh7Okelgp8xHhTaR4Ush8sqkXHm/eHKx+WBeGH8T4l+isE/wAzn/6xxT8NwV+SVCpqNVC0saKx1KHVjp2JtY7YxmBD2zOaw/NGpC3L4lcMcTNIsZMUYkfopbSPrvjz002fZbktRmlPmaRpDGWaFA6eGw5gobi6nmPTDbL34hBiiq848SVow11po1Um2/cj54OsY8izp6qo5zRsrZE0jIDKgR+qhtQ+uO72GKfmMnEhWZKTNxDIiEgyQxML26AWYjCpqXPsxyWnzSfMklSaMMkEgd/EY8gEFhcnl745zHgeHX1XNcCdVYeIc7QUtRT5cDLKVPjTRnyxqBuNX7x5WHK+IM3keloWpkXUTSaVW9rkMq2/zYjqeHKegyemRtQqZZIY3CkhSxYFtgbWG+N8SSBGpZCCAzFD/wB6H/1gFjQ50zWvPyVuMty+FJa2uqaqujNbRz0cjx2iikjYDSvOxOxO45emOcX2syyhzelVKqBZFt5W5MnqrDcH2x59mZGTVXw8sjzqX0JdbTrfkHQcx+NbqetsbPh00bGCBoqkExUTieZupMZjMZgsqSzGAXIHfFch4rhlijlV9SSKHXfaxFxieLiaKWaOO6JrdV1HcC5tfEXNan8ty9D4Hpokyha4i9RXFpXa2+gMQi+wA5dyThzUVNK8rUTVEYnK6/D1ea3e2KPmdW8maTUyyZ0z6yFp4mEai37o322OI8yzPMo88lr/AIeOKWngW6SC9ozYWb181umPOsR7QtzuflOjqPXTW/kBstVFw05Q2+ia8IpeGsnYhUaoaNLtYG3v/O2DFr5cnqcwRYo5FmcSxsZ40VX0gMGu1xuL8sJqk0E+XQ0EFKs3h6amojSbS9IJBqDC43U3O5vblhRWvTNmFVJSo/hO5C6lB2ta+++/PfA+bH/w5eY0XfcnrrtXw6qaPCc4Vdfvx/Cs8OS5hnFdLLUyqlI0okdoSVWp8qjTp1EFLi9zuTtsL3sULU1NG6TSwFowzPci6rzN+wxXck4hho6fKsrWCVXkikbzJsFRrMxbkOd98I62orf01XSvVUCTSU7B3VgUZLW0j8RAGC+M4wYYIpMt56+yqQYIPke2/d/tX4iDMKYPSSROjEfrI7EG3qMVyXJswyatilgnjajWRnjeoYslOdBASxYWW52IuQdt9sDcNZycsyhw1XSyhVMog1WeJBqLk7b9Da+F/E9YKnNkd455qdrOiyzfqpUIFiluQPe5wx/G+Xgm4nLd6V2Ppf8AdJ7cBmxBivb98lYpcxnzDM6GlqqOSlanLTyaypVmA0jSQdxdjvtgTP6WprFpJKeCSbROBIEF7KTe/wDPfCuXN8xE1ZVU8dFEKVY9Z8MO2k2CjVve1+eCM+rBXUEKFBGyT0+tUuAC8Vzb64HT49ksjp2A+HWtutaH4g9FMzCOZla47/7+VdRUUtLGEkqYUt++4GEXG0EE2UfpBCPHoysiOv8AajZgGW/UEH6gYp8UEDZotI8EAXxAhJRzfe1tzt74XZ/nEuX5BQUoqHhiqZKiMkjUh0mMgEdPQj1wT4Pxh+KxQjLQN9b7V5Duq+NwTYoS6726d08IsSO2MxXP64RE7qBjJOL4IopJn0BI1Lk35AC5x6BzWrM8spX9m7O+G+OuAoKGqy+hkzjJwKapDxgvJH/dyeoI8pPdT3GPWTwhw8QQcloCP+iMfnrwTxtnPAHEEGeZHU+DVReVlYXSZDzRx1U/6EWIBx9i/wBHn2luC+M6aKHM6yLh/NCAHp6x7RM34JTsR6NY++PPsbDOxxfG4kfE6I/HkOhCvVbwrUVlfUzrmEcUUq+Gi6CSqWFl9ALW2wE+RZ09DUl4fFqKuRYn1sNSonJr3tYkfkMWqmq6esiEtNPDPGwuHicOp+YxLgE/DxPJLgbN7E9d977n5ogzFSNAArSunZJM2yaomiooKIKYgypVIH0LKoCi7HqPLb6YXZpkOZ5lX1FRBSCmRr+WWpB1HuoHK/0xbMZh00bJrz3rXXtoOl/VJHO+Oq6flKMqyhHoYf0nlyfExRPTqXfXI0R3Iv0BPIX7YByzhsS1stTWUEFJSspWOlI1OvZr9D/NsWXGYe8MeGhwvLtddq10+mg7gpolc3Nl0tIcnyKSkeqpq6jo56YKUinMY1yqwsR7WuDfENVwqP0lRSRIJaXxRG0SoFjp4FA0rb64smMwmRhjERFtBv1/dNeiUTPDy8bnT9+6RVPB9DUTvIs09PG6qvgxAaRYW5nnyvjvO8jNRlojoIVaoEkTMSQrSaV03J5Xth1jMN5bKcA2s29fvmk50lgk3Spz8OZzUVJqZYlaUkEtLWAk2O17DphlQ8KUU2W08Oc5fSVU8UkjqJFDiPVsbe4GH+Iqmrp6OIy1M8MEa7l5XCKPmcJDC2J5fHeY9b7/AAASy4h0jcjqpLRwhw8P+S0H/iGPJvtI51w3wLwHPQ0uXUMecZwDTUwSMB44/wC8k9AB5Qe7DscNP6Q/tLcFcGU0sOWVkXEGaAEJT0b3iVvxyjYD0W59sfHXGvG2c8f5/PnmeVPjVUvlVVFkhQckQdFH+pNyScHMFDO9wfI4gDzOqoyZBoAv/9k="  # 官方 App 图标 (128x128) base64 内嵌
CENTER_PARSE = True  # 本机页面用 parse=1 强制 WebView 打开 (常开)
CENTER_PLAYURL = ""  # 可指定影视仓里的解析器, 如 "parse:嗅探" (ext center_playurl)
CENTER_MAIL = ""      # ext mail  : 注册/改密用的邮箱
CENTER_CODE = ""      # ext code  : 邮箱验证码
CENTER_RESET = ""     # ext reset : 1=用 code 重置口令 (而不是注册)


# 官网素材直链 (2026-12-21 实测可下载)
_ASSET_URLS = {
    "hero.jpg": "https://p0.meituan.net/imgupload/f78a247308ba5890b603115406bd62f3104228.jpg",
    "sub.jpg": "https://p1.meituan.net/imgupload/2eec75be302de01c749d2fdb11a9f7eb112490.jpg",
    "brand.woff2": "https://cdn.waimaimingtang.com/file/images/bwc/20261028010552-a8dfd0aa85.woff2",
}


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)


def _asset_dirs():
    """素材目录候选: 源文件旁边的 myuko_assets/ -> 系统临时目录(应用缓存)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    out = []
    try:
        out.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "myuko_assets"))
    except Exception:
        pass
    try:
        out.append(os.path.join(tempfile.gettempdir(), "myuko_assets"))
    except Exception:
        pass
    return out


def _asset_fetch(url, timeout=15):
    """下载一个文件 (官网素材), 失败返回空。"""
    if not url:
        return b""
    try:
        import urllib.request as _rq
        # 注意: 带官网 Referer 反而 403 (实测), 所以只发 UA
        req = _rq.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"})
        with _rq.urlopen(req, timeout=timeout) as r:
            return r.read()
    except Exception:
        return b""


def _cleanup_legacy_files():
    """把旧版本写进账号目录的多余文件清掉 (只删我们自己写的那些)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    try:
        p = _acc_path(create=False)
    except Exception:
        p = ""
    if not p:
        return
    base = os.path.dirname(p) or "."
    try:
        dev = os.path.join(base, "myuko_device.json")
        if os.path.exists(dev):
            os.remove(dev)
            _log("已清理旧文件: %s" % dev)
    except Exception:
        pass
    try:
        ad = os.path.join(base, "myuko_assets")
        if os.path.isdir(ad):
            names = set(_ASSET_URLS.keys())
            left = []
            for f in os.listdir(ad):
                if f in names:
                    try:
                        os.remove(os.path.join(ad, f))
                    except Exception:
                        pass
                else:
                    left.append(f)
            if not left and not os.listdir(ad):
                os.rmdir(ad)
                _log("已清理旧目录: %s" % ad)
    except Exception:
        pass


def _asset_ensure():
    """把官网素材(立绘/字体)写进手机文件夹 —— 源旁边没有 myuko_assets/ 也能显示。"""
    for d in _asset_dirs():
        for name, url in _ASSET_URLS.items():
            p = os.path.join(d, name)
            try:
                if os.path.exists(p) and os.path.getsize(p) > 2048:
                    continue
            except Exception:
                pass
            try:
                os.makedirs(d, exist_ok=True)
            except Exception:
                continue
            try:
                data = _asset_fetch(url)
                if data and len(data) > 2048:
                    with open(p, "wb") as f:
                        f.write(data)
                    _log("素材已写入 %s (%d 字节)" % (p, len(data)))
            except Exception:
                pass

KEY_VERSION = ""          # bootstrap 下发的 keyVersion (签名规范化串里的 k)
SIGN_TEMPLATE = ""        # ext: 指定单一模板 (则只用它)
# 实测 (2026-12-19: 用寻址服务拿到 endpoints, 再直接打 bootstrap.jpg 验证):
#   https://qbfbf.zshtys888.com   -> GET /api/v1/app/client/auth/bootstrap.jpg = 200 + JPEG
#   http://1.14.219.185:7090      -> 同一张 bootstrap.jpg (polyvision 组的 http 端点)
#   https://rgxbm.xiaoxiangkj.com -> APISIX, bootstrap.jpg 回 JSON (另一套服务)
# 旧的 api.magpiebridge.io 是错的 (nginx 403, 路径不存在), 已移除。
DEFAULT_BASE_CANDIDATES = [   # ext 未给 base_candidates 时的默认候选域名
    "https://qbfbf.zshtys888.com",
    "http://1.14.219.185:7090",
    "https://rgxbm.xiaoxiangkj.com",
]
# ---- RDIC 寻址 (BuildConfig addressing.*) ----
ADDRESSING_APP_ID = "2090385866238025728"   # BuildConfig addressing.appId
ADDRESSING_NODES = [                        # addressing.initConfigB64 里的 bootstrap_nodes
    # 【存活实测 2026-12-21】三个都 200, config_version=0.7.72, 延迟 0.07~0.09s:
    "101.32.65.111:8080", "43.162.221.241:8080", "42.194.164.97:8080",
    # "43.162.187.126:8080" —— 2026-12-21 实测 8s 超时(已死), 留着只会拖慢冷启动
]
ADDRESSING_GROUPS = ("polyvision", "hotplug", "p2p")   # 业务 API 在 polyvision 组
ADDRESSING_ON = True          # 允许用寻址服务自动解析业务域名
BASE_CANDIDATES = list(DEFAULT_BASE_CANDIDATES)   # ext 未给 base 时依次探测的业务域名
# x-signature 的消息拼串候选 (服务端拒了就自动换下一个)
DEFAULT_SIGN_TEMPLATES = [
    # 证据型: libzhuque.so 里的规范化串字面量 (0xeef33)
    #   "v=1;k=;t=;n=;src=n;s=x-zq-cg"
    #   -> v=版本 1, k=密钥版本, t=时间戳, n=nonce, src=n, s=x-zq-cg
    "v=1;k={key_version};t={ts};n={nonce};src=n;s=x-zq-cg",
    "v={ver};k={key_version};t={ts};n={nonce};src={src};s={scope}",
    "v=1;k={key_version};t={ts};n={nonce};s=x-zq-cg",
    # 兜底型: 常见约定 (服务端拒签就自动换下一个)
    "{app_id}|{op}|{method}|{path}|{ts}|{nonce}|{body_hash}",
    "{app_id}|{ts}|{nonce}|{path}|{body_hash}",
    "{ts}|{nonce}|{method}|{path}|{body_hash}",
]
_SIGN_INDEX = [0]
_BASE_PROBED = [False]   # 是否已成功锁定业务域名 (探测成功后置 True)
_BASE_TRY = [0]           # 探测失败次数 (上限后不再自动重试, 需重新 init)
_BASE_MAX_TRY = 3         # 最多自动探测几次 (每次失败要等超时, 别无限重试)
# 【补丁62】探测并发/冷却: 见 _pick_base 的说明
_BASE_LOCK = threading.Lock()   # 业务域名探测互斥 (同一时刻只允许一个线程在探)
_BASE_WAIT = 15.0                # 别的线程最多等这么久 (等不到就快速失败)
_BASE_COOLDOWN = 20.0            # 探测失败后的冷却秒数 (冷却内快速失败, 过了自动重探)
_BASE_LAST_FAIL = [0.0]          # 上次探测失败的时间戳

_lock = threading.RLock()
_last_req = [0.0]

# 允许用"命名规则"推路径的 op 前缀 (只对已知业务域放行)
_OP_PREFIXES = (
    "video", "resolve", "comment", "danmaku", "home", "type", "filter",
    "auth", "device", "favorite", "history", "vip", "welfare", "banner",
    "schedule", "guide", "config", "ui", "notice", "feedback", "review",
    "cloudvod", "membership", "download", "push", "benefit", "popup",
    "interaction", "episode", "skin", "shop", "member", "ad", "user", "app",
)


_LOG_ON = False          # 默认不往 logcat 刷日志 (补丁61); 排障时改成 True


def _log(msg):
    """日志: 默认**静默**。 (完整版见《动漫共和国_源码注释存档.md》)"""
    try:
        if not _LOG_ON:
            return
        print("[动漫共和国]", msg)
    except Exception:
        pass


DEVICE_SOURCE = "uuid_timestamp"   # ext device_source= 可以改 (oaid / uuid_timestamp)
DEVICE_OVERRIDE = {}               # ext: device_name / device_model / os / os_version


# 【补丁35】设备标识不再单独写文件 (用户不想在 /storage/emulated/0/动画/ 里
# 多出 myuko_device.json), 改成存在账号文件里 (myuko_acc.json 的 deviceId 字段),
# 账号文件本来就是"退出登录时会删掉"的那个, 正好一起清。


def _android_build():
    """真机的 Build 信息 (Chaquopy 里能取到; 不是 Android 就返回空 dict)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    out = {}
    try:
        from java import jclass
        b = jclass("android.os.Build")
        v = jclass("android.os.Build$VERSION")
        for k, attr in (("brand", "BRAND"), ("model", "MODEL"),
                        ("manufacturer", "MANUFACTURER"), ("board", "BOARD"),
                        ("device", "DEVICE"), ("hardware", "HARDWARE"),
                        ("product", "PRODUCT")):
            try:
                out[k] = str(getattr(b, attr) or "")
            except Exception:
                out[k] = ""
        try:
            out["release"] = str(getattr(v, "RELEASE") or "")
        except Exception:
            out["release"] = ""
    except Exception:
        pass
    return out


def _is_tv():
    """是不是电视盒子 (App 按 leanback 判断, 决定 os 报 Android 还是 AndroidTV)。"""
    try:
        from java import jclass
        act = _center_activity()
        if act is None:
            return False
        ctx = act.getApplicationContext()
        pm = ctx.getPackageManager()
        return bool(pm.hasSystemFeature("android.software.leanback"))
    except Exception:
        return False


def _device_id():
    """设备标识 (见逆向结论 24)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global DEVICE_ID
    if DEVICE_ID:
        return DEVICE_ID
    try:                      # 跟着账号文件走 (见上面的说明)
        v = str(_acc_load().get("deviceId") or "")
        if v:
            DEVICE_ID = v
            return DEVICE_ID
    except Exception:
        pass
    DEVICE_ID = "%016x" % random.getrandbits(64)
    return DEVICE_ID


def _sha256_hex(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# 4. HTTP 层: 有 requests 用 requests, 没有退回标准库 urllib
#    (影视仓部分壳不带 requests, 缺了整个源会空掉)
# --------------------------------------------------------------------------
def _http(method, url, data=None, headers=None, timeout=None):
    timeout = timeout or TIMEOUT
    h = dict(headers or {})
    h.setdefault("User-Agent", "okhttp/4.12.0")
    h.setdefault("Accept", "*/*")
    last = None
    if _SESSION is not None:
        try:
            if method == "GET":
                r = _SESSION.get(url, headers=h, timeout=timeout)
            else:
                r = _SESSION.post(url, data=data, headers=h, timeout=timeout)
            return r.status_code, r.content
        except Exception as e:
            last = e
    else:
        last = RuntimeError("requests 不可用")
    try:
        import urllib.request
        req = urllib.request.Request(url, data=data, headers=h, method=method)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), resp.read()
    except Exception as e:
        raise RuntimeError("HTTP %s %s 失败: %s" % (method, url, e)) from last


def _throttle():
    """全局串行 + 最小间隔, 防客户端并发拉首页/分类把服务端打到限流。"""
    with _lock:
        wait = MIN_INTERVAL - (time.time() - _last_req[0])
        if wait > 0:
            time.sleep(wait)
        _last_req[0] = time.time()


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)


def _aes_tables():
    """AES S-box / InvS-box (纯 Python, 影视仓壳里通常没有 cryptography)。"""
    global _AES_SBOX, _AES_ISBOX
    if _AES_SBOX is not None:
        return _AES_SBOX, _AES_ISBOX
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6)) ^ ((q << 3) | (q >> 5)) \
            ^ ((q << 4) | (q >> 4))
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    isbox = [0] * 256
    for i, v in enumerate(sbox):
        isbox[v] = i
    _AES_SBOX, _AES_ISBOX = sbox, isbox
    return sbox, isbox


_AES_SBOX = None
_AES_ISBOX = None
_AES_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36,
             0x6C, 0xD8, 0xAB, 0x4D, 0x9A]


def _xtime(a):
    a <<= 1
    if a & 0x100:
        a = (a ^ 0x1B) & 0xFF
    return a & 0xFF


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r & 0xFF


def _aes_expand_key(key):
    sbox, _ = _aes_tables()
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [sbox[b] for b in t]
            t[0] ^= _AES_RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            t = [sbox[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return w, nr


def _aes_decrypt_block(w, nr, blk):
    _, isbox = _aes_tables()
    s = [list(blk[i::4]) for i in range(4)]
    for r in range(4):
        for c in range(4):
            s[r][c] ^= w[4 * nr + c][r]
    for rnd in range(nr - 1, -1, -1):
        for r in range(1, 4):
            s[r] = s[r][-r:] + s[r][:-r]
        for r in range(4):
            for c in range(4):
                s[r][c] = isbox[s[r][c]]
        for r in range(4):
            for c in range(4):
                s[r][c] ^= w[4 * rnd + c][r]
        if rnd:
            for c in range(4):
                a0, a1, a2, a3 = s[0][c], s[1][c], s[2][c], s[3][c]
                s[0][c] = _gmul(a0, 0x0E) ^ _gmul(a1, 0x0B) ^ _gmul(a2, 0x0D) ^ _gmul(a3, 0x09)
                s[1][c] = _gmul(a0, 0x09) ^ _gmul(a1, 0x0E) ^ _gmul(a2, 0x0B) ^ _gmul(a3, 0x0D)
                s[2][c] = _gmul(a0, 0x0D) ^ _gmul(a1, 0x09) ^ _gmul(a2, 0x0E) ^ _gmul(a3, 0x0B)
                s[3][c] = _gmul(a0, 0x0B) ^ _gmul(a1, 0x0D) ^ _gmul(a2, 0x09) ^ _gmul(a3, 0x0E)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def _aes_cbc_decrypt(key, iv, data):
    """AES-CBC 解密 + 去 PKCS7 填充。"""
    if not data or len(data) % 16:
        raise RuntimeError("密文长度不是 16 的倍数")
    w, nr = _aes_expand_key(key)
    out = bytearray()
    prev = bytes(iv)
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        dec = _aes_decrypt_block(w, nr, blk)
        out += bytes(a ^ b for a, b in zip(dec, prev))
        prev = blk
    pad = out[-1]
    if 1 <= pad <= 16 and len(out) >= pad:
        del out[-pad:]
    return bytes(out)


def _resolve_addressing():
    """用 RDIC 寻址服务解析业务域名 (本轮新增, 已实测可用)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    out = []
    for node in ADDRESSING_NODES:
        url = "http://%s/api/v1/resolve?app_id=%s" % (node, ADDRESSING_APP_ID)
        try:
            code, body = _http("GET", url, None, {}, 5)
        except Exception:
            continue
        if code != 200:
            continue
        try:
            j = json.loads(body.decode("utf-8", "replace"))
        except Exception:
            continue
        data = j.get("data") or {}
        eps = data.get("endpoints") or {}
        for grp in ADDRESSING_GROUPS:
            for e in eps.get(grp) or []:
                host = e.get("host")
                if not host:
                    continue
                proto = e.get("protocol") or "https"
                port = e.get("port") or 443
                if proto == "https" and port == 443:
                    out.append("https://" + host)
                elif proto == "http":
                    out.append("http://%s:%d" % (host, port))
        _log("寻址解析: tenant=%s config_version=%s" % (data.get("tenant_id"),
                                                    data.get("config_version")))
        break
    return out

def _pick_base_raw():
    """ext 没给 base 时: 先用 RDIC 寻址解析业务域名, 再按候选域名探测。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global BASE_URL
    if BASE_URL:
        return BASE_URL
    if _BASE_PROBED[0]:
        return ""
    if _BASE_TRY[0] >= _BASE_MAX_TRY:
        # 已经试够多次: 不再自动重试 (免得每次请求都等一轮超时)
        return ""
    _BASE_TRY[0] += 1
    _BASE_PROBED[0] = True
    cands = []
    if ADDRESSING_ON:
        for c in _resolve_addressing():
            if c not in cands:
                cands.append(c)
    # 【补丁41b】重试时 (第 2 次起) 只用寻址服务解出来的地址:
    #   静态候选域名每次都要各等一轮 8s 超时 (3 个 = 24s), 而寻址节点实测只要 0.1s,
    #   偶发失败多半是寻址服务抖了一下, 重试走寻址最快. 第 1 次仍然全走 (兜底更全).
    if _BASE_TRY[0] <= 1:
        for c in BASE_CANDIDATES:
            if c not in cands:
                cands.append(c)
    probe = "/api/v1/app/client/auth/bootstrap.jpg"
    for cand in cands:
        try:
            code, body = _http("GET", cand.rstrip("/") + probe, None,
                               {"x-app-id": APP_ID or DEFAULT_APP_ID}, 8)
        except Exception:
            continue
        if code == 200 and body[:2] == b"\xff\xd8":
            BASE_URL = cand.rstrip("/")
            _log("自动选定业务域名: %s" % BASE_URL)
            return BASE_URL
        _log("候选域名 %s -> HTTP %s" % (cand, code))
    # 【补丁41】探测失败**不要**把进程毒死:
    #   原来失败一次就 _BASE_PROBED=True 永久生效, 本进程再也拿不到业务域名,
    #   真机表现 = 站点一直报未配置业务域名, 必须退出影视仓重开 (网络抖一次就废).
    #   现在失败后复位标志, 允许后面的请求再试 (最多 _BASE_MAX_TRY 次).
    _BASE_PROBED[0] = False
    _log("业务域名探测失败 (第 %d 次), 后面会再试" % _BASE_TRY[0])
    return ""


def _pick_base():
    """【补丁62】业务域名发现: 并发安全 + 失败冷却 (真正的探测在 _pick_base_raw). (完整版见《动漫共和国_源码注释存档.md》)"""
    global BASE_URL
    if BASE_URL:
        return BASE_URL
    if (_BASE_TRY[0] >= _BASE_MAX_TRY
            and (time.time() - _BASE_LAST_FAIL[0]) < _BASE_COOLDOWN):
        # 冷却期内: 快速失败 (别让每个请求都白等一轮 24s 超时)
        return ""
    if not _BASE_LOCK.acquire(True, _BASE_WAIT):
        _log("业务域名探测正在进行, 稍后再试")
        return ""
    try:
        if BASE_URL:
            return BASE_URL
        if _BASE_TRY[0] >= _BASE_MAX_TRY:
            # 冷却期过了 -> 重新给预算 (原来失败一次就废掉整个会话)
            _BASE_TRY[0] = 0
        try:
            got = _pick_base_raw()
        except Exception as e:
            got = ""
            _log("业务域名探测异常: %s" % e)
        finally:
            # 探测结束 (无论成败) 都清掉"正在探测"标志, 免得后面一直秒失败
            if not BASE_URL:
                _BASE_PROBED[0] = False
        if got:
            _BASE_LAST_FAIL[0] = 0.0
            _BASE_TRY[0] = 0
        else:
            _BASE_LAST_FAIL[0] = time.time()
        return got
    finally:
        _BASE_LOCK.release()


def _stego_parse(data):
    """解析 bootstrap JPEG 尾部载荷 -> (iv, ciphertext, hmac)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    pos = data.rfind(b"\xff\xd9")
    if pos < 0:
        raise RuntimeError("bootstrap 响应里没有 JPEG EOI (FFD9)")
    while pos >= 0:
        tail = data[pos + 2:]
        if len(tail) >= 56:
            plen = int.from_bytes(tail[4:8], "big")
            if plen > 0 and plen % 16 == 0 and len(tail) == 56 + plen:
                iv = tail[8:24]
                ct = tail[24:24 + plen]
                mac = tail[24 + plen:56 + plen]
                return iv, ct, mac
        pos = data.rfind(b"\xff\xd9", 0, pos)
    raise RuntimeError("bootstrap 尾部布局不合法 (长度不自洽, EOI 之后没有合法载荷)")


def _iter_candidate_keys():
    """产出候选密钥 (hex), 交给 bootstrap 的 HMAC 校验当判定器。 (完整版见《动漫共和国_源码注释存档.md》)"""
    import binascii
    import hmac as _hmac
    import struct as _struct
    try:
        seed = bytes.fromhex(APP_CONFIG_SEED_HEX)
    except Exception:
        return
    appid = (APP_ID or DEFAULT_APP_ID).encode("utf-8")
    try:
        ver = bytes.fromhex(APP_CONFIG_V_HEX)
    except Exception:
        ver = b""
    now = int(time.time())
    slots = []

    def _native_slot(T, K, sh):
        """复刻 native: slot = asr(smulh(T, K), sh)  (算术右移, 64 位有符号)"""
        p = (T * K) & ((1 << 64) - 1)
        if p >= (1 << 63):
            p -= (1 << 64)
        return p >> sh

    # native 里派生用的是 K=0x679024d03d165b7, sh=20;
    # magic_sdk_slot_from_time 用的是 K=0x48d159e26af37c05, sh=10。两种都试。
    for T in (now - 2, now - 1, now, now + 1, now + 2):
        for unit in (1, 1000):
            for K, sh in ((0x679024d03d165b7, 20), (0x48d159e26af37c05, 10)):
                sl = _native_slot(T * unit, K, sh)
                slots.append(sl)
                slots.append(sl - 1)
                slots.append(sl + 1)
    # 早期版本按"时间/窗口"算的, 一并留着 (万一服务端用的是窗口口径)
    for win in (2592000, 2592001, 5184000, 86400, 604800, 3600, 2419200):
        for unit in (1, 1000):
            sl = (now * unit) // win
            slots.append(sl)
            slots.append(sl - 1)
    slots.extend(range(0, 8))
    slots = list(dict.fromkeys(slots))
    labels = ["", "zq", "zhuque", "zk", "cand", "candidate", "candidate_key",
              "bootstrap", "boot", "key", "app", "x-zq-cg", "zq-cg", "zqcg",
              "myuko", "secret", "stego", "payload", "slot", "zqkey", "zqcand",
              "bootkey", "cfg", "config", "appcfg", "zqcfg", "v1"]
    seen = set()

    def _emit(b):
        h = binascii.hexlify(b).decode("ascii")
        if h in seen:
            return None
        seen.add(h)
        return h

    for b in (seed, seed + appid, appid + seed, seed + ver, ver + seed):
        h = _emit(hashlib.sha256(b).digest())
        if h:
            yield h
    h = _emit(seed)
    if h:
        yield h
    for k, msg in ((seed, appid), (appid, seed), (seed, seed + appid),
                   (seed + appid, seed), (seed, ver), (ver, seed)):
        if len(k) > 64:
            k = k[:64]
        h = _emit(_hmac.new(k, msg, hashlib.sha256).digest())
        if h:
            yield h
    for label in labels:
        lb = label.encode("utf-8")
        for slot in slots:
            for sb in (str(slot).encode("ascii"),
                       _struct.pack("<Q", slot & 0xFFFFFFFFFFFFFFFF),
                       _struct.pack(">Q", slot & 0xFFFFFFFFFFFFFFFF),
                       _struct.pack("<I", slot & 0xFFFFFFFF)):
                for tail in (lb + appid + sb, appid + lb + sb, lb + sb,
                             sb + lb + appid, appid + sb + lb):
                    h = _emit(hashlib.sha256(seed + tail).digest())
                    if h:
                        yield h
                    h = _emit(_hmac.new(seed, tail, hashlib.sha256).digest())
                    if h:
                        yield h
                    h = _emit(_hmac.new(appid, tail, hashlib.sha256).digest())
                    if h:
                        yield h


def _chain_candidate_keys():
    """显式配的 bootstrap_keys 优先, 再接上自动派生的候选族。"""
    for kh in BOOTSTRAP_KEYS:
        yield kh
    if APP_CONFIG_SEED_HEX:
        for kh in _iter_candidate_keys():
            yield kh


def _bootstrap_once():
    """拉一次 bootstrap 并解出签名密钥。成功返回 True。"""
    global SIGN_SECRET, HMAC_SECRET, MASTER_SECRET, KEY_VERSION
    if SIGN_SECRET or HMAC_SECRET:
        return True
    # App 级固定密钥已经可用 (实测服务端接受) -> 不用再暴力 bootstrap 候选
    if _sign_secret() or _hmac_secret() or _master_secret():
        return True
    if not BOOTSTRAP_KEYS and not APP_CONFIG_SEED_HEX:
        return False
    if _BOOTSTRAP_TRIED[0]:
        return False
    _BOOTSTRAP_TRIED[0] = True
    base = _pick_base()
    if not base:
        return False
    url = base.rstrip("/") + OPS.get("auth.bootstrap",
                                    "/api/v1/app/client/auth/bootstrap.jpg")
    # bootstrap 这一步服务端是"跳过 API 签名"的 (KtorApiExtender 守卫),
    # 但必须带 appId, 否则服务端回 "semantic op not provisioned (appId)"。
    bheaders = {"x-platform": PLATFORM,
                "x-app-id": APP_ID or DEFAULT_APP_ID,
                "x-device-id": _device_id()}
    try:
        code, body = _http("GET", url, None, bheaders, TIMEOUT)
    except Exception as e:
        _log("bootstrap 拉取失败: %s" % e)
        _BOOTSTRAP_TRIED[0] = False      # 网络故障, 下次允许重试
        return False
    if code != 200:
        _log("bootstrap HTTP %s" % code)
        return False
    data = body
    if data[:1] == b"{":
        try:
            import base64
            j = json.loads(data.decode("utf-8", "replace"))
            if isinstance(j.get("data"), str):
                data = base64.b64decode(j["data"] + "=" * (-len(j["data"]) % 4))
        except Exception:
            pass
    try:
        iv, ct, mac = _stego_parse(data)
    except Exception as e:
        _log("bootstrap 载荷解析失败: %s" % e)
        return False
    import binascii
    import hmac as _hmac
    tried = 0
    for kh in _chain_candidate_keys():
        tried += 1
        try:
            key = binascii.unhexlify(kh.strip())
        except Exception:
            continue
        # 【实证修正 2026-12-19】native 的候选密钥是 **64 字节** = [aesKey32 | macKey32]:
        #   - HMAC-SHA256(iv+ct) 用 **后半段** (macKey) 校验
        #   - AES-256-CBC 用 **前半段** (aesKey) 解密
        # 之前把同一个 32B 密钥同时用于 HMAC 和 AES, 所以永远解不开。
        # (证据: /workspace/re/newapp/check_boot_split.py -> split-mac ok=True,
        #  用前半段 AES 解出完整 BootstrapConfig JSON)
        if len(key) == 64:
            aes_key, mac_key = key[:32], key[32:]
        elif len(key) == 32:
            # 兼容旧的 32B 写法 (半拆分不适用时退化)
            aes_key = mac_key = key
        else:
            continue
        if _hmac.new(mac_key, iv + ct, hashlib.sha256).digest() != mac:
            continue
        try:
            pt = _aes_cbc_decrypt(aes_key, iv, ct)
            cfg = json.loads(pt.decode("utf-8"))
        except Exception:
            continue
        SIGN_SECRET = str(cfg.get("signSecret") or "")
        HMAC_SECRET = str(cfg.get("hmacSecret") or "")
        MASTER_SECRET = str(cfg.get("masterSecret") or "")
        KEY_VERSION = str(cfg.get("keyVersion") or "")
        _log("bootstrap 解出密钥成功 (keyVersion=%s)" % cfg.get("keyVersion"))
        return bool(SIGN_SECRET or HMAC_SECRET)
    _log("bootstrap: %d 个候选密钥都没通过 HMAC 校验" % tried)
    return False


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
def _sign_md5(ts, nonce):
    """实证算法: MD5(str(ts) + nonce + appId + signSecret) 小写 hex。"""
    _sec = _sign_secret()
    if not (_sec and APP_ID):
        return ""
    msg = "%d%s%s%s" % (int(ts), nonce or "", APP_ID, _sec)
    return hashlib.md5(msg.encode("utf-8")).hexdigest()


def _sign_hmac(tpl, op, path, method, ts, nonce, body):
    """HMAC-SHA256 模板族 (未验证的兜底算法)。"""
    key = _hmac_secret() or _sign_secret()
    if not key:
        return ""
    import hmac
    h = _sha256_hex(body or b"")
    fields = {
        "app_id": APP_ID or "", "op": op or "", "method": method or "",
        "path": path or "", "ts": str(ts), "timestamp": str(ts), "nonce": nonce,
        "body_hash": h, "sha256": h,
        "body": (body or b"").decode("utf-8", "replace"),
        "device_id": _device_id(), "package": APP_PACKAGE,
        # 证据型模板用到的字段
        "ver": "1", "key_version": KEY_VERSION or "", "kv": KEY_VERSION or "",
        "src": "n", "scope": "x-zq-cg",
    }
    msg = tpl
    for k, v in fields.items():
        msg = msg.replace("{%s}" % k, v)
    return hmac.new(key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()


def _sign_candidate_count():
    """候选签名算法个数 (轮换用)。"""
    n = len(SIGN_TEMPLATES) if SIGN_TEMPLATES else len(DEFAULT_SIGN_TEMPLATES)
    if _sign_secret() and APP_ID and not SIGN_TEMPLATE_EXPLICIT:
        n += 1
    return max(1, n)


def _sign_body(op, path, method, ts, nonce, body):
    """生成 x-signature。 (完整版见《动漫共和国_源码注释存档.md》)"""
    lst = SIGN_TEMPLATES or DEFAULT_SIGN_TEMPLATES
    n_md5 = 1 if (_sign_secret() and APP_ID and not SIGN_TEMPLATE_EXPLICIT) else 0
    idx = _SIGN_INDEX[0] % max(1, n_md5 + len(lst))
    if n_md5 and idx == 0:
        return _sign_md5(ts, nonce)
    tpl = lst[(idx - n_md5) % len(lst)]
    return _sign_hmac(tpl, op, path, method, ts, nonce, body)


def _sign_rejected(resp):
    """响应里是不是"签名被拒"这类错误 (用于自动换签名模板)。"""
    try:
        low = resp.decode("utf-8", "replace").lower()
    except Exception:
        return False
    return any(k in low for k in ("sign rejected", "invalid signature",
                                  "signature mismatch", "bad signature",
                                  "signature invalid", "op dormant",
                                  "签名错误", "签名无效", "签名被拒"))


def _fp_sign():
    """x-fp-sign / x-fp-algo: 设备指纹签名。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not APP_ID:
        return "", ""
    sig = _sha256_hex(("%s|%s" % (APP_ID, _device_id())).encode("utf-8"))
    return sig, "sha256"


def _check_encrypted(resp):
    """服务端要求加密传输时的明确报错 (实测 code=4106)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    try:
        j = json.loads(resp.decode("utf-8", "replace"))
    except Exception:
        return
    if isinstance(j, dict) and j.get("code") == 4106:
        raise RuntimeError(
            "服务端要求加密传输 (4106 请求未加密): 业务通道需 esdk-v3 加密请求体。"
            "请确认 ext 里 master_secret 已配置 (或用 App 级默认密钥), "
            "且 esdk_request_encrypt 没被关掉。")

def _sync_clock():
    """心跳校时: 把本机时钟对齐到服务器时间 (对齐 App 的 TimeOffsetState)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global TIME_OFFSET_MS
    if _CLOCK_SYNCED[0]:
        return False
    _CLOCK_SYNCED[0] = True      # 先置位: 下面会递归调 _call, 防止死循环
    st = None
    for _try in (0, 1):          # 【补丁39】失败重试一次 (服务端偶发空回包/超时)
        _CLOCK_TRIES[0] += 1
        try:
            r = _call("device.heartbeat", "POST", body={
                "deviceId": _device_id(),
                "platform": PLATFORM,
                "appVersion": APP_VERSION,
            }) or {}
        except Exception as e:
            _log("心跳校时失败 (忽略): %s" % str(e)[:120])
            r = {}
        try:
            st = int(r.get("serverTime"))
            break
        except Exception:
            st = None
        if _try == 0:
            try:
                time.sleep(0.5)
            except Exception:
                pass
    if st is None:
        # 没校上: 允许后面再试 (但整个进程最多 2 次, 别把服务端刷爆)
        if _CLOCK_TRIES[0] < 2:
            _CLOCK_SYNCED[0] = False
        return False
    off = st - int(time.time() * 1000)
    if abs(off) >= 1000:
        TIME_OFFSET_MS = off
    _log("心跳校时: serverTime=%s 本机偏差=%+d ms%s"
         % (st, off, "" if abs(off) < 1000 else " (已修正)"))
    return True

def _app_headers(op, path, method="GET", body=b""):
    """组装请求头 (按 App 真机抓包对齐)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    ts = str(int(time.time() * 1000) + TIME_OFFSET_MS)
    nonce = uuid.uuid4().hex   # App 端: Uuid.random().toString().replace("-", "")
    req_id = uuid.uuid4().hex[:16]
    trace_id = uuid.uuid4().hex
    span_id = uuid.uuid4().hex[:16]
    fp_sign, fp_algo = _fp_sign()
    h = {
        "x-device-id": _device_id(),
        "x-platform": PLATFORM,
        "x-nonce": nonce,
        "x-timestamp": ts,
        "x-request-id": req_id,
        "x-trace-id": trace_id,
        "traceparent": "00-%s-%s-01" % (trace_id, span_id),
        "x-app-signature": APP_PACKAGE,
    }
    if APP_ID:
        h["x-app-id"] = APP_ID
    if APP_VERSION_HEADER:
        h["x-app-version"] = APP_VERSION
    if fp_sign:
        h["x-fp-sign"] = fp_sign
        h["x-fp-algo"] = fp_algo
    # App 真实 UA: 打开"正版通道"的开关 (不带就只给官方公告片)
    h["User-Agent"] = APP_UA
    sig = _sign_body(op, path, method, ts, nonce, body)
    if sig:
        h["x-signature"] = sig
    if ACCESS_TOKEN:
        # cookie 在 ZhuqueHeaderPolicy.forbiddenHeaders 里, 不能带
        h["authorization"] = "Bearer %s" % ACCESS_TOKEN
    return h

def _envelope(payload):
    """业务信封: {"data": "<b64>"} (服务端按 data 字段解, 见 libzhuque.so)。"""
    import base64
    blob = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return json.dumps({"data": base64.b64encode(blob).decode()}, separators=(",", ":")).encode("utf-8")


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
ESDK_ENABLED = True        # ext: esdk_enabled 关闭后按明文信封发 (服务端会回 4106)
ESDK_NEGOTIATE_PATH = "/api/v1/app/client/auth/negotiate"
ESDK_INTEGRITY_DOMAIN = b"payload-integrity"
ESDK_WIRE_DOMAIN = b"wire-code-mask"
# 已知算法 id (native magic_cipher_process 的 algoId)
ESDK_ALGO_XOR = 1
ESDK_ALGO_RC4 = 2
ESDK_ALGO_BASE64 = 3
ESDK_ALGO_TEA = 4
ESDK_ALGO_CHACHA20 = 5
ESDK_ALGO_BLOWFISH = 6
ESDK_ALGO_KEYLEN = {ESDK_ALGO_XOR: 8, ESDK_ALGO_RC4: 16, ESDK_ALGO_BASE64: 0,
                     ESDK_ALGO_TEA: 16, ESDK_ALGO_CHACHA20: 44, ESDK_ALGO_BLOWFISH: 16}
# 指纹 = XOR-fold(SHA256("EncryptionSDK.<name>.<keyLen>")) 的 1 字节 (native 注册表口径)
ESDK_FINGERPRINT = {ESDK_ALGO_XOR: 0xE4, ESDK_ALGO_RC4: 0x19, ESDK_ALGO_BASE64: 0x82,
                    ESDK_ALGO_TEA: 0x9A, ESDK_ALGO_CHACHA20: 0x3B, ESDK_ALGO_BLOWFISH: 0x75}
ESDK_WIRE_MASK_DOMAIN = b"wire-code-mask"
# 请求侧默认链 (4 节点; 服务端 negotiate 会下发可用算法集合 MagicRC4/MagicChaCha20/
# MagicBlowfish/MagicBase64/MagicTEA/MagicXOR, 这里挑覆盖多种 key 长度的四个)
ESDK_REQUEST_CHAIN = (ESDK_ALGO_XOR, ESDK_ALGO_RC4, ESDK_ALGO_BLOWFISH, ESDK_ALGO_CHACHA20)
ESDK_REQUEST_ENCRYPT = True   # ext: esdk_request_encrypt=off 可退回明文 (服务端会回 4106)
# 实测 negotiate 下发的算法集合 (顺序即 algo id 升序)
ESDK_ALGO_NAMES = ("MagicRC4", "MagicChaCha20", "MagicBlowfish",
                   "MagicBase64", "MagicTEA", "MagicXOR")
# TLV 长度 -> 算法 id 的映射在实测样本里唯一成立:
#   16B -> RC4 / TEA / Blowfish 之一, 8B -> XOR, 44B -> ChaCha20, 0B -> Base64
# 同长度有歧义, 所以 _esdk_decrypt 会同时试所有同长度候选, 用 tag/JSON 判定。
ESDK_KEYS = []             # ext: 手动给密钥区 (64B hex, 逗号分隔); 一般不需要
ESDK_DEVICE_SECRET = ""    # negotiate 下发的 deviceSecret (64 hex)

# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
UPSTREAM_OFFLINE_PROBE = True   # 公告片自愈 (取到公告片就换 device-id 重试), 常开
ANNOUNCE_URL_HINTS = ("tencent-cloud.com/admin/",)   # 官方公告片的 CDN 特征
ANNOUNCE_NOTICE = ("播放地址被服务端降级成官方公告片 (设备被风控)。"
                   "请在影视仓站点 ext 里换一个 device_id, 或稍后重试; "
                   "官网 https://www.dongman.to")
DEFAULT_PLAYER_CODE = "cn"     # 播放线路默认值 (video.detail 的 player[].playerCode)
_OFFLINE_SEEN = {}               # url -> set((videoId, episodeNum))
_OFFLINE_VERDICT = [False]
OFFLINE_NOTICE = ANNOUNCE_NOTICE

# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
FILTER_FIELD_MAP = {"地区": "area", "年份": "year", "排序方式": "sort",
                    "资费": "billing",
                    "area": "area", "year": "year", "sort": "sort",
                    "billing": "billing"}
FILTER_SORT_MAP = {"newest": "latest", "comprehensive": "", "hottest": "hottest",
                   "top_rated": "score", "most_discussed": "discuss",
                   "latest": "latest", "hottest": "hottest", "score": "score",
                   "discuss": "discuss"}


def _file_md5():
    """本文件 md5 (前 8 位): 用来确认影视仓侧跑的是不是这份新文件。"""
    try:
        with open(os.path.abspath(__file__), "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except Exception:
        return "????????"


def _sign_secret():
    """签名密钥: bootstrap 下发的优先, 否则用 App 级固定默认值。"""
    return SIGN_SECRET or DEFAULT_SIGN_SECRET


def _hmac_secret():
    """HMAC 密钥: bootstrap 下发的优先, 否则用 App 级固定默认值。"""
    return HMAC_SECRET or DEFAULT_HMAC_SECRET


def _master_secret():
    """masterSecret: bootstrap 下发的优先, 否则用 App 级固定默认值。"""
    return MASTER_SECRET or DEFAULT_MASTER_SECRET


def _esdk_parse(payload):
    """解析 esdk-v3 信封 -> (header, keys[], ciphertext, tag)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not isinstance(payload, (bytes, bytearray)) or len(payload) < 18 + 32:
        raise RuntimeError("esdk-v3 载荷太短")
    payload = bytes(payload)
    n = payload[11]
    hl = 12 + n
    if hl + 2 > len(payload) - 32:
        raise RuntimeError("esdk-v3 头部长度不合法")
    klen = int.from_bytes(payload[hl:hl + 2], "big")
    off = hl + 2
    if off + klen > len(payload) - 32:
        raise RuntimeError("esdk-v3 密钥区长度不合法")
    keys = []
    while off < hl + 2 + klen:
        if off + 2 > hl + 2 + klen:
            raise RuntimeError("esdk-v3 TLV 头不完整")
        kl = int.from_bytes(payload[off:off + 2], "big")
        off += 2
        if off + kl > hl + 2 + klen:
            raise RuntimeError("esdk-v3 TLV 越界")
        keys.append(payload[off:off + kl])
        off += kl
    header = payload[:hl]
    ct = payload[hl + 2 + klen:-32]
    tag = payload[-32:]
    return header, keys, ct, tag


def _esdk_secrets():
    """esdk-v3 完整性密钥候选 (实测: 两类响应用**不同的密钥**)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    out = []
    ms = _master_secret()
    if ms:
        out.append(("masterSecret", ms.encode("utf-8")))
    ds = (ESDK_DEVICE_SECRET or _esdk_device_secret() or "").strip()
    if ds:
        out.append(("deviceSecret", ds.encode("utf-8")))
    return out


def _esdk_tag_ok(payload):
    """校验 esdk-v3 tag, 返回 (是否命中, 密钥名)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    import hmac as _hmac
    tag = payload[-32:]
    for name, sec in _esdk_secrets():
        calc = _hmac.new(sec, ESDK_INTEGRITY_DOMAIN + payload[:-32],
                         hashlib.sha256).digest()
        if _hmac.compare_digest(calc, tag):
            return True, name
    return False, ""


def _esdk_plain(data, compressed=False):
    """把解出来的载荷还原成 JSON 文本。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not data:
        return data
    cands = [data]
    if compressed or data[:2] == bytes([0x1f, 0x8b]):
        import zlib as _zl
        import gzip as _gz
        for fn in (lambda b: _zl.decompress(b, -15),
                   lambda b: _zl.decompress(b),
                   lambda b: _gz.decompress(b)):
            try:
                out = fn(data)
            except Exception:
                continue
            if out:
                cands.append(out)
    for c in cands:
        if c[:1] in (b"{", b"["):
            try:
                json.loads(c.decode("utf-8"))
                return c
            except Exception:
                continue
    return cands[0]


def _esdk_device_secret(device_id=None):
    """派生设备绑定 secret: hex(HMAC-SHA256(masterSecret_ascii, "device:"+deviceId))。 (完整版见《动漫共和国_源码注释存档.md》)"""
    import hmac as _hmac
    ms = _master_secret().encode("utf-8")
    if not ms:
        return ""
    did = device_id or _device_id()
    return _hmac.new(ms, ("device:" + did).encode("utf-8"),
                      hashlib.sha256).hexdigest()


def _esdk_encrypt(plaintext, algos=None, secret=None):
    """按 esdk-v3 信封加密请求体 (纯 Python, 与 native 格式一致)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    import hmac as _hmac
    import os as _os
    sec = secret
    if not sec:
        sec = _master_secret().encode("utf-8")
    if not sec:
        raise RuntimeError("没有 masterSecret, 无法做 esdk-v3 请求加密")
    chain = list(algos or ESDK_REQUEST_CHAIN)
    fns = []
    keys = []
    for a in chain:
        fn = _ESDK_CIPHERS.get(a)
        if fn is None:
            raise RuntimeError("没有 algoId %s 的实现" % a)
        keys.append(_os.urandom(ESDK_ALGO_KEYLEN[a]))
        fns.append(fn)
    # 加密: 节点 0 -> 节点 n-1 (与密钥区 TLV 顺序一致)
    data = bytes(plaintext)
    for i in range(len(chain)):
        data = fns[i](keys[i], data, True)
    n = len(chain)
    header = bytearray(b"\x03\x00\x00\x00\x00\x00\x00\x07")
    header.append(0x9E)
    header.append(_os.urandom(1)[0])
    header.append(n + 1)
    header.append(n)
    mask = _hmac.new(sec, bytes(header[2:10]) + ESDK_WIRE_MASK_DOMAIN,
                     hashlib.sha256).digest()
    for i in range(n):
        header.append(ESDK_FINGERPRINT[chain[i]] ^ mask[i])
    keyarea = bytearray()
    for k in keys:
        keyarea += len(k).to_bytes(2, "big")
        keyarea += k
    payload = bytes(header) + len(keyarea).to_bytes(2, "big") + bytes(keyarea) + data
    tag = _hmac.new(sec, ESDK_INTEGRITY_DOMAIN + payload, hashlib.sha256).digest()
    return payload + tag

# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
_ESDK_ALGO_BY_KEYLEN = {8: (ESDK_ALGO_XOR,),
                        16: (ESDK_ALGO_RC4, ESDK_ALGO_TEA, ESDK_ALGO_BLOWFISH),
                        0: (ESDK_ALGO_BASE64,),
                        44: (ESDK_ALGO_CHACHA20,)}
_ESDK_CHAIN_CACHE = {}          # key 长度组合 -> 已验证的算法组合 (省重复爆破)


def _esdk_apply_chain(combo, keys, data, forward=False):
    """按 combo/keys 跑一遍链。forward=True = 按 TLV 顺序(加密方向)。"""
    order = range(len(combo)) if forward else range(len(combo) - 1, -1, -1)
    for i in order:
        fn = _ESDK_CIPHERS.get(combo[i])
        if fn is None:
            raise RuntimeError("没有 algoId %s 的实现" % combo[i])
        data = fn(keys[i], data, False)
    return data


def _esdk_ecsm_chunks(ct):
    """拆 ECSM 分块流 -> [密文块...]; 不是 ECSM 返回 None。"""
    if ct[:4] != b"ECSM":
        return None
    try:
        count = int.from_bytes(ct[8:12], "big")
    except Exception:
        return None
    if count <= 0 or count > 100000:
        return None
    chunks = []
    pos = 12
    for _ in range(count):
        if pos + 4 > len(ct):
            return None
        ln = int.from_bytes(ct[pos:pos + 4], "big")
        pos += 4
        if pos + ln > len(ct):
            return None
        chunks.append(ct[pos:pos + ln])
        pos += ln
    return chunks


def _bf_probe(key, data):
    """Blowfish 解密探针: 不做 padding 校验, 只能用于短前缀快速试链。"""
    p, S = _bf_expand_key(key)
    out = bytearray()
    for off in range(0, len(data) - 7, 8):
        out += _bf_decrypt_block(p, S, data[off:off + 8])
    return bytes(out)


def _tea_probe(key, data):
    """TEA 解密探针: 不做 padding 校验, 只能用于短前缀快速试链。"""
    k = struct.unpack('>4I', key)
    out = bytearray()
    for off in range(0, len(data) - 7, 8):
        v0, v1 = struct.unpack('>2I', data[off:off + 8])
        s = (32 * TEA_DELTA) & _M32
        for _ in range(32):
            v1 = (v1 - _teaf(v0, s, k[2], k[3])) & _M32
            v0 = (v0 - _teaf(v1, s, k[0], k[1])) & _M32
            s = (s - TEA_DELTA) & _M32
        out += struct.pack('>2I', v0, v1)
    return bytes(out)


def _esdk_probe_chain(combo, keys, data, forward=False):
    """只用短前缀试一条链 (不做 padding 校验) —— 比整块试链快 ~1000 倍。"""
    order = range(len(combo)) if forward else range(len(combo) - 1, -1, -1)
    for i in order:
        a = combo[i]
        k = keys[i]
        if a == ESDK_ALGO_BLOWFISH:
            data = _bf_probe(k, data)
        elif a == ESDK_ALGO_TEA:
            data = _tea_probe(k, data)
        else:
            fn = _ESDK_CIPHERS.get(a)
            if fn is None:
                raise RuntimeError("没有 algoId %s 的实现" % a)
            data = fn(k, data, False)
    return data


def _esdk_decrypt_ecsm(ct, keys, compressed=False):
    """解 ECSM 分块流 -> 明文 bytes; 失败返回 None。"""
    chunks = _esdk_ecsm_chunks(ct)
    if not chunks:
        return None
    lens = tuple(len(k) for k in keys)
    cands = [_ESDK_ALGO_BY_KEYLEN.get(n, ()) for n in lens]
    if not all(cands):
        return None
    cached = _ESDK_CHAIN_CACHE.get(lens)
    combos = [cached] if cached else list(_iter_combos(cands))
    probe = chunks[0][:64]
    for combo in combos:
        for fwd in (False, True):
            # 先用 64 字节探针快速试链 (整块试链每条要 0.5~1 秒, 9 条就 8 秒)
            try:
                head0 = _esdk_probe_chain(combo, keys, probe, fwd)
            except Exception:
                continue
            if head0[:1] != b"{":
                continue
            try:
                head = _esdk_apply_chain(combo, keys, chunks[0], fwd)
            except Exception:
                continue
            if not (head[:1] in (b"{", b"[") or head[:2] == bytes([0x1f, 0x8b])):
                continue
            try:
                outs = [head]
                for c in chunks[1:]:
                    outs.append(_esdk_apply_chain(combo, keys, c, fwd))
            except Exception:
                continue
            plain = b"".join(outs)
            if compressed or plain[:2] == bytes([0x1f, 0x8b]):
                plain = _esdk_plain(plain, True)
            if plain[:1] not in (b"{", b"["):
                continue
            try:
                json.loads(plain.decode("utf-8"))
            except Exception:
                continue
            _ESDK_CHAIN_CACHE[lens] = combo
            return plain
    return None


def _esdk_decrypt(payload, secret=None):
    """解 esdk-v3 信封 -> 明文 bytes; 失败返回 None。 (完整版见《动漫共和国_源码注释存档.md》)"""
    try:
        header, keys, ct, tag = _esdk_parse(payload)
    except Exception as e:
        _log("esdk-v3 信封解析失败: %s" % e)
        return None
    # [新增 2026-12-20] 大响应走 ECSM 分块流 (整集弹幕 780KB 就是这个形态)
    if ct[:4] == b"ECSM":
        plain = _esdk_decrypt_ecsm(ct, keys, header[1] == 0x02)
        if plain is None:
            _log("esdk-v3: ECSM 分块流解不开 (候选链都失败)")
        return plain
    ok, kname = _esdk_tag_ok(payload)
    if not ok:
        _log("esdk-v3 tag 未命中 (masterSecret/deviceSecret 都不匹配), 仍尝试解密")
    if not keys or not _ESDK_CIPHERS_AVAILABLE:
        return None
    combos = []
    # 1) wire mask 直接定链 (mask = HMAC(密钥, header[2:10] + "wire-code-mask"))
    import hmac as _hmac
    mask_secrets = _esdk_secrets()
    if ok:
        pick = dict(_esdk_secrets())
        mask_secrets = [(kname, pick[kname])] if kname in pick else mask_secrets
    for sname, sec in mask_secrets:
        mask = _hmac.new(sec, header[2:10] + ESDK_WIRE_MASK_DOMAIN,
                         hashlib.sha256).digest()
        chain = []
        good = True
        for i in range(len(keys)):
            fp = header[12 + i] ^ mask[i]
            algo = None
            for a, f in ESDK_FINGERPRINT.items():
                if f == fp:
                    algo = a
                    break
            if algo is None or ESDK_ALGO_KEYLEN.get(algo) != len(keys[i]):
                good = False
                break
            chain.append(algo)
        if good and len(chain) == len(keys):
            combos.append((sname, tuple(chain)))
    # 2) 兜底: 按 keyLen 枚举候选算法
    cand_lists = []
    for k in keys:
        cl = [a for a, kl in ESDK_ALGO_KEYLEN.items() if kl == len(k)]
        if not cl:
            _log("esdk-v3: 密钥长度 %d 没有对应算法" % len(k))
            return None
        cand_lists.append(cl)
    for combo in _iter_combos(cand_lists):
        combos.append(("byKeyLen", tuple(combo)))
    seen = set()
    for sname, combo in combos:
        if combo in seen:
            continue
        seen.add(combo)
        data = ct
        good = True
        for key, algo in zip(reversed(keys), reversed(combo)):
            fn = _ESDK_CIPHERS.get(algo)
            if fn is None:
                good = False
                break
            try:
                data = fn(key, data, False)
            except Exception:
                good = False
                break
        if not good or not data:
            continue
        plain = _esdk_plain(data, header[1] == 0x02)
        if plain[:1] not in (b'{', b'['):
            continue
        try:
            json.loads(plain.decode("utf-8"))
        except Exception:
            continue
        return plain
    _log("esdk-v3: 所有候选链都解不出合法 JSON")
    return None


def _iter_combos(lists):
    """候选算法组合的笛卡尔积 (链很短, 最多 2^4 种)。"""
    if not lists:
        yield ()
        return
    head, rest = lists[0], lists[1:]
    for h in head:
        for r in _iter_combos(rest):
            yield (h,) + r


# esdk-v3 解密链 (按**加密**顺序; 解密时逆序执行)
_ESDK_DECRYPT_PLAN = (ESDK_ALGO_RC4, ESDK_ALGO_BLOWFISH,
                      ESDK_ALGO_XOR, ESDK_ALGO_BLOWFISH)
# 算法实现表: 纯 Python 移植完成 (2026-12-19, 与 native 逐字节一致)
#   key, data, encrypt(bool) -> bytes
#
# ---------------------------------------------------------------------------
# 六个 magic 算法 (原生实现均为 **自定义变体**, 与标准算法输出不同)
# ---------------------------------------------------------------------------
import struct as _esdk_struct
struct = _esdk_struct  # 算法实现里用到 struct.unpack/pack

# (长注释块已移入《动漫共和国_源码注释存档.md》: algoId 1 MagicXOR      8 字节 key / 链式异或 + 滚动字节状态, 输出再左旋 3 位:)

# ---------------------------------------------------------------------
# constants copied out of the .rodata section of libmagic_cipher.so
# ---------------------------------------------------------------------

# RC4 initial S box (256 bytes).  The native code copies sixteen 16 byte
# chunks from 0x307b0..0x308cf into the stack frame in this order.
_RC4_S_INIT = bytes.fromhex(
    "0d0e0f101112131415161718191a1b1c1d1e1f202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f404142434445464748494a4b4c"
    "4d4e4f505152535455565758595a5b5c5d5e5f606162636465666768696a6b6c6d6e6f707172737475767778797a7b7c7d7e7f808182838485868788898a8b8c"
    "8d8e8f909192939495969798999a9b9c9d9e9fa0a1a2a3a4a5a6a7a8a9aaabacadaeafb0b1b2b3b4b5b6b7b8b9babbbcbdbebfc0c1c2c3c4c5c6c7c8c9cacbcc"
    "cdcecfd0d1d2d3d4d5d6d7d8d9dadbdcdddedfe0e1e2e3e4e5e6e7e8e9eaebecedeeeff0f1f2f3f4f5f6f7f8f9fafbfcfdfeff000102030405060708090a0b0c"
)

# Blowfish initial P array: 18 little endian 32 bit words at 0x13bb4.
_BF_P_INIT = bytes.fromhex(
    "ac19a4fe3028d6e6a23d25a28ce5fcce76a6c04958b26248"
    "2d488a6e4d45ad586cba6423d5eda4d226b32284a7701c87"
    "45162120c106455b238dc7a94a2ba8f46a14c434ce9432d9"
)

# Blowfish initial S boxes: 4 * 256 little endian 32 bit words at 0x13bfc.
_BF_S_INIT = bytes.fromhex(
    "44a0030e04734b4a0c35da10fb03bdd2649e154eeb77db380a8d1692441b0400e9fcddf14fa94a07ffe0dbc3ed870a676c332bb6742a51e0bbec389b47668af7"
    "2f6d2c3b6f8d350accf631f4d167c953d4a14eaddb8639b0700d49e9eeecdd7b0d0a261e72f6277a385b115b1005f034c649e07e810256e4ac5ea2498fae3646"
    "f7d9f7cf01fefc1f77bdd1948d8527fb2c920cc5ade76da9b710e2c91dae425296e50284b37e5c0f11b2a070287db0f106212a13898d51fe0d8e4d93770ca81b"
    "f549026fdc1d81bda137470fd4f466901e581a130b0c3012da1181aab14b009e4d23583b75c91c7f19dd5897d506e46fd983c774be30a3d0d14e4c25d95efc8f"
    "f753b954cc2a4788bcfd6d5ac853f0d7462564a0fd6e50c1dcc785825989be0ceddd3be72f68258555964de969661a8f4af93f371ce0bcdc9ef90f753409a0d5"
    "5a87f4068f35932a3ed5545628e05ba0ad1b71a64f2ca63234d16516205f6a044d7712d6328f7251515eacecef9a857ef6e398ada25ea4eeb6c7ff764bfeca92"
    "659eedf71616ae2ef0543e70f5e70b8a40e25563d4ce9317d9d7e4bb9bbacc57a54b136cd645a31fde4ad1f97cd240e357b41f657d7c8f53df5826a3f7edeaf6"
    "c798bd6d89a81e7b158a2af8a0dc28132dbc902b469cd6dddd8da27bdaf9500021c29153383dd6d465bc1d3e5b9c1168094dde2de1250c567d484e1852ff55d9"
    "ac73d3c0a0c00f33ccbef20e668eb342637f92dab2f765b03d0faadd4c9bd198d85dbd0f1c1861dfe9c3e8c3b1dc928475ebc0e55ec09e2d81efa66e7173129e"
    "dca3ba7ecbfd9f406b2a562b95773064f7fc760aefa3ca5c797e6ad7fd1fd24efa8688acfcc16a9e4874d248d606169cbe98f52b8f60fb33caa961ef3284171a"
    "e640a5776fdc34826a4a49534263bb2c013afb851561be6a0c390ff0f52126c3a0d98652bcb08b2b0b9dc4caa5f44ce1453e28be0a0fcab4911b65b6b197677b"
    "8afa47bb4b29c2a995da2fb724601b90f447493e37eec90f3411687bbf0bb92169d55f39144ed6849fc1dbc9325b075bb3c49911586699e322fc8d2a8bcd1948"
    "167c3878da77b9c1b64a36c25b9db508cf73680a9e308ad95ed74c1cee5427eb890927769d7419e03ff70f03cebb5d5fc4f756b0a34fc249eb353371d89877be"
    "57818532682d4517a3979e75de48fd79518e6c86f64d10a0ac54ece348d48c225a818e2ee779671d26b07d9923f848475524d17a8deeedcb0c239c98f761c929"
    "3fe462ae32d09acee38df146ca2ec4c189622b9bc3ed21f6781877b949a53b590658e1df9f56ef7999207e343ce8eea8ec53d91bff1c009c170f2e31c28fd28f"
    "395f73bbeb30d9ab442ed6fb0084a991fe212337ea64f36c8b1ed65b31b9b01a4d6c9964c1b2b9c55e979640dc85e8320402b569e3aef05506ddab4675e2f77c"
    "7a13178d9281b1bc9f7bf4bae18bd82b908d837b9921dffe74cef5bde92e62188732d9390e52f33ac46dd9d3fcc80a4abf25619f61194ab81eb22cee41b1c324"
    "71435915b9d8fc0c5cb37e93db6014494a29dceb68aed1945ec1561c0b6c098912a77b3daff2770b8e494be262500a1f35678fab9cc0113d7e4e2ba059c9c96c"
    "a9028068ef6b0abc4e97651abf99f05a75ecba68932a4d01bf6c7ae7e84bf16aaa36925392c92a478f94e0d0cd4ba1257ea8c772ddcf69a39d140c7c51ecb1d1"
    "f7f20728b3453d782bcdd56c75e81f1fd182410b03d3f80a220fbff5f678602b132471fc6447129aa01c4ea994c23dca191ec8cda339d293e3f3b9fad56edfc0"
    "0c64195873bd6a29def408f0c359e2edea44b38f886b298134e324b9863014565d54b499ed950ae4d916efd5e538a323eeda8b777ad82ea04225d5f6924ffa26"
    "26e908625573e2e86f3503464c9f93ea3ad3f212437c057029cab543226c32844940e9d07471df17186ae550e327f143254753d2f10059801fe5b144e7340a58"
    "03ae7cd8e1c368ca73d665382b8e262a37387c0c63125855aff9f70b83c3d5ea3956906cf767f7681c8cc09a34b76b603a6027e48c349e902af3e4dea0c51be1"
    "14e6a8e9ecb1372e5dcb22b9cc16073c8d8e79d228bd1506a60be082e0e13ffdcfe588f88d0bd5097b0d0135a2027d1e67c111c428116a7cab30a15828e56fd1"
    "d944736b6c69774b33dce1a44db2bd3409a9558b4dd0cd12d3945b67cbc702ab35ee1741898bdbd55e93c702510a89dbbfff575f162cf12101448557debcc630"
    "dec2e9da944582647bf343699676406f0cbe921382055094ea31d53e549d27f30b59033d20487362e164ce521fc578d3850289271d1a34d8bff608723f1718d2"
    "4ab2ac3585f20be720e0341163a8b058bb4346827f6e6836e746d65875b7f493582c667f068a05aa32284d143b1c65cfc4e013fbf14250e09d24c710317ae77a"
    "f9def082511962c455464813b28a3e7924abf33173100c049c9967e6a13ee808f8d850e99d9ba7a25bf84217a807d8810f544d9cd65f372f3f407e6afa312946"
    "093f7c9242511cd7492458764bc24248d4797fbbc3595ffbe5a4aba64bda8a3d1ede33c846fd2f37ed2ec5ce41bc6efb9b8217f6aeb3503ea1d746e9d3cf2597"
    "eda987353850354b3056eb830f73f747447085e54fc1e54e38ff1732f4cb3063f07f69c31e50775b0b5cffe4169963f91804ab6479d8a2ac7c7fe7ddfffcf4f5"
    "61449f6ca79f314fa7d49cd49530b6e39bb599b13976505f9105a030e552f049ec7a845814ee35c9fdfe33575eb50abc4000c115ed42c7933a11daae09d37c75"
    "2c2ba83330b19447eb344718283386675cc6ea652801af84fb5fe77356522b8eb120dcaf07dee7b67de0feb1889e15f4b74885aaa66bb356f1af9497b655c7d9"
    "886194a8692698f28edf1ddbf2ee6de98d850f46aa86a29a2fd15b90753c9d14e9816c1d50604bbec6489576e89b1fd8813b3d09622284701febb34c83fcd62e"
    "5f215400ed34350d745ef7bf0c88d1f42647f2683a59f21017fa717d6d0b5e13f3005f5e1637d6dbcbacb0d9f8c7eea7b2302de8054f0f89201a013577e629c7"
    "e34b56358293a3c0122ac46158cfe2d45d27f28413b311dceb896d690ff6238ece82e90db8b4abd2eec7202f787920fafb65d2caa57d7df2a6286b3dbd9b2b2f"
    "91e7116c63e93f45a4993c853648a121b3e3737895e781c86e26d55fb9fffc3e844e315e31c08973dbff399c34b2da006b990cc9e7936c399aa544ce0d8bd1ef"
    "303a3bee2e0250403df1bfc550093b6cd09da48f3b6e31f1219f38f90e7e334e02feb4be7729e0f6e664ef2220d2312b8cfa83bcc6376cccd461a87a8631df9c"
    "6154dc8f820adaa1cc6fcd710c3d935e109f8f4656ff17b35d59ce535b96473d2ea130dda36ad5b9ae9c4f3ffda3b67f2f644b1858ef4fac496d617986c5d804"
    "96c24571321ee37250779fbbd3d3189438176f23456009a58897097013c7933572157d8b4921c59462f9e97e859d100758524224e0338c6d3967e3774e52de7f"
    "56c23f62d0a4aeccb22b321e4878b4e5071560daa845c5f552ff35d1bc031e2af5b9fd6471b1a1c7076de79de3d5a019b5b9c144e7bec92d1be3d4d622cddcae"
    "a1c318018ca37a7e79375f298a5d2f7e79fe74e5449f5b9c466b58583df1e20693609c0ce1972969b58885fb812e2b482b90ce1c754f5f579f1d1298a07aa3c7"
    "0503f18e7a7cba7a415ededb5234fcb759beed46e4bad635ff1bceb021b8b3a241911f2a4fcb70d85f92bf4538178f770f3b2cac914ea484f08aedb1f8973eac"
    "abe70db99bc057355d99723cc218a80993e59030e8851896db8e0ea1d70f112683054d7860ef50268aae8df12b5e0e8a3ca535b024fc989c5123d4ad197efd78"
    "ce4cabfc8987018caed26787cefba5b7b3d4568bef14ac989fcdd23a34bee82ea74667e5a98a126cf5248b28280ce6c1de7a09be7aa813723c411b7303c3b408"
    "489095a9ea332ff347016e4e95289e768759d290fe82d8ed0fcbd85b41e57a5277848b28d72322e31a6ee885b2ac627c258467d5eeac733fcd4d222607d93bd8"
    "84da47c11ec9a68ae22d45ea76e0e8a1925e1926b20722379d53b0fb07673dfa83176112849a5106a199419ff67ba3fc22e27a5119cb650e01b3a6174e4b1aaa"
    "739035caba687a449edee88d94d57d5ec26a5df8827f2fc39b5cb7e7115dd54110e49142da435287d02c0ae08147c0ca755902279af351d3eb4bb54a5823a25c"
    "cafa9436cd6ef5973c1762b39ed113df84d4804015340489369622ae8b8c28dde2145be834ef56a1eaf44b65bb972983ed1506f00baa22051fc7dead20527f26"
    "78afb1f79775f18673145074ed6e429e3e9444d268fff9551e23d5479c396ec61203b7b9bcbda07aacd23498c21e277092addfa84864ea6058031bd27caadc52"
    "017f89831e3cc45f8e86b382822767192add37f9c19677c169925bbc99a6bbc98a8a7399894348e782bb52197a0d2f884102b9bba337cb33eeef9db83567ecc4"
    "5e7490f0166c8ac249d2ea1544d25fcaabb85bce841e3f8528ae19fca10399f30a8077f333f86e61e4f2333b8fa4078a9c17b1f19d666059dde78647779b8667"
    "df136fde86e3f4aa61dca03a64b830e84f1df374097cde685b879efe460bfc97f66f8babf43267a7dcacf41943ecf1a905680ec608896e639ddf461ce60cceeb"
    "ef6bc6fd757503b32d1804072dfc6720f935c3172cfcea31df8cbd21757eb63f5956ecb81d6faf926da8781cc85313b834cfda9c82a83afaaa233fc9d404b889"
    "f8bbaa9b756811ea2f86f9d13b13e3fc3a6e2ed95cbc7aeb6c27e20b6f0bd25dcf30ed1361954bff54afc829eb66a48c0481228192d72f033c1a64494e75bf07"
    "19b3905901d0d04a6496b2cd5cfd50eda65e725d856d8504402e7acbe58ba78d6ae83a78f30e0ab19f33e0036dc2b0de5ebd00384d1678069aa013d1bbb0ba8e"
    "3f9ed511f375c4040e7ff7bb9ba07ba73b82ea2896d8c53f51cc122e9b3e85adc2b90b41005fc86dab71cfb39760792a215e2244d7a06dc43afd55dae36963e0"
    "3ebee83ba459a57c903e9f272818ed86dba201e7c681dac19091b660fd35c8244fcd4871854ede353ffd42ed8515af10c0a50abd52cecdc038ab7bff12d6dcfe"
    "d5121a27cd90ee6d018c9a9d4abaa0348e3028899c0d34db3b18bcc7598fc954a138f5a0347deab5765a6733cfa64dc92568fddb0f8488174bbe3e18ab812bf0"
    "14380ef1e4f7f97e3dd69c682ba3916bda9f25398da112006aebea8b5d70824a0e4ebe861ba80e00340414fc4e6d4bbdb2efbd17516001a3239e9eab1674f613"
    "4d0b21951a1d11ffe85feb1f986c654f0695ad79bcaf46740bf24a1a25cff7714c81f03d9c6f32c94417426aaff5e0c31d5f670a5c8ae7f40b31a3f455d15086"
    "fb41664342231135b41528b6e50ae493320efe0c62ce4e9772d88183d92363a72b26e097c4d22780dd417ecc3085b20cb4408452096eee9c1a6e2f535127c45c"
    "ef74ec36a65bb862b64a362fd48fe720bee5b37c2e65b213de6418ebdfb06154cef04f5cf2918c5d79269f01822ffa49dabdccf8d0b4082e1792e310a7929591"
    "7442b323b8b629666b7b64bfebd69a75c4b0b6b465f3748d7ecf24e2d341c83c90f218d0e2aa2815d5a4dae1619999fe0da8941e242600a9f7872c3fe07590f2"
    "e2909c0eef83793350dfbab3aa9c7ba117dbcdf2ac9c3237d71c57b6a6b5ba2431a548a4f2486095f908cb5a552f93079f61f4a234500b99d90a6aa535fe6180"
)

_M32 = 0xFFFFFFFF


def _rol8(v, n):
    return ((v << n) | (v >> (8 - n))) & 0xFF


def _ror8(v, n):
    return ((v >> n) | (v << (8 - n))) & 0xFF


# ---------------------------------------------------------------------
# algoId 1 - MagicXOR
# ---------------------------------------------------------------------
def magic_xor(key, data, encrypt=True):
    """Chained XOR with a rolling state byte (native: magic_cipher_process). (完整版见《动漫共和国_源码注释存档.md》)"""
    if len(key) != 8:
        raise ValueError('MagicXOR needs an 8 byte key, got %d' % len(key))
    state = 0x5A
    out = bytearray(len(data))
    if encrypt:
        for i, c in enumerate(data):
            v = (c ^ ((state + i) & 0xFF) ^ key[i & 7]) & 0xFF
            v = _rol8(v, 3)
            out[i] = v
            state = v
    else:
        for i, c in enumerate(data):
            out[i] = (key[i & 7] ^ ((state + i) & 0xFF) ^ _ror8(c, 3)) & 0xFF
            state = c
    return bytes(out)


# ---------------------------------------------------------------------
# algoId 2 - MagicRC4
# ---------------------------------------------------------------------
def magic_rc4(key, data, encrypt=True):
    """Modified RC4 (native helper at 0x26df4). (完整版见《动漫共和国_源码注释存档.md》)"""
    if len(key) != 16:
        raise ValueError('MagicRC4 needs a 16 byte key, got %d' % len(key))
    s = bytearray(_RC4_S_INIT)
    j = 0
    for i in range(256):
        j = (s[i] + (i ^ 0xAA) + j + key[i & 15]) & 0xFF
        s[i], s[j] = s[j], s[i]
    j1, j2 = 0x11, 0x22
    out = bytearray(len(data))
    for i, c in enumerate(data):
        i2 = (j1 + j2 + 1) & 0xFF
        j2p = (s[i2] + j2) & 0xFF
        s[i2], s[j2p] = s[j2p], s[i2]
        j1, j2 = i2, j2p
        kidx = ((s[i2] + s[j2p]) ^ key[i & 15]) & 0xFF
        out[i] = s[kidx] ^ c
    return bytes(out)


# ---------------------------------------------------------------------
# algoId 6 - MagicBlowfish
# ---------------------------------------------------------------------
def _bf_f(S, x):
    s1, s2, s3, s4 = S
    a = (x >> 24) & 0xFF
    b = (x >> 16) & 0xFF
    c = (x >> 8) & 0xFF
    d = x & 0xFF
    t = ((s2[b] + s1[a]) & _M32) ^ s3[c]
    return (t + s4[d]) & _M32


def _bf_round16(p, S, a, b):
    '''One 16 round Blowfish pass in the native (swapped half) convention.'''
    for j in range(16):
        t = (p[j] ^ b) & _M32
        f = _bf_f(S, t)
        b = (f ^ a) & _M32
        a = t
    return a, b


_BF_KEY_CACHE = {}


def _bf_expand_key(key):
    """Blowfish key schedule (native helper at 0x39cb8). (完整版见《动漫共和国_源码注释存档.md》)"""
    ck = _BF_KEY_CACHE.get(key)
    if ck is not None:
        return ck
    p = list(struct.unpack('<18I', _BF_P_INIT))
    flat = struct.unpack('<1024I', _BF_S_INIT)
    S = [list(flat[0:256]), list(flat[256:512]),
         list(flat[512:768]), list(flat[768:1024])]
    kl = len(key)
    # phase 1: XOR the key stream into P.  The native uses the standard
    # big endian key word rotated right by 8 bits.
    j = 0
    for i in range(18):
        a = (j + 1) % kl
        b = (a + 1) % kl
        c = (b + 1) % kl
        kw = (key[j] << 24) | (key[a] << 16) | (key[b] << 8) | key[c]
        p[i] = (p[i] ^ kw) & _M32
        j = (c + 1) % kl
    # phase 2: expand P by encrypting zero blocks
    a = 0
    b = 0
    for i in range(0, 18, 2):
        a, b = _bf_round16(p, S, a, b)
        a2 = (p[16] ^ b) & _M32
        b2 = (p[17] ^ a) & _M32
        p[i] = b2
        p[i + 1] = a2
        a, b = a2, b2
    # phase 3: expand the four S boxes the same way
    for box in range(4):
        sb = S[box]
        for idx in range(0, 256, 2):
            a, b = _bf_round16(p, S, a, b)
            a2 = (p[16] ^ b) & _M32
            b2 = (p[17] ^ a) & _M32
            sb[idx] = b2
            sb[idx + 1] = a2
            a, b = a2, b2
    if len(_BF_KEY_CACHE) > 32:
        _BF_KEY_CACHE.clear()
    _BF_KEY_CACHE[key] = (p, S)
    return p, S


def _bf_encrypt_block(p, S, block):
    L, R = struct.unpack('>II', block[0:8])
    for i in range(16):
        t = (p[i] ^ L) & _M32
        f = _bf_f(S, t)
        L = (f ^ R) & _M32
        R = t
    return struct.pack('>II', (R ^ p[17]) & _M32, (L ^ p[16]) & _M32)


def _bf_decrypt_bulk(p, S, data):
    """批量解密 (与 _bf_decrypt_block 逐块等价)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    import array
    import sys
    n = len(data)
    nb = n // 8
    if nb == 0:
        return b""
    a = array.array('I')
    if a.itemsize != 4:
        return b"".join(_bf_decrypt_block(p, S, bytes(data[off:off + 8]))
                        for off in range(0, n - n % 8, 8))
    a.frombytes(bytes(data[:nb * 8]))
    swap = (sys.byteorder == 'little')
    if swap:
        a.byteswap()
    S0, S1, S2, S3 = S
    M = _M32
    pr = (p[17], p[16], p[15], p[14], p[13], p[12], p[11], p[10],
          p[9], p[8], p[7], p[6], p[5], p[4], p[3], p[2])
    p0 = p[0]
    p1 = p[1]
    for i in range(0, nb * 2, 2):
        L = a[i]
        R = a[i + 1]
        for pk in pr:
            t = (pk ^ L) & M
            f = ((((S1[(t >> 16) & 255] + S0[(t >> 24) & 255]) & M)
                 ^ S2[(t >> 8) & 255]) + S3[t & 255]) & M
            L = (f ^ R) & M
            R = t
        a[i] = (p0 ^ R) & M
        a[i + 1] = (p1 ^ L) & M
    if swap:
        a.byteswap()
    return a.tobytes()


def _bf_decrypt_block(p, S, block):
    L, R = struct.unpack('>II', block[0:8])
    for i in range(17, 1, -1):
        t = (p[i] ^ L) & _M32
        f = _bf_f(S, t)
        L = (f ^ R) & _M32
        R = t
    return struct.pack('>II', (p[0] ^ R) & _M32, (p[1] ^ L) & _M32)


class MagicCipherError(ValueError):
    '''Raised where the native library returns a non zero error code.'''


def magic_blowfish(key, data, encrypt=True):
    """Blowfish-ECB with PKCS#7 style padding (native algoId 6). (完整版见《动漫共和国_源码注释存档.md》)"""
    if len(key) != 16:
        raise MagicCipherError('MagicBlowfish needs a 16 byte key, got %d'
                              % len(key))
    p, S = _bf_expand_key(key)
    if encrypt:
        pad = 8 - (len(data) & 7)
        buf = bytes(data) + bytes([pad]) * pad
        out = bytearray()
        for off in range(0, len(buf), 8):
            out += _bf_encrypt_block(p, S, buf[off:off + 8])
        return bytes(out)
    n = len(data)
    if n == 0:
        raise MagicCipherError('MagicBlowfish decrypt of an empty buffer')
    body = bytes(data[:n - n % 8])
    tail = bytes(data[n - n % 8:]) if (n % 8) else b''
    out = bytearray(_bf_decrypt_bulk(p, S, body))
    if tail:
        blk = tail
        if len(blk) < 8:
            # the native reads past the end of the input buffer here
            blk = blk + b'\x00' * (8 - len(blk))
        out += _bf_decrypt_block(p, S, blk)
    pad = out[-1]
    if pad < 1 or pad > 8:
        # native: cmn w8, #8 / b.hs accepts exactly 1..8
        raise MagicCipherError('MagicBlowfish: invalid padding byte 0x%02x' % pad)
    newlen = n - pad
    if newlen < 0:
        # native underflows here and reports an absurd output length
        raise MagicCipherError('MagicBlowfish: padding %d exceeds input' % pad)
    for k in range(pad):
        if out[newlen + k] != pad:
            raise MagicCipherError('MagicBlowfish: invalid padding')
    return bytes(out[:newlen])

# =====================================================================
# algoId 5 - MagicChaCha20 (本轮新增, 由 native 反汇编还原)
# =====================================================================
def _ror(v, n): return ((v >> n) | (v << (32 - n))) & _M32
CC = (0x754f5220, 0x61684341, 0x48432063, 0x6967416d)
OUT_PERM = (3, 2, 1, 0, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)
def _round(w):
    w[3] = (w[3] + w[4]) & _M32; w[2] = (w[2] + w[5]) & _M32
    w[1] = (w[1] + w[6]) & _M32; w[0] = (w[0] + w[7]) & _M32
    w[12] ^= w[3]; w[13] ^= w[2]; w[14] ^= w[1]; w[15] ^= w[0]
    for i in (12, 13, 14, 15): w[i] = _ror(w[i], 17)
    w[8] = (w[8] + w[12]) & _M32; w[9] = (w[9] + w[13]) & _M32
    w[10] = (w[10] + w[14]) & _M32; w[11] = (w[11] + w[15]) & _M32
    w[4] ^= w[8]; w[5] ^= w[9]; w[6] ^= w[10]; w[7] ^= w[11]
    for i in (4, 5, 6, 7): w[i] = _ror(w[i], 21)
    w[3] = (w[3] + w[4]) & _M32; w[2] = (w[2] + w[5]) & _M32
    w[1] = (w[1] + w[6]) & _M32; w[0] = (w[0] + w[7]) & _M32
    w[12] ^= w[3]; w[13] ^= w[2]; w[14] ^= w[1]; w[15] ^= w[0]
    for i in (12, 13, 14, 15): w[i] = _ror(w[i], 23)
    w[8] = (w[8] + w[12]) & _M32; w[9] = (w[9] + w[13]) & _M32
    w[10] = (w[10] + w[14]) & _M32; w[11] = (w[11] + w[15]) & _M32
    w[5] ^= w[9]; w[6] ^= w[10]; w[7] ^= w[11]; w[4] ^= w[8]
    for i in (5, 6, 7, 4): w[i] = _ror(w[i], 26)
    w[3] = (w[3] + w[5]) & _M32; w[2] = (w[2] + w[6]) & _M32
    w[1] = (w[1] + w[7]) & _M32; w[0] = (w[0] + w[4]) & _M32
    w[15] ^= w[3]; w[12] ^= w[2]; w[13] ^= w[1]; w[14] ^= w[0]
    for i in (15, 12, 13, 14): w[i] = _ror(w[i], 17)
    w[10] = (w[10] + w[15]) & _M32; w[11] = (w[11] + w[12]) & _M32
    w[8] = (w[8] + w[13]) & _M32; w[9] = (w[9] + w[14]) & _M32
    w[5] ^= w[10]; w[6] ^= w[11]; w[7] ^= w[8]; w[4] ^= w[9]
    for i in (5, 6, 7, 4): w[i] = _ror(w[i], 21)
    w[3] = (w[3] + w[5]) & _M32; w[2] = (w[2] + w[6]) & _M32
    w[1] = (w[1] + w[7]) & _M32; w[0] = (w[0] + w[4]) & _M32
    w[15] ^= w[3]; w[12] ^= w[2]; w[13] ^= w[1]; w[14] ^= w[0]
    for i in (15, 12, 13, 14): w[i] = _ror(w[i], 23)
    w[10] = (w[10] + w[15]) & _M32; w[11] = (w[11] + w[12]) & _M32
    w[8] = (w[8] + w[13]) & _M32; w[9] = (w[9] + w[14]) & _M32
    w[5] ^= w[10]; w[6] ^= w[11]; w[7] ^= w[8]; w[4] ^= w[9]
    for i in (5, 6, 7, 4): w[i] = _ror(w[i], 26)
    return w
def _chacha_round(w):
    """ChaCha20 一轮 (双轮), 与 _round **逐字节等价**。 (完整版见《动漫共和国_源码注释存档.md》)"""
    M = 0xFFFFFFFF
    w0, w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11, w12, w13, w14, w15 = w
    w3 = (w3 + w4) & M; w2 = (w2 + w5) & M
    w1 = (w1 + w6) & M; w0 = (w0 + w7) & M
    w12 ^= w3; w13 ^= w2; w14 ^= w1; w15 ^= w0
    w12 = ((w12 >> 17) | (w12 << 15)) & M
    w13 = ((w13 >> 17) | (w13 << 15)) & M
    w14 = ((w14 >> 17) | (w14 << 15)) & M
    w15 = ((w15 >> 17) | (w15 << 15)) & M
    w8 = (w8 + w12) & M; w9 = (w9 + w13) & M
    w10 = (w10 + w14) & M; w11 = (w11 + w15) & M
    w4 ^= w8; w5 ^= w9; w6 ^= w10; w7 ^= w11
    w4 = ((w4 >> 21) | (w4 << 11)) & M
    w5 = ((w5 >> 21) | (w5 << 11)) & M
    w6 = ((w6 >> 21) | (w6 << 11)) & M
    w7 = ((w7 >> 21) | (w7 << 11)) & M
    w3 = (w3 + w4) & M; w2 = (w2 + w5) & M
    w1 = (w1 + w6) & M; w0 = (w0 + w7) & M
    w12 ^= w3; w13 ^= w2; w14 ^= w1; w15 ^= w0
    w12 = ((w12 >> 23) | (w12 << 9)) & M
    w13 = ((w13 >> 23) | (w13 << 9)) & M
    w14 = ((w14 >> 23) | (w14 << 9)) & M
    w15 = ((w15 >> 23) | (w15 << 9)) & M
    w8 = (w8 + w12) & M; w9 = (w9 + w13) & M
    w10 = (w10 + w14) & M; w11 = (w11 + w15) & M
    w5 ^= w9; w6 ^= w10; w7 ^= w11; w4 ^= w8
    w5 = ((w5 >> 26) | (w5 << 6)) & M
    w6 = ((w6 >> 26) | (w6 << 6)) & M
    w7 = ((w7 >> 26) | (w7 << 6)) & M
    w4 = ((w4 >> 26) | (w4 << 6)) & M
    w3 = (w3 + w5) & M; w2 = (w2 + w6) & M
    w1 = (w1 + w7) & M; w0 = (w0 + w4) & M
    w15 ^= w3; w12 ^= w2; w13 ^= w1; w14 ^= w0
    w15 = ((w15 >> 17) | (w15 << 15)) & M
    w12 = ((w12 >> 17) | (w12 << 15)) & M
    w13 = ((w13 >> 17) | (w13 << 15)) & M
    w14 = ((w14 >> 17) | (w14 << 15)) & M
    w10 = (w10 + w15) & M; w11 = (w11 + w12) & M
    w8 = (w8 + w13) & M; w9 = (w9 + w14) & M
    w5 ^= w10; w6 ^= w11; w7 ^= w8; w4 ^= w9
    w5 = ((w5 >> 21) | (w5 << 11)) & M
    w6 = ((w6 >> 21) | (w6 << 11)) & M
    w7 = ((w7 >> 21) | (w7 << 11)) & M
    w4 = ((w4 >> 21) | (w4 << 11)) & M
    w3 = (w3 + w5) & M; w2 = (w2 + w6) & M
    w1 = (w1 + w7) & M; w0 = (w0 + w4) & M
    w15 ^= w3; w12 ^= w2; w13 ^= w1; w14 ^= w0
    w15 = ((w15 >> 23) | (w15 << 9)) & M
    w12 = ((w12 >> 23) | (w12 << 9)) & M
    w13 = ((w13 >> 23) | (w13 << 9)) & M
    w14 = ((w14 >> 23) | (w14 << 9)) & M
    w10 = (w10 + w15) & M; w11 = (w11 + w12) & M
    w8 = (w8 + w13) & M; w9 = (w9 + w14) & M
    w5 ^= w10; w6 ^= w11; w7 ^= w8; w4 ^= w9
    w5 = ((w5 >> 26) | (w5 << 6)) & M
    w6 = ((w6 >> 26) | (w6 << 6)) & M
    w7 = ((w7 >> 26) | (w7 << 6)) & M
    w4 = ((w4 >> 26) | (w4 << 6)) & M
    w[0], w[1], w[2], w[3], w[4], w[5], w[6], w[7], w[8], w[9], w[10], w[11], w[12], w[13], w[14], w[15] = (w0, w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11, w12, w13, w14, w15)
    return w


def magic_chacha20(key, data, encrypt=True):
    """MagicChaCha20 (native algoId 5, 44 字节 key, 等长流, 64 字节一块)。"""
    if len(key) != 44:
        raise ValueError('MagicChaCha20 needs 44 byte key, got %d' % len(key))
    M = _M32
    k = struct.unpack('<11I', key)
    cc = CC
    base = [cc[0], cc[1], cc[2], cc[3], k[0], k[1], k[2], k[3], k[4],
            k[5], k[6], k[7], 0, k[8], k[9], k[10]]
    src = bytes(data)
    n = len(src)
    out = bytearray(n)
    for blk in range((n + 63) // 64):
        st = base[:]
        st[12] = (blk + 1) & M
        w = st[:]
        for _ in range(10):
            _chacha_round(w)
        fb0 = (w[0] + st[0]) & M; fb1 = (w[1] + st[1]) & M
        fb2 = (w[2] + st[2]) & M; fb3 = (w[3] + st[3]) & M
        fb4 = (w[4] + st[4]) & M; fb5 = (w[5] + st[5]) & M
        fb6 = (w[6] + st[6]) & M; fb7 = (w[7] + st[7]) & M
        fb8 = (w[8] + st[8]) & M; fb9 = (w[9] + st[9]) & M
        fb10 = (w[10] + st[10]) & M; fb11 = (w[11] + st[11]) & M
        fb12 = (w[12] + st[12]) & M; fb13 = (w[13] + st[13]) & M
        fb14 = (w[14] + st[14]) & M; fb15 = (w[15] + st[15]) & M
        ks = struct.pack('<16I', fb3, fb2, fb1, fb0, fb4, fb5, fb6, fb7,
                         fb8, fb9, fb10, fb11, fb12, fb13, fb14, fb15)
        off = blk * 64
        chunk = src[off:off + 64]
        out[off:off + len(chunk)] = bytes(a ^ b for a, b in zip(chunk, ks))
    return bytes(out)


# (长注释块已移入《动漫共和国_源码注释存档.md》: algoId 4 MagicTEA     16 字节 key / XTEA 变体, 32 轮, delta=0xB7E15163:)
TEA_DELTA = 0xB7E15163
B64_TABLE = 'ghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+/abcdef'
B64_STD = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
B64_INV = dict((c, i) for i, c in enumerate(B64_TABLE))


def _teaf(x, s, ka, kb):
    return (((x << 5) + ka) & _M32) ^ ((x + s) & _M32) ^ (((x >> 3) + kb) & _M32)


def magic_tea(key, data, encrypt=True):
    """MagicTEA (native algoId 4) - XTEA 变体, 与 native 逐字节一致。"""
    if len(key) != 16:
        raise ValueError('MagicTEA needs 16 byte key, got %d' % len(key))
    k = struct.unpack('>4I', key)
    src = bytes(data)
    if encrypt:
        pad = 8 - (len(src) % 8)
        buf = src + bytes([pad]) * pad
        out = bytearray()
        for off in range(0, len(buf), 8):
            v0, v1 = struct.unpack('>2I', buf[off:off + 8])
            s = TEA_DELTA
            for _ in range(32):
                v0 = (v0 + _teaf(v1, s, k[0], k[1])) & _M32
                v1 = (v1 + _teaf(v0, s, k[2], k[3])) & _M32
                s = (s + TEA_DELTA) & _M32
            out += struct.pack('>2I', v0, v1)
        return bytes(out)
    if len(src) == 0 or (len(src) % 8) != 0:
        raise ValueError('MagicTEA ciphertext length must be a positive multiple of 8')
    out = bytearray()
    for off in range(0, len(src), 8):
        v0, v1 = struct.unpack('>2I', src[off:off + 8])
        s = (32 * TEA_DELTA) & _M32
        for _ in range(32):
            v1 = (v1 - _teaf(v0, s, k[2], k[3])) & _M32
            v0 = (v0 - _teaf(v1, s, k[0], k[1])) & _M32
            s = (s - TEA_DELTA) & _M32
        out += struct.pack('>2I', v0, v1)
    pad = out[-1]
    if pad < 1 or pad > 8 or pad > len(out):
        raise ValueError('bad PKCS#7 padding')
    return bytes(out[:-pad])


def magic_base64(key, data, encrypt=True):
    """MagicBase64 (native algoId 3) - 自定义字母表 Base64, 无 padding。"""
    import base64 as _b64
    src = bytes(data)
    if encrypt:
        enc = _b64.b64encode(src).decode('ascii').rstrip('=')
        return ''.join(B64_TABLE[B64_STD.index(c)] for c in enc).encode('ascii')
    txt = ''.join(B64_STD[B64_INV[chr(c)]] for c in src if chr(c) in B64_INV)
    pad = (-len(txt)) % 4
    try:
        return _b64.b64decode(txt + '=' * pad)
    except Exception:
        raise ValueError('bad MagicBase64 payload')


_ESDK_CIPHERS = {
    ESDK_ALGO_XOR: magic_xor,
    ESDK_ALGO_RC4: magic_rc4,
    ESDK_ALGO_BASE64: magic_base64,
    ESDK_ALGO_TEA: magic_tea,
    ESDK_ALGO_CHACHA20: magic_chacha20,
    ESDK_ALGO_BLOWFISH: magic_blowfish,
}
_ESDK_CIPHERS_AVAILABLE = True


def _unwrap(resp_bytes):
    """响应解包。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if resp_bytes is None:
        return {}
    # esdk-v3 二进制信封: 以 03 00 00 00 开头 (magic 首字节 = 协议版本 3)
    if isinstance(resp_bytes, (bytes, bytearray)) and len(resp_bytes) > 64 \
            and resp_bytes[0] == 0x03:
        plain = _esdk_decrypt(bytes(resp_bytes))
        if plain is None:
            raise RuntimeError(
                "服务端返回 esdk-v3 加密信封, 但解密失败 (magic 算法或 masterSecret 不对)")
        resp_bytes = plain
    try:
        text = resp_bytes.decode("utf-8", "replace")
    except Exception:
        return {}
    try:
        j = json.loads(text)
    except Exception:
        return {"raw": text}
    if isinstance(j, dict):
        if isinstance(j.get("data"), str):
            import base64
            try:
                dec = base64.b64decode(j["data"] + "=" * (-len(j["data"]) % 4))
                j = json.loads(dec.decode("utf-8", "replace"))
            except Exception:
                pass
        if isinstance(j, dict):
            code = j.get("code")
            if code not in (None, 0, 200, "0", "200", True):
                msg = j.get("msg") or j.get("message") or j.get("error") or ""
                raise RuntimeError("服务端拒绝 code=%s %s" % (code, msg))
            inner = j.get("data")
            if isinstance(inner, (dict, list)) and not any(
                    k in j for k in ("list", "items", "rows", "videos", "episodes")):
                j = inner
    return j


def _as_list(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in ("list", "items", "rows", "videos", "episodes", "types",
                  "qualities", "dimensions", "data", "result"):
            if isinstance(obj.get(k), list):
                return obj[k]
        # 嵌套一层 (home/recommend -> guessYouLike.videos)
        for v in obj.values():
            if isinstance(v, dict):
                got = _as_list(v)
                if got:
                    return got
    return []


def _call(op, method="POST", path=None, query=None, body=None):
    """按 op 发一次业务请求, 返回解包后的 dict/list。"""
    if not BASE_URL:
        _pick_base()
        if not BASE_URL and _BASE_TRY[0] < _BASE_MAX_TRY:
            # 【补丁44】同一个请求里再试一次: 寻址服务实测只要 0.1s, 几乎零成本;
            #   不这样的话, 首页那一次请求会直接报错, 得等用户下拉刷新才恢复.
            #   (第 2 轮起 _pick_base 只走寻址, 不等静态候选域名的 8s 超时)
            _pick_base()
    if not BASE_URL:
        raise RuntimeError("未配置业务域名 (ext 里加 base; "
                         "已自动重试 %d 次仍失败, 稍后重进站点再试)" % _BASE_TRY[0])
    if op in GET_ONLY_OPS and method == "POST":
        method = "GET"
    p = path or OPS.get(op)
    if not p:
        # 兜底: op 表是静态抄的, 漏抄的按命名规则推
        # ("comment.danmaku" -> "/api/v1/app/client/comment/danmaku")。
        # 只对已知前缀推, 真正不认识的 op 仍然报错。
        head = str(op).split(".")[0]
        if head in _OP_PREFIXES:
            p = "/api/v1/app/client/" + str(op).replace(".", "/")
            _log("op %s 不在 op 表里, 按命名规则推路径: %s" % (op, p))
    if not p:
        raise RuntimeError("未知 op: %s" % op)
    url = BASE_URL.rstrip("/") + p
    if query:
        q = urllib.parse.urlencode([(k, v) for k, v in query.items() if v not in (None, "")])
        if q:
            url += ("&" if "?" in url else "?") + q
    raw = None
    ctype = "application/json"
    _payload = dict(body or {})
    if query:
        _payload.update(query)
    if method == "POST" or _payload:
        # 【esdk-v3 实测 2026-12-20】业务 op 的请求体就是 **DTO JSON 直接加密**,
        #   不要再套旧的 {"data": "<b64>"} 信封 —— 套了服务端读不到字段,
        #   表现为 video.search 永远回 "请输入搜索关键词"。
        #   旧信封只在服务端还没启用 esdk-v3 时才用 (ENVELOPE_BODY 开关)。
        if ESDK_REQUEST_ENCRYPT and _master_secret():
            try:
                raw = json.dumps(_payload, separators=(",", ":"),
                                 ensure_ascii=False).encode("utf-8")
                raw = _esdk_encrypt(raw)
                ctype = "application/octet-stream"
            except Exception as e:
                _log("esdk-v3 请求加密失败, 退回明文: %s" % e)
                raw = (_envelope(_payload) if ENVELOPE_BODY else
                       json.dumps(_payload, separators=(",", ":"),
                                  ensure_ascii=False).encode("utf-8"))
        else:
            raw = (_envelope(_payload) if ENVELOPE_BODY else
                   json.dumps(_payload, separators=(",", ":"),
                              ensure_ascii=False).encode("utf-8"))
    if not (SIGN_SECRET or HMAC_SECRET):
        _bootstrap_once()
    # 【补丁14】对齐 App: 先用心跳把本机时钟校到服务器时间, 再算 x-timestamp/x-signature
    _sync_clock()
    headers = _app_headers(op, p, method, raw or b"")
    headers["Content-Type"] = ctype
    attempt = 0
    tpl_try = 0
    n_tpl = _sign_candidate_count()
    while True:
        attempt += 1
        _throttle()
        try:
            code, resp = _http(method, url, raw, headers)
        except Exception:
            if attempt < 3:
                time.sleep(0.6 * attempt)
                continue
            raise
        if code in (502, 503, 504) and attempt < 4:
            time.sleep(0.8 * attempt)
            continue
        if code != 200:
            raise RuntimeError("HTTP %s %s (op=%s)" % (code, p, op))
        if tpl_try < n_tpl - 1 and _sign_rejected(resp):
            tpl_try += 1
            _SIGN_INDEX[0] = (_SIGN_INDEX[0] + 1) % n_tpl
            _log("签名被拒, 换模板 #%d 重试" % _SIGN_INDEX[0])
            headers = _app_headers(op, p, method, raw or b"")
            headers["Content-Type"] = ctype
            continue
        _check_encrypted(resp)
        try:
            return _unwrap(resp)
        except RuntimeError as e:
            # 登录态过期 -> 用 refreshToken 续期, 再试一次
            if _auto_refresh_on_auth_error(str(e)):
                headers = _app_headers(op, p, method, raw or b"")
                headers["Content-Type"] = ctype
                _log("登录态失效, 已自动续期, 重试一次")
                code2, resp2 = _http(method, url, raw, headers)
                _check_encrypted(resp2)
                return _unwrap(resp2)
            raise

# --------------------------------------------------------------------------
# 7. 归一化
# --------------------------------------------------------------------------
def _pick(d, *names):
    if not isinstance(d, dict):
        return None
    for n in names:
        if d.get(n) not in (None, ""):
            return d[n]
    return None


def _pic(v):
    if isinstance(v, dict):
        return (v.get("url") or v.get("cover") or v.get("image") or v.get("pic") or "")
    return v or ""


def _vod_item(v):
    vid = _pick(v, "videoId", "video_id", "id", "aweme_id", "series_id")
    name = _pick(v, "title", "name", "videoName", "seriesName")
    pic = _pick(v, "cover", "coverUrl", "image", "poster", "thumb", "pic")
    note = _pick(v, "remark", "remarks", "subtitle", "badge", "score", "total")
    desc = _pick(v, "description", "desc", "blurb", "intro")
    if vid in (None, "") or not name:
        return None
    return {"vod_id": str(vid), "vod_name": str(name), "vod_pic": _pic(pic),
            "vod_content": str(desc or ""), "vod_remarks": str(note or "")}


def _quality_label(q):
    """档位显示名: qualityLabel 优先, 其次 quality, 最后用 qualityRank 兜底。"""
    if isinstance(q, dict):
        lab = _pick(q, "qualityLabel", "label", "name", "title")
        if lab:
            return str(lab)
        raw = _pick(q, "quality", "qualityId", "quality_id", "id")
        if raw:
            return str(raw)
        rk = _pick(q, "qualityRank", "rank")
        if rk is not None:
            return "档位%s" % rk
    return str(q)


def _quality_key(q):
    if isinstance(q, dict):
        for n in ("quality", "qualityId", "quality_id", "id", "qualityLabel"):
            v = q.get(n)
            if v not in (None, ""):
                return str(v)
    return str(q)


def _quality_vip(q):
    """该清晰度是否会员专属 (PlaybackError$Quality$VipRequired)。"""
    if not isinstance(q, dict):
        return False
    for n in ("vipRequired", "needVip", "isVip", "requiredVip", "vip",
              "memberOnly", "svip", "needMember", "isVipOnly", "vipOnly"):
        v = q.get(n)
        if v is None:
            continue
        if isinstance(v, bool):
            if v:
                return True
        elif str(v).strip().lower() in ("1", "true", "yes", "vip", "svip"):
            return True
    return False


# --------------------------------------------------------------------------
# 8. 影视仓标准入口 (Spider) + 旧式模块级函数
# --------------------------------------------------------------------------
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    try:
        sys.path.append("..")
        from base.spider import Spider as _BaseSpider
    except Exception:
        class _BaseSpider(object):
            """没有 base.spider 时的兜底基类 (本地调试 / 非影视仓环境)"""

            def log(self, msg):
                _log(msg)


_CAT_CACHE = {"ts": 0, "cats": [], "filters": {}}
_SRC_BY_FLAG = {}


def _do_init(extend=None, base=None):
    """真正初始化: 读 ext 里的 base / 密钥 / 选项。"""
    global BASE_URL, APP_ID, SIGN_SECRET, HMAC_SECRET, MASTER_SECRET
    global ACCESS_TOKEN, AUTH_REFRESH, AUTH_EXPIRE
    global DEFAULT_QUALITY, ENVELOPE_BODY, DM_TIME_UNIT
    global _DM_PUSH_LOCAL, _DM_IN_PLAYER
    global BOOTSTRAP_KEYS, SIGN_TEMPLATES, BASE_CANDIDATES
    global ADDRESSING_ON, ADDRESSING_NODES
    global SIGN_TEMPLATE_EXPLICIT, TIME_OFFSET_MS
    global APP_VERSION_HEADER, HISTORY_GAP
    global TIMEOUT, MIN_INTERVAL, APP_UA, DEVICE_ID, CAT_CACHE_TTL, DM_TTL, DM_ERR_TTL, DM_PREFETCH, AD_TOKEN, PLAYBACK_CAPS, PLAYBACK_SCENE

    global AUTH_USER, AUTH_PASS, AUTH_ACCOUNT_TYPE, AD_UNLOCK
    global AD_TASK, AD_TASK_ID
    global CENTER_ON
    global HISTORY_ON
    global ACC_STORE_PASSWORD
    global CENTER_PARSE, CENTER_PLAYURL
    global WELFARE_UNLOCK
    global AUTO_REDEEM
    global CARD_KEY
    global DEVICE_SOURCE, DEVICE_OVERRIDE

    ext = extend
    if not ext:
        # 客户端不传 ext 时, 允许用环境变量 MYUKO_EXT 兜底 (本地联调用)
        ext = os.environ.get("MYUKO_EXT", "")
    if isinstance(ext, str) and ext.strip():
        s = ext.strip()
        if s.startswith("{"):
            try:
                ext = json.loads(s)
            except Exception:
                ext = {}
        elif s.startswith("http"):
            ext = {"base": s}
        else:
            ext = {}
    if not isinstance(ext, dict):
        ext = {}

    if base:
        BASE_URL = str(base).rstrip("/")
    for k in ("base", "base_url", "baseUrl", "host", "url", "api"):
        if ext.get(k):
            BASE_URL = str(ext[k]).rstrip("/")
            break

    for k in ("app_id", "appId", "appid"):
        if ext.get(k):
            APP_ID = str(ext[k])
            break
    for k in ("sign_secret", "signSecret"):
        if ext.get(k):
            SIGN_SECRET = str(ext[k])
            break
    for k in ("hmac_secret", "hmacSecret"):
        if ext.get(k):
            HMAC_SECRET = str(ext[k])
            break
    for k in ("master_secret", "masterSecret"):
        if ext.get(k):
            MASTER_SECRET = str(ext[k])
            break
    for k in ("token", "access_token", "accessToken"):
        if ext.get(k):
            ACCESS_TOKEN = str(ext[k])
            break
    for _k in ("user", "email", "account"):
        if ext.get(_k):
            AUTH_USER = str(ext[_k])
            break
    for _k in ("pass", "password"):
        if ext.get(_k):
            AUTH_PASS = str(ext[_k])
            break
    if ext.get("account_type"):
        AUTH_ACCOUNT_TYPE = str(ext["account_type"])

    if ext.get("ad_task"):
        AD_TASK = str(ext["ad_task"])
    if ext.get("ad_task_id"):
        AD_TASK_ID = str(ext["ad_task_id"])
    # 本机保存的账号 (ext 没配 user/pass 时用它, 自动登录)
    if not AUTH_USER:
        _acc = _acc_load()
        if _acc.get("account"):
            AUTH_USER = str(_acc.get("account"))
        if _acc.get("password"):
            AUTH_PASS = str(_acc.get("password"))
        if AUTH_USER:
            _log("用本机保存的账号: %s" % AUTH_USER)
        # 存着的 access token 还没过期 -> 直接复用, 不用再登录
        _tk = str(_acc.get("token") or "")
        try:
            _exp = int(_acc.get("expire") or 0)
        except Exception:
            _exp = 0
        if _tk and (not _exp or _exp > int(time.time() * 1000) + 60000):
            ACCESS_TOKEN = _tk
            AUTH_EXPIRE = _exp
            AUTH_REFRESH = str(_acc.get("refresh") or "")
            _log("复用本机登录态")
    if ext.get("device_id"):
        DEVICE_ID = str(ext["device_id"])
    # ext: device_name / device_model / os / os_version / device_source
    #   手动覆盖登录时的设备信息 (默认按 App 的规则自动取真机信息)
    for _k in ("device_name", "device_model", "os", "os_version",
               "device_source"):
        if ext.get(_k):
            DEVICE_OVERRIDE[_k] = str(ext[_k]).strip()
    if DEVICE_OVERRIDE.get("device_source"):
        DEVICE_SOURCE = DEVICE_OVERRIDE["device_source"]




    if ext.get("center_playurl"):
        CENTER_PLAYURL = str(ext["center_playurl"])
    if ext.get("mail"):
        CENTER_MAIL = str(ext["mail"]).strip()
    if ext.get("code"):
        CENTER_CODE = str(ext["code"]).strip()
    if ext.get("reset"):
        CENTER_RESET = str(ext["reset"])
    # ext: user_agent / ua —— 覆盖 App 真实 UA (默认 "Myuko Ktor Client")。
    #   换掉会导致服务端走兜底分支, 播放地址变成官方公告片。
    for _k in ("user_agent", "ua", "User-Agent"):
        if ext.get(_k):
            APP_UA = str(ext[_k])
            break
    # 服务器时钟偏移 (毫秒): 服务端校验 x-timestamp 的窗口, 本机时钟不准时要配
    TIME_OFFSET_MS = int(ext.get("time_offset_ms") or ext.get("time_offset") or 0)

    try:
        HISTORY_GAP = int(ext.get("history_gap_sec") or 0) or HISTORY_GAP
    except Exception:
        pass
    # 这三个键每次 init 都按 ext 重新算 (不给就用默认), 不留上一次的残留值
    if ext.get("bootstrap_keys"):
        v = ext["bootstrap_keys"]
        if isinstance(v, str):
            v = [x for x in re.split(r"[,;\s]+", v) if x]
        BOOTSTRAP_KEYS = [str(x).strip() for x in v if str(x).strip()]
        _BOOTSTRAP_TRIED[0] = False      # 换了密钥就允许再 bootstrap 一次
    else:
        BOOTSTRAP_KEYS = []
    if ext.get("sign_template"):
        SIGN_TEMPLATES = [str(ext["sign_template"])]
        SIGN_TEMPLATE_EXPLICIT = True
    else:
        SIGN_TEMPLATES = list(DEFAULT_SIGN_TEMPLATES)
        SIGN_TEMPLATE_EXPLICIT = False
    if ext.get("base_candidates"):
        v = ext["base_candidates"]
        if isinstance(v, str):
            v = [x for x in re.split(r"[,;\s]+", v) if x]
        cand = [str(x).strip().rstrip("/") for x in v if str(x).strip()]
        BASE_CANDIDATES = cand or list(DEFAULT_BASE_CANDIDATES)
    else:
        BASE_CANDIDATES = list(DEFAULT_BASE_CANDIDATES)

    if ext.get("addressing_nodes"):
        v = ext["addressing_nodes"]
        if isinstance(v, str):
            v = [x for x in re.split(r"[,;\s]+", v) if x]
        ADDRESSING_NODES = [str(x).strip() for x in v if str(x).strip()]
    if ext.get("quality"):
        DEFAULT_QUALITY = str(ext["quality"])
    # 已废弃 (2026-12-20): audio_effect / volume_boost / super_res / av_headers
    #   这四项是**客户端(播放器内核)**能力, 影视仓内核不支持; 之前只会写几个
    #   壳不认的自定义 header, 属无效代码, 已删除。需要它们请换播放器内核.




    if ext.get("timeout"):
        try:
            TIMEOUT = int(ext["timeout"])
        except Exception:
            pass
    # 分类缓存秒数: 0 = 每次都重新拉 (首页慢一点, 但内容最新)
    if ext.get("cat_cache_ttl") not in (None, ""):
        try:
            CAT_CACHE_TTL = max(0, int(ext["cat_cache_ttl"]))
        except Exception:
            pass
    # 弹幕缓存秒数: 0 = 每次都重新拉整集弹幕 (不缓存)
    if ext.get("dm_cache_ttl") not in (None, ""):
        try:
            DM_TTL = max(0, int(ext["dm_cache_ttl"]))
        except Exception:
            pass
    # 会员 / 广告解锁 (2026-12-20): 见 VIP_GATE 上方说明
    for _k in ("ad_token", "adToken"):
        if ext.get(_k):
            AD_TOKEN = str(ext[_k])
            break
    # 【补丁66 2026-12-23】看广告领会员的开关: **默认关**, ext 写
    # 【补丁66】金币够套餐价就自动兑换一次(默认关)。
    #   走的是"购买"不是"福利活动奖励", 不受站方"福利活动奖励收回"影响。
    for _k in ("auto_redeem", "autoRedeem"):
        if str(ext.get(_k)).strip().lower() in ("1", "true", "yes", "on"):
            AUTO_REDEEM = True
            break
    # 【补丁68 2026-12-23】站方发的兑换码(卡密): vip.redeem {cardKey} 直接换会员。
    #   实测站方**公开公告**里就挂着「7天 SVIP 兑换码 vip789」(每个账号限兑一次),
    #   换成 SVIP 之后 4K 立刻可用。ext 里写 card_key 可以手动指定一个码。
    for _k in ("card_key", "cardkey", "card"):
        if ext.get(_k):
            CARD_KEY = str(ext[_k]).strip()
            break
    for _k in ("playback_caps", "caps"):
        if ext.get(_k):
            PLAYBACK_CAPS = str(ext[_k])
            break
    for _k in ("playback_scene", "playbackScene"):
        if ext.get(_k):
            PLAYBACK_SCENE = str(ext[_k])
            break



    if ext.get("min_interval"):
        try:
            MIN_INTERVAL = float(ext["min_interval"])
        except Exception:
            pass

    # 【补丁41】重新初始化 (影视仓每次进入站点都会调 init) 时复位探测状态,
    #   网络恢复后不用退出影视仓重开, 下次进入站点就能重新解析业务域名.
    _BASE_PROBED[0] = False
    _BASE_TRY[0] = 0
    _BASE_LAST_FAIL[0] = 0.0     # 【补丁62】新一轮 init: 冷却也清掉
    if not BASE_URL:
        _log("未配置业务域名: 寻址服务也没解析出主机名 (RDIC resolve 失败), "
             "请在站点 ext 里填 base")
    if not (SIGN_SECRET or HMAC_SECRET):
        _log("未配置签名密钥: 请求会被服务端拒 (op dormant / sign rejected)")
    # 【补丁28】星光中心: 弹窗形态开关 + 提前把本机服务拉起来 (网页版弹窗要用)
    try:
        _center_set_mode(ext)
    except Exception:
        pass
    try:
        _center_start_server()
    except Exception:
        pass
    # 预热 (WebView + 登录态) + 把官网素材写进手机文件夹
    try:
        _center_prewarm()
    except Exception:
        pass
    try:
        threading.Thread(target=_cleanup_legacy_files, daemon=True).start()
    except Exception:
        pass
    try:
        threading.Thread(target=_asset_ensure, daemon=True).start()
    except Exception:
        pass
    # 【补丁68 2026-12-23】站方公告里的兑换码 -> 换会员 -> 4K。
    #   公告是**公开轮播**的(横幅位), 站方换新码这里就自动领 (一天一次)。
    #   单独开线程, 不拖慢影视仓进站点。
    try:
        threading.Thread(target=_code_pickup_boot, daemon=True).start()
    except Exception:
        pass
    return True


def init(app=None, base=None):
    """老式模块级入口。影视仓调 init(extend): extend 可以是 JSON 串或 dict。"""
    return _do_init(extend=app, base=base)


def _page_index(pg):
    try:
        i = int(pg)
    except Exception:
        i = 1
    return i if i > 0 else 1


def _categories():
    """分类 + 筛选项。 (完整版见《动漫共和国_源码注释存档.md》)"""
    now = time.time()
    if (CAT_CACHE_TTL > 0 and _CAT_CACHE["cats"]
            and now - _CAT_CACHE["ts"] < CAT_CACHE_TTL):
        return _CAT_CACHE["cats"], _CAT_CACHE["filters"]
    cats, filters = [], {}
    types = []
    try:
        types = _as_list(_call("type.listActive", "POST",
                               body={"pageIndex": 1, "pageSize": 100}))
    except Exception as e:
        _log("取分类失败(type.listActive): %s" % e)
    parents = []
    for t in types:
        if not isinstance(t, dict):
            continue
        pid = _pick(t, "parentId", "parent_id")
        if pid in (None, ""):
            continue
        pid = str(pid)
        if pid not in parents:
            parents.append(pid)
    for pid in parents:
        name = ""
        try:
            vids = _as_list(_call("video.categoryList", "POST",
                                   body={"categoryId": pid, "pageIndex": 1,
                                         "pageSize": 5}))
        except Exception:
            vids = []
        for v in vids:
            if isinstance(v, dict):
                nm = _pick(v, "categoryName", "typeName", "name")
                if nm:
                    name = str(nm)
                    break
        if pid == "0":
            continue
        if any(c["type_id"] == pid for c in cats):
            continue
        cats.append({"type_id": pid, "type_name": name or pid})
        # 筛选项: filter/dimensions 的维度 code 就是请求字段名
        f = {}
        try:
            dims = _as_list(_call("filter.dimensions", "POST",
                                   body={"categoryId": pid}))
        except Exception:
            dims = []
        for dim in dims:
            if not isinstance(dim, dict):
                continue
            code = str(dim.get("code") or "")
            if code not in ("area", "year", "sort", "billing"):
                continue        # extend_class 服务端忽略, 不接
            label = str(dim.get("name") or code)
            opts = []
            for o in (dim.get("options") or []):
                if not isinstance(o, dict):
                    continue
                nm = o.get("name")
                if nm in (None, ""):
                    continue
                # area/year 用选项的 name 作值 (服务端只认 name)
                opts.append({"n": str(nm), "v": str(nm)})
            if not opts:
                for so in (dim.get("sortOptions") or []):
                    if isinstance(so, dict) and so.get("key"):
                        opts.append({"n": str(so.get("label") or so["key"]),
                                     "v": str(so["key"])})
            if not opts:
                for bo in (dim.get("billingOptions") or []):
                    if isinstance(bo, dict) and bo.get("key"):
                        opts.append({"n": str(bo.get("label") or bo["key"]),
                                     "v": str(bo["key"])})
            if opts:
                f[label] = opts
        if f:
            filters[pid] = f
    if not cats:
        # 兜底: 直接用子类型 id 当分类
        for t in types:
            if not isinstance(t, dict):
                continue
            tid = _pick(t, "id", "typeId")
            if tid in (None, ""):
                continue
            if str(tid) != "0":
                cats.append({"type_id": str(tid),
                             "type_name": str(_pick(t, "name", "typeName") or tid)})
    _CAT_CACHE["ts"] = now
    _CAT_CACHE["cats"] = cats
    _CAT_CACHE["filters"] = filters
    return cats, filters

# (长注释块已移入《动漫共和国_源码注释存档.md》: ======================================================================)
_CENTER_LAST = {"msg": "", "ok": True, "ts": 0}
_CENTER_MAIL_SENT = {"mail": "", "ts": 0}


def _center_icon():
    """卡片封面: 本机服务没跑时用官网图标(联网可达)."""
    return "https://www.dongman.to/icon-192.png"


def _ch(t):
    """详情页文本: 转义 + 换行 (TVBox 详情页走 Html.fromHtml, 支持 br/b)"""
    s = _html.escape(str(t if t is not None else ""))
    return s.replace("\n", "<br>")


_CENTER_ST = {"ts": 0, "data": {}}
_CENTER_ST_TTL = 60          # 账号状态缓存秒数 (首页/弹窗别被网络拖慢)


def _center_status_bg():
    """后台刷新账号状态 (不阻塞界面)。"""
    def work():
        try:
            st = _api_state()
        except Exception:
            return
        if isinstance(st, dict):
            _CENTER_ST["data"] = st
            _CENTER_ST["ts"] = time.time()
    try:
        threading.Thread(target=work, daemon=True).start()
    except Exception:
        pass


def _center_status():
    """账号状态 (带 60 秒缓存; 过期先给旧值, 后台刷新)。"""
    now = time.time()
    data = _CENTER_ST.get("data") or {}
    if data and now - float(_CENTER_ST.get("ts") or 0) < _CENTER_ST_TTL:
        return data
    if data:
        _center_status_bg()
        return data
    try:
        st = _api_state()
    except Exception as e:
        return {"logged": False, "err": str(e)[:120]}
    if not isinstance(st, dict):
        st = {"logged": False}
    _CENTER_ST["data"] = st
    _CENTER_ST["ts"] = now
    return st


def _center_note(msg, ok=True):
    global _CENTER_LAST
    _CENTER_LAST = {"msg": str(msg or "")[:120], "ok": bool(ok), "ts": int(time.time())}


def _center_fmt_ts(ms):
    try:
        v = int(ms)
        if v <= 0:
            return "-"
        if v > 10 ** 12:
            v = v // 1000
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(v))
    except Exception:
        return "-"


def _center_exp(v):
    """到期时间: ISO 串 -> 好看一点"""
    t = str(v or "").strip()
    if not t or t == "-":
        return "-"
    try:
        if t.isdigit():
            return _center_fmt_ts(int(t))
        t = t.replace("T", " ")
        if "+" in t:
            t = t.split("+")[0]
        if t.endswith("Z"):
            t = t[:-1]
        return t[:19]
    except Exception:
        return t[:24]


def _center_bar(pct):
    try:
        p = max(0, min(100, int(pct)))
    except Exception:
        p = 0
    n = p // 10
    return "▓" * n + "░" * (10 - n) + " %d%%" % p


def _center_mail_flow():
    """ext 里带 mail/code 时: 首次进入自动发验证码, 带 code 时完成注册/重置口令。"""
    global _CENTER_MAIL_SENT
    m = str(CENTER_MAIL or "").strip()
    c = str(CENTER_CODE or "").strip()
    if not m:
        return
    key = "%s|%s|%s" % (m, c, str(CENTER_RESET))
    if _CENTER_MAIL_SENT.get("key") == key:
        return
    if not c:
        scene = "reset_password" if str(CENTER_RESET) == "1" else "register"
        try:
            r = _center_api("sendcode", {"email": m, "scene": scene})
        except Exception as e:
            _center_note("验证码发送失败: %s" % str(e)[:100], False)
            return
        ok = r.get("success") is not False
        _center_note(r.get("message") or ("验证码已发到 %s" % m), ok)
        _CENTER_MAIL_SENT = {"key": key, "mail": m, "ts": int(time.time())}
        return
    pwd = str(AUTH_PASS or "")
    try:
        if str(CENTER_RESET) == "1":
            r = _center_api("reset", {"email": m, "code": c, "password": pwd})
        else:
            r = _center_api("register", {"email": m, "code": c, "password": pwd})
    except Exception as e:
        _center_note("注册/重置失败: %s" % str(e)[:100], False)
        return
    ok = r.get("success") is not False
    _center_note(r.get("message") or ("完成" if ok else "失败"), ok)
    _CENTER_MAIL_SENT = {"key": key, "mail": m, "ts": int(time.time())}
    if ok:
        try:
            _auth_login()
        except Exception:
            pass

_CENTER_CAP = {"ok": False, "detail": "未探测", "ts": 0}
_ACT_CLS = ("com.github.tvbox.osc.utils.App",
            "com.github.tvbox.osc.base.BaseActivity",
            "com.github.tvbox.osc.app.App",
            "com.fongmi.android.tv.utils.App",
            "com.fongmi.android.tv.base.BaseActivity",
            "com.github.catvod.app.App")


# (长注释块已移入《动漫共和国_源码注释存档.md》: ======================================================================)

_CENTER_JAVA = {"ok": False, "detail": "未探测"}
_CENTER_ACT = None                       # 缓存的 Activity
_CENTER_DLG = {"dlg": None, "proxies": [], "want": False, "hooked": False}
_CENTER_LIFE = {"seq": 0, "act": None}   # 前台 Activity 的恢复次数 / 当前 Activity
_CENTER_UI = {"status": None, "result": None}

_ACT_CLS_EXTRA = ("com.fongmi.android.tv.utils.App",
                  "com.fongmi.android.tv.base.BaseActivity",
                  "com.github.tvbox.osc.utils.App",
                  "com.github.tvbox.osc.base.BaseActivity",
                  "com.github.catvod.app.App",
                  "com.github.catvod.utils.App",
                  "com.github.tvbox.osc.app.App")


def _center_java():
    """拿 Chaquopy 的 jclass / dynamic_proxy; 不是 Chaquopy 环境返回 None."""
    try:
        from java import jclass, dynamic_proxy
        _CENTER_JAVA["ok"] = True
        _CENTER_JAVA["detail"] = "java 模块可用"
        return jclass, dynamic_proxy
    except Exception as e:
        _CENTER_JAVA["ok"] = False
        _CENTER_JAVA["detail"] = "java 模块不可用: %s" % str(e)[:70]
        return None


def _center_activity_thread(jclass):
    """ActivityThread 反射兜底 (App.getActivity() 拿不到时用)."""
    try:
        at = jclass("android.app.ActivityThread")
        thread = at.currentActivityThread()
        if thread is None:
            return None
        f = thread.getClass().getDeclaredField("mActivities")
        f.setAccessible(True)
        acts = f.get(thread)
        if acts is None:
            return None
        for rec in acts.values().toArray():
            try:
                af = rec.getClass().getDeclaredField("activity")
                af.setAccessible(True)
                a = af.get(rec)
                if a is None:
                    continue
                try:
                    if a.isFinishing() or a.isDestroyed():
                        continue
                except Exception:
                    pass
                return a
            except Exception:
                continue
    except Exception as e:
        _CENTER_JAVA["detail"] = "ActivityThread 兜底失败: %s" % str(e)[:60]
    return None


def _center_activity():
    """当前 Activity: App.getActivity() 优先, ActivityThread 反射兜底, 结果缓存."""
    global _CENTER_ACT
    if _CENTER_ACT is not None:
        try:
            if not _CENTER_ACT.isFinishing():
                return _CENTER_ACT
        except Exception:
            pass
        _CENTER_ACT = None
    ui = _center_java()
    if ui is None:
        return None
    jclass = ui[0]
    for cls in _ACT_CLS_EXTRA:
        try:
            A = jclass(cls)
        except Exception:
            continue
        for m in ("getActivity", "getCurrentActivity"):
            try:
                a = getattr(A, m)()
            except Exception:
                continue
            if a is not None:
                _CENTER_ACT = a
                _CENTER_JAVA["detail"] = "%s.%s" % (cls, m)
                return a
    a = _center_activity_thread(jclass)
    if a is not None:
        _CENTER_ACT = a
        _CENTER_JAVA["detail"] = "ActivityThread 反射"
    return a


def _center_cap_text():
    """能力自检文本 (给「登录说明」卡显示)."""
    act = _center_activity()
    if act is None:
        return "不可用 (%s)" % _CENTER_JAVA["detail"]
    return "可用 (%s)" % _CENTER_JAVA["detail"]


# --------------------------------------------------------------------------
# 主线程调度
# --------------------------------------------------------------------------

def _center_post(fn):
    """把 fn 丢到 Android 主线程执行 (Chaquopy Handler)."""
    ui = _center_java()
    if ui is None:
        return False
    jclass, dynamic_proxy = ui
    try:
        Handler = jclass("android.os.Handler")
        Looper = jclass("android.os.Looper")
        Runnable = jclass("java.lang.Runnable")

        class Task(dynamic_proxy(Runnable)):
            def run(self, *a, **k):
                try:
                    fn()
                except Exception:
                    pass

        t = Task()
        _CENTER_DLG["proxies"].append(t)
        main_looper = Looper.getMainLooper()
        if Looper.myLooper() == main_looper:
            t.run()
        else:
            Handler(main_looper).post(t)
        return True
    except Exception as e:
        _CENTER_JAVA["detail"] = "主线程投递失败: %s" % str(e)[:60]
        return False


def _center_set_status(text):
    v = _CENTER_UI.get("status")
    if v is not None:
        try:
            v.setText(str(text))
        except Exception:
            pass


def _center_set_result(text):
    v = _CENTER_UI.get("result")
    if v is not None:
        try:
            v.setText(str(text))
        except Exception:
            pass


def _center_status_text():
    """一行状态 (给弹窗顶部)."""
    st = _center_status()
    if st.get("logged"):
        return "已登录 · %s · %s · 金币 %s · 到期 %s" % (
            st.get("email") or "-",
            st.get("vipName") or "普通用户",
            st.get("coinBalance") or 0,
            _center_exp(st.get("expireTime")))
    msg = str(st.get("message") or st.get("err") or "").strip()
    if not msg or msg == "未登录":
        msg = "点「登录 / 换账号」, 或在站点配置(ext) 里填账号"
    return "未登录 · %s" % msg[:46]


def _center_action(label, fn, refresh=True):
    """后台线程跑 fn (网络请求), 回主线程刷新文本."""
    def work():
        try:
            res = fn()
        except Exception as e:
            res = "失败: %s" % str(e)[:200]
        if isinstance(res, dict):
            try:
                res = json.dumps(res, ensure_ascii=False, indent=2)
            except Exception:
                res = str(res)
        st = None
        if refresh:
            try:
                st = _center_status_text()
            except Exception:
                st = None

        def upd():
            _center_set_result("%s\n%s" % (label, res))
            if st:
                _center_set_status(st)
        _center_post(upd)
    try:
        threading.Thread(target=work, daemon=True).start()
    except Exception:
        work()


# --------------------------------------------------------------------------
# 弹窗界面 (纯原生控件)
# --------------------------------------------------------------------------

def _center_build(jclass, dynamic_proxy, act, title="🌸 星光中心"):
    """造原生弹窗并 show(). 返回 True/False."""
    # 【补丁38】窗口代数: 建新窗口先 +1 (老窗口的 onDismiss 发现代数变了
    #   -> 认定"被替换", 不会去关宿主的详情页)
    _CENTER_DLG["gen"] = int(_CENTER_DLG.get("gen") or 0) + 1
    _gen = _CENTER_DLG["gen"]
    # 换 Activity 时先把上一个窗口关掉 (免得叠两层)
    _old = _CENTER_DLG.get("dlg")
    if _old is not None:
        try:
            _old.dismiss()
        except Exception:
            pass
        _CENTER_DLG["dlg"] = None
    View = jclass("android.view.View")
    Window = jclass("android.view.Window")
    WM = jclass("android.view.WindowManager$LayoutParams")
    FrameLayout = jclass("android.widget.FrameLayout")
    LinearLayout = jclass("android.widget.LinearLayout")
    ScrollView = jclass("android.widget.ScrollView")
    TextView = jclass("android.widget.TextView")
    Color = jclass("android.graphics.Color")
    GD = jclass("android.graphics.drawable.GradientDrawable")
    CD = jclass("android.graphics.drawable.ColorDrawable")
    Dlg = jclass("android.app.Dialog")
    OnDismiss = jclass("android.content.DialogInterface$OnDismissListener")
    OnClick = jclass("android.view.View$OnClickListener")

    def dp(n):
        try:
            return int(float(n) * act.getResources().getDisplayMetrics().density + 0.5)
        except Exception:
            return int(n)

    def sg(v):
        """0xFFxxxxxx 这种大于 0x7FFFFFFF 的值, 传给 Java int 会越界抛异常,
        必须先换成有符号的 32 位整数 (否则 setColor/setColors 静默失败,
        渐变背景和按钮底色会整个消失, 窗口变成透明)。"""
        v = int(v)
        return v - 0x100000000 if v > 0x7FFFFFFF else v

    def lp(w, h, weight=0.0):
        try:
            if weight:
                return jclass("android.widget.LinearLayout$LayoutParams")(w, h, weight)
            return jclass("android.widget.LinearLayout$LayoutParams")(w, h)
        except Exception:
            return None

    def flp(w, h):
        try:
            return jclass("android.widget.FrameLayout$LayoutParams")(w, h)
        except Exception:
            return None

    def round_bg(color, radius):
        try:
            g = GD()
            g.setColor(sg(color))
            g.setCornerRadius(float(dp(radius)))
            g.setStroke(dp(1), Color.argb(70, 197, 239, 255))
            return g
        except Exception:
            try:
                return CD(sg(color))
            except Exception:
                return None

    root = FrameLayout(act)
    root.setPadding(dp(1), dp(1), dp(1), dp(1))
    try:
        g = GD()
        g.setGradientType(GD.LINEAR_GRADIENT)
        g.setColors([sg(0xFF132332), sg(0xFF281A3D), sg(0xFF0C2830)])
        g.setCornerRadius(float(dp(24)))
        g.setStroke(dp(1), Color.argb(118, 197, 239, 255))
        root.setBackground(g)
    except Exception:
        try:
            root.setBackgroundColor(sg(0xFF132332))
        except Exception:
            pass

    column = LinearLayout(act)
    column.setOrientation(1)
    column.setPadding(dp(20), dp(14), dp(20), dp(18))
    root.addView(column, flp(-1, -1))

    header = LinearLayout(act)
    header.setOrientation(0)
    header.setGravity(16)
    column.addView(header, lp(-1, dp(48)))

    title_view = TextView(act)
    title_view.setText(title)
    title_view.setTextSize(19)
    title_view.setTextColor(Color.argb(242, 255, 255, 255))
    header.addView(title_view, lp(0, -2, 1.0))

    close_view = TextView(act)
    close_view.setText("✕")
    close_view.setTextSize(26)
    close_view.setGravity(1)
    close_view.setTextColor(Color.argb(225, 235, 248, 255))
    bg = round_bg(0x22FFFFFF, 18)
    if bg is not None:
        close_view.setBackground(bg)
    header.addView(close_view, lp(dp(44), dp(40)))

    scroller = ScrollView(act)
    column.addView(scroller, lp(-1, 0, 1.0))
    body = LinearLayout(act)
    body.setOrientation(1)
    scroller.addView(body, flp(-1, -2))

    status = TextView(act)
    status.setText("状态: 读取中…")
    status.setTextSize(14)
    status.setTextColor(Color.argb(235, 255, 212, 121))
    body.addView(status, lp(-1, -2))
    _CENTER_UI["status"] = status

    # 结果区放在按钮上面: 操作完的结果立刻能看见, 不用滚
    result = TextView(act)
    result.setText("")
    result.setTextSize(13)
    result.setTextColor(Color.argb(220, 214, 228, 244))
    result.setPadding(0, dp(6), 0, dp(2))
    body.addView(result, lp(-1, -2))
    _CENTER_UI["result"] = result

    divider = View(act)
    divider.setBackgroundColor(Color.argb(54, 205, 240, 255))
    body.addView(divider, lp(-1, dp(1)))

    def mkbtn(text, sub, cb):
        v = TextView(act)
        v.setText(text + (("\n" + sub) if sub else ""))
        v.setTextSize(15)
        v.setTextColor(Color.argb(235, 240, 247, 255))
        v.setPadding(dp(14), dp(12), dp(14), dp(12))
        b = round_bg(0xFF1B2740, 12)
        if b is not None:
            v.setBackground(b)
        v.setClickable(True)
        v.setFocusable(True)

        class Click(dynamic_proxy(OnClick)):
            def onClick(self, *a, **k):
                try:
                    cb()
                except Exception as e:
                    _center_set_result("操作失败: %s" % str(e)[:160])
        c = Click()
        _CENTER_DLG["proxies"].append(c)
        v.setOnClickListener(c)
        p = lp(-1, -2)
        try:
            p.bottomMargin = dp(8)
        except Exception:
            pass
        body.addView(v, p)
        return v

    mkbtn("🔐 登录 / 换账号", "账号 + 口令", lambda: _center_login_dialog(act))
    mkbtn("🎁 领金币与福利", "进页面自动领取 (幂等)", lambda: _center_action("领金币与福利", _api_claim))
    mkbtn("📋 任务中心", "签到 / 看剧时长 / 广告任务", lambda: _center_action("任务中心", _api_tasks))
    mkbtn("💎 兑换会员", "金币换时长", lambda: _center_plans_dialog(act))
    mkbtn("🕘 观看记录", "与 App 同步", lambda: _center_action("观看记录", lambda: _history_list(1, 20)))
    mkbtn("⭐ 我的收藏", "收藏列表", lambda: _center_action("我的收藏", lambda: _favorite_list(1, 20)))
    mkbtn("📮 注册 / 找回口令", "邮箱验证码", lambda: _center_register_dialog(act))
    mkbtn("🔄 刷新状态", "重新读取账号信息", lambda: _center_action("刷新状态", lambda: "状态已刷新"))
    mkbtn("🚪 退出登录", "清登录态并删掉本机账号文件", lambda: _center_action("退出登录", lambda: _center_api("logout")))

    dlg = Dlg(act)
    try:
        dlg.requestWindowFeature(Window.FEATURE_NO_TITLE)
    except Exception:
        pass
    dlg.setCancelable(True)
    dlg.setContentView(root)

    class Dismiss(dynamic_proxy(OnDismiss)):
        def onDismiss(self, *a, **k):
            try:
                _CENTER_DLG["dlg"] = None
                _CENTER_UI["status"] = None
                _CENTER_UI["result"] = None
            except Exception:
                pass
            try:   # 【补丁38】用户手动关 -> 顺手关掉宿主的占位详情页
                if int(_CENTER_DLG.get("gen") or 0) == _gen:
                    _center_finish_detail()
            except Exception:
                pass
    dm = Dismiss()
    _CENTER_DLG["proxies"].append(dm)
    dlg.setOnDismissListener(dm)

    class Click(dynamic_proxy(OnClick)):
        def onClick(self, *a, **k):
            try:
                dlg.dismiss()
            except Exception:
                pass
    cl = Click()
    _CENTER_DLG["proxies"].append(cl)
    close_view.setOnClickListener(cl)

    dlg.show()
    try:
        w = dlg.getWindow()
        if w is not None:
            w.setBackgroundDrawable(CD(sg(0xFF0E1420)))
            w.addFlags(WM.FLAG_DIM_BEHIND)
            w.setDimAmount(0.58)
            m = act.getResources().getDisplayMetrics()
            w.setLayout(int(m.widthPixels * 0.94), int(m.heightPixels * 0.88))
    except Exception:
        pass
    _CENTER_DLG["dlg"] = dlg

    # 顶部状态异步刷新
    def work():
        try:
            st = _center_status_text()
        except Exception as e:
            st = "状态读取失败: %s" % str(e)[:80]
        _center_post(lambda: _center_set_status(st))
    threading.Thread(target=work, daemon=True).start()
    return True


def _center_login_dialog(act):
    """原生输入框登录 (账号 / 口令)."""
    ui = _center_java()
    if ui is None:
        return False
    jclass, dynamic_proxy = ui
    try:
        LinearLayout = jclass("android.widget.LinearLayout")
        TextView = jclass("android.widget.TextView")
        EditText = jclass("android.widget.EditText")
        Builder = jclass("android.app.AlertDialog$Builder")
        OnClick = jclass("android.content.DialogInterface$OnClickListener")

        def dp(n):
            try:
                return int(float(n) * act.getResources().getDisplayMetrics().density + 0.5)
            except Exception:
                return int(n)

        box = LinearLayout(act)
        box.setOrientation(1)
        box.setPadding(dp(16), dp(8), dp(16), 0)
        acc = EditText(act)
        acc.setHint("邮箱 / 账号")
        pwd = EditText(act)
        pwd.setHint("口令 / 密码")
        try:
            pwd.setInputType(0x81)   # TYPE_CLASS_TEXT | TYPE_TEXT_VARIATION_PASSWORD
        except Exception:
            pass
        box.addView(acc, jclass("android.widget.LinearLayout$LayoutParams")(-1, -2))
        box.addView(pwd, jclass("android.widget.LinearLayout$LayoutParams")(-1, -2))

        b = Builder(act)
        b.setTitle("🔐 登录动漫共和国")
        b.setView(box)
        b.setNegativeButton("取消", None)

        class Ok(dynamic_proxy(OnClick)):
            def onClick(self, *a, **k):
                try:
                    _acc = str(acc.getText().toString()).strip()
                    p = str(pwd.getText().toString())
                except Exception:
                    return
                if not _acc or not p:
                    _center_set_result("账号 / 口令不能为空")
                    return
                _center_action("登录", lambda: _api_login(_acc, p))
        ok = Ok()
        _CENTER_DLG["proxies"].append(ok)
        b.setPositiveButton("登录", ok)
        b.show()
        return True
    except Exception as e:
        _center_set_result("登录框失败: %s" % str(e)[:120])
        return False


def _center_register_dialog(act):
    """原生输入框: 注册 / 找回口令 (邮箱验证码)."""
    ui = _center_java()
    if ui is None:
        return False
    jclass, dynamic_proxy = ui
    try:
        LinearLayout = jclass("android.widget.LinearLayout")
        EditText = jclass("android.widget.EditText")
        Builder = jclass("android.app.AlertDialog$Builder")
        OnClick = jclass("android.content.DialogInterface$OnClickListener")

        def dp(n):
            return int(float(n) * act.getResources().getDisplayMetrics().density + 0.5)

        box = LinearLayout(act)
        box.setOrientation(1)
        box.setPadding(dp(16), dp(8), dp(16), 0)
        mail = EditText(act)
        mail.setHint("邮箱")
        code = EditText(act)
        code.setHint("邮箱验证码")
        pwd = EditText(act)
        pwd.setHint("设置口令")
        try:
            pwd.setInputType(0x81)
        except Exception:
            pass
        for e in (mail, code, pwd):
            box.addView(e, jclass("android.widget.LinearLayout$LayoutParams")(-1, -2))

        b = Builder(act)
        b.setTitle("📮 注册 / 找回口令")
        b.setView(box)
        b.setNegativeButton("取消", None)

        class Send(dynamic_proxy(OnClick)):
            def onClick(self, *a, **k):
                try:
                    m = str(mail.getText().toString()).strip()
                except Exception:
                    return
                if not m:
                    _center_set_result("邮箱不能为空")
                    return
                _center_action("发送验证码", lambda: _api_sendcode(m, "register"))
        send = Send()
        _CENTER_DLG["proxies"].append(send)
        b.setPositiveButton("发送验证码", send)

        class Done(dynamic_proxy(OnClick)):
            def onClick(self, *a, **k):
                try:
                    m = str(mail.getText().toString()).strip()
                    c = str(code.getText().toString()).strip()
                    p = str(pwd.getText().toString())
                except Exception:
                    return
                if not (m and c and p):
                    _center_set_result("邮箱 / 验证码 / 口令 都要填")
                    return
                _center_action("注册", lambda: _api_register(m, c, p))
        done = Done()
        _CENTER_DLG["proxies"].append(done)
        b.setNeutralButton("用验证码完成", done)
        b.show()
        return True
    except Exception as e:
        _center_set_result("注册框失败: %s" % str(e)[:120])
        return False


def _center_plans_dialog(act):
    """套餐列表 (原生存取, 再选一个兑换)."""
    ui = _center_java()
    if ui is None:
        return False
    jclass, dynamic_proxy = ui
    try:
        Builder = jclass("android.app.AlertDialog$Builder")
        OnClick = jclass("android.content.DialogInterface$OnClickListener")

        def work():
            try:
                plans = (_api_plans() or {}).get("plans") or []
            except Exception as e:
                plans = []
                _center_post(lambda: _center_set_result("取套餐失败: %s" % str(e)[:120]))
                return
            if not plans:
                _center_post(lambda: _center_set_result("没有可兑换的套餐 (可能还没登录)"))
                return
            names = []
            for p in plans:
                nm = _center_plan_label(p.get("name") or p.get("id") or "")
                extra = ""
                try:
                    if p.get("coinPrice") is not None:
                        extra = " · %s 金币" % p.get("coinPrice")
                    if p.get("durationHours") is not None:
                        extra += " · %s 小时" % p.get("durationHours")
                except Exception:
                    pass
                names.append(nm + extra)

            def pick(dialog, which):
                try:
                    pid = plans[which].get("id")
                except Exception:
                    return
                _center_action("兑换", lambda: _api_redeem(pid))
            try:
                pk = _center_pick_proxy(OnClick, dynamic_proxy, pick)
                b = Builder(act)
                b.setTitle("💎 选择要兑换的套餐")
                b.setItems(names, pk)
                b.setNegativeButton("取消", None)
                b.show()
            except Exception as e:
                _center_post(lambda: _center_set_result("套餐列表失败: %s" % str(e)[:120]))
        threading.Thread(target=work, daemon=True).start()
        return True
    except Exception as e:
        _center_set_result("套餐入口失败: %s" % str(e)[:120])
        return False


class Pick(object):
    """套餐选择回调 (Chaquopy dynamic_proxy 要在类定义时建代理类)."""
    pass


def _center_pick_proxy(OnClick, dynamic_proxy, pick):
    class P(dynamic_proxy(OnClick)):
        def onClick(self, *a, **k):
            # 【补丁47】参数从 *a 取 (原来写死 (dialog, which), 真机参数个数
            #   不一定对得上, 写死会在 Java 回调里抛 TypeError -> 整个 App 崩)
            try:
                pick(a[0] if a else None, a[1] if len(a) > 1 else None)
            except Exception as e:
                _center_set_result("选择失败: %s" % str(e)[:120])
    return P()


def _center_hook_lifecycle(jclass, dynamic_proxy, act):
    """挂 Activity 生命周期 (只挂一次): 记住前台 Activity 和"恢复次数". (完整版见《动漫共和国_源码注释存档.md》)"""
    if _CENTER_DLG.get("hooked"):
        return
    try:
        app = act.getApplication()
        if app is None:
            return
        CB = jclass("android.app.Application$ActivityLifecycleCallbacks")

        class Cb(dynamic_proxy(CB)):
            def onActivityCreated(self, *a, **k):
                pass

            def onActivityStarted(self, *a, **k):
                pass

            def onActivityResumed(self, *a, **k):
                global _CENTER_ACT
                try:
                    _CENTER_LIFE["seq"] = int(_CENTER_LIFE.get("seq") or 0) + 1
                    if a:
                        _CENTER_LIFE["act"] = a[0]
                        _CENTER_ACT = a[0]
                except Exception:
                    pass

            def onActivityPaused(self, *a, **k):
                pass

            def onActivityStopped(self, *a, **k):
                pass

            def onActivitySaveInstanceState(self, *a, **k):
                pass

            def onActivityDestroyed(self, *a, **k):
                pass

            # (长注释块已移入《动漫共和国_源码注释存档.md》: 【补丁37】崩溃修复 (真机 2026-12-21 20:09): / AttributeError: 'Cb' object has no)
            def onActivityConfigurationChanged(self, *a, **k):
                pass

            def __getattr__(self, name):
                """兜底: Android 以后再加新回调, 我们没实现也不至于崩。"""
                if name.startswith("__"):
                    raise AttributeError(name)

                def _noop(*a, **k):
                    return None
                return _noop
        cb = Cb()
        _CENTER_DLG["proxies"].append(cb)
        app.registerActivityLifecycleCallbacks(cb)
        _CENTER_DLG["hooked"] = True
    except Exception as e:
        _CENTER_JAVA["detail"] = "生命周期挂钩失败: %s" % str(e)[:70]


def _center_set_mode(ext):
    """ext 里 center_ui=page|native 可以强制弹窗形态 (网页版 / 原生列表)."""
    try:
        v = str((ext or {}).get("center_ui") or "").strip().lower()
        if v in ("page", "native"):
            _CENTER_DLG["force_mode"] = v
    except Exception:
        pass


def _center_build_any(jclass, dynamic_proxy, act, title="🌸 星光中心"):
    """按当前模式建窗: 网页版 (官网风页面) 或 原生按钮列表."""
    if _CENTER_DLG.get("mode") == "page":
        try:
            if _center_build_page(jclass, dynamic_proxy, act, title):
                return True
        except Exception as e:
            _CENTER_JAVA["detail"] = "网页版弹窗失败: %s" % str(e)[:70]
        _CENTER_DLG["mode"] = "native"
    return _center_build(jclass, dynamic_proxy, act, title)


def _center_finish_detail():
    """关掉弹窗时, 顺手把影视仓自己弹出来的占位详情页关掉 -> 直接回卡片页。 (完整版见《动漫共和国_源码注释存档.md》)"""
    try:
        cur = _center_activity()
        if cur is None:
            return False
        try:
            name = str(cur.getClass().getName() or "")
        except Exception:
            return False
        low = name.lower()
        if not ("videoactivity" in low or "detailactivity" in low
                or "vodactivity" in low):
            return False
        cur.finish()
        _log("已关闭宿主详情页: %s" % name)
        return True
    except Exception as e:
        _log("关闭详情页失败: %s" % str(e)[:80])
        return False


def _center_show_native(title="🌸 星光中心", q=""):
    """弹原生窗口. 返回 (ok, msg)。q = 页面落点 (tab/sub)。"""
    ui = _center_java()
    if ui is None:
        return False, _CENTER_JAVA["detail"]
    jclass, dynamic_proxy = ui
    act = _center_activity()
    if act is None:
        return False, "没拿到 Activity (%s)" % _CENTER_JAVA["detail"]
    _center_hook_lifecycle(jclass, dynamic_proxy, act)
    _CENTER_DLG["q"] = q or ""
    seq = int(_CENTER_LIFE.get("seq") or 0)

    # 本机服务在跑 -> 用官网风网页版弹窗; 不在 -> 退回原生按钮列表
    try:
        port = _center_start_server()
    except Exception:
        port = 0
    _CENTER_DLG["mode"] = (_CENTER_DLG.get("force_mode")
                            or ("page" if port else "native"))

    # 先弹在当前 Activity 上 (影视仓如果已经在详情页里, 这就是对的宿主)
    _center_post(lambda: _center_build_any(jclass, dynamic_proxy, act, title))

    # 影视仓跳详情页的话, 2 秒内会有新 Activity 恢复 -> 换到新 Activity 再弹一次
    def watch():
        import time as _t
        for _ in range(40):
            _t.sleep(0.05)
            if int(_CENTER_LIFE.get("seq") or 0) != seq:
                newa = _CENTER_LIFE.get("act")
                if newa is not None and newa is not act:
                    _center_post(lambda: _center_build_any(jclass, dynamic_proxy, newa, title))
                return
    threading.Thread(target=watch, daemon=True).start()
    return True, "已弹窗"


# 卡片 -> 星光中心页面里的落点 (tab / sub)
_CENTER_Q = {
    "myuko:window": "",
    "myuko:status": "",
    "myuko:coins": "task",
    "myuko:tasks": "task",
    "myuko:redeem": "redeem",
    "myuko:history": "record",
    "myuko:favs": "record",
    "myuko:login": "login",
    "myuko:reg": "login&sub=reg",
}


def _center_open_window(vid="myuko:window"):
    """点卡片: 弹星光中心窗口 (原生窗口, 不走播放器)。"""
    q = _CENTER_Q.get(vid, "")
    if vid.startswith("myuko:plan:"):
        q = "redeem"
    ok, msg = _center_show_native("🌸 星光中心", q)
    return ok, msg, ""


def _center_prewarm():
    """预热: WebView (第一次创建最慢) + 登录态 (省掉弹窗里的登录往返)。"""
    def warm_auth():
        try:
            _auth_login()
        except Exception:
            pass
    try:
        threading.Thread(target=warm_auth, daemon=True).start()
    except Exception:
        pass

    def warm_wv():
        ui = _center_java()
        if ui is None:
            return
        jclass = ui[0]
        try:
            app = jclass("android.app.ActivityThread").currentApplication()
            if app is None:
                return
            wv = jclass("android.webkit.WebView")(app)
            try:
                st = wv.getSettings()
                st.setJavaScriptEnabled(True)
                st.setDomStorageEnabled(True)
            except Exception:
                pass
            wv.loadUrl("about:blank")
            _CENTER_DLG["warm_wv"] = wv
        except Exception:
            pass
    _center_post(warm_wv)


def _center_start_server():
    """保证本机服务在跑 (网页版弹窗 + 手机浏览器都靠它), 返回端口 (0 = 没起来)."""
    try:
        p = _dm_start_server(force=True)
    except TypeError:
        p = _dm_start_server()
    except Exception:
        p = 0
    try:
        return int(p or 0)
    except Exception:
        return 0


def _center_build_page(jclass, dynamic_proxy, act, title="🌸 星光中心"):
    """原生弹窗里装官网风页面 (Dialog + WebView). (完整版见《动漫共和国_源码注释存档.md》)"""
    Window = jclass("android.view.Window")
    WM = jclass("android.view.WindowManager$LayoutParams")
    LinearLayout = jclass("android.widget.LinearLayout")
    TextView = jclass("android.widget.TextView")
    WebView = jclass("android.webkit.WebView")
    Dlg = jclass("android.app.Dialog")
    Color = jclass("android.graphics.Color")
    CD = jclass("android.graphics.drawable.ColorDrawable")
    OnClick = jclass("android.view.View$OnClickListener")
    OnDismiss = jclass("android.content.DialogInterface$OnDismissListener")

    def dp(n):
        try:
            return int(float(n) * act.getResources().getDisplayMetrics().density + 0.5)
        except Exception:
            return int(n)

    def sg(v):
        v = int(v)
        return v - 0x100000000 if v > 0x7FFFFFFF else v

    def lp(w, h, weight=0.0):
        try:
            if weight:
                return jclass("android.widget.LinearLayout$LayoutParams")(w, h, weight)
            return jclass("android.widget.LinearLayout$LayoutParams")(w, h)
        except Exception:
            return None

    url = _center_window_url(_CENTER_DLG.get("q") or "")
    # 【补丁38】窗口代数 (见 _center_build 的说明)
    _CENTER_DLG["gen"] = int(_CENTER_DLG.get("gen") or 0) + 1
    _gen = _CENTER_DLG["gen"]
    _old = _CENTER_DLG.get("dlg")
    if _old is not None:
        try:
            _old.dismiss()
        except Exception:
            pass
        _CENTER_DLG["dlg"] = None

    root = LinearLayout(act)
    root.setOrientation(1)
    root.setBackgroundColor(sg(0xFF0E1420))

    bar = LinearLayout(act)
    bar.setOrientation(0)
    bar.setGravity(16)
    bar.setPadding(dp(12), dp(4), dp(8), dp(4))
    bar.setBackgroundColor(sg(0xFF18202E))
    tv = TextView(act)
    tv.setText(title)
    tv.setTextSize(15)
    tv.setTextColor(Color.argb(242, 255, 255, 255))
    bar.addView(tv, lp(0, -2, 1.0))
    nat = TextView(act)
    nat.setText("原生功能")
    nat.setTextSize(13)
    nat.setTextColor(Color.argb(235, 255, 212, 121))
    nat.setPadding(dp(10), dp(6), dp(10), dp(6))
    bar.addView(nat, lp(-2, -2))
    close = TextView(act)
    close.setText("✕")
    close.setTextSize(20)
    close.setTextColor(Color.argb(235, 235, 248, 255))
    close.setPadding(dp(12), dp(4), dp(4), dp(4))
    bar.addView(close, lp(-2, -2))
    root.addView(bar, lp(-1, dp(42)))

    wv = _CENTER_DLG.get("warm_wv")
    _CENTER_DLG["warm_wv"] = None
    if wv is not None:
        try:
            _p = wv.getParent()
            if _p is not None:
                _p.removeView(wv)
        except Exception:
            wv = None
    if wv is None:
        wv = WebView(act)
    try:
        st = wv.getSettings()
        st.setJavaScriptEnabled(True)
        st.setDomStorageEnabled(True)
        st.setUseWideViewPort(True)
        st.setLoadWithOverviewMode(True)
        st.setSupportZoom(False)
        st.setBuiltInZoomControls(False)
    except Exception:
        pass
    try:
        wv.loadUrl(url)
    except Exception:
        return False
    _CENTER_DLG["wv"] = wv
    root.addView(wv, lp(-1, 0, 1.0))

    dlg = Dlg(act)
    try:
        dlg.requestWindowFeature(Window.FEATURE_NO_TITLE)
    except Exception:
        pass
    dlg.setCancelable(True)
    dlg.setContentView(root)

    class Click(dynamic_proxy(OnClick)):
        def onClick(self, *a, **k):
            try:
                dlg.dismiss()
            except Exception:
                pass
    cl = Click()
    _CENTER_DLG["proxies"].append(cl)
    close.setOnClickListener(cl)

    class Native(dynamic_proxy(OnClick)):
        def onClick(self, *a, **k):
            try:
                dlg.dismiss()
            except Exception:
                pass
            _CENTER_DLG["mode"] = "native"
            _center_post(lambda: _center_build(jclass, dynamic_proxy, act, title))
    nt = Native()
    _CENTER_DLG["proxies"].append(nt)
    nat.setOnClickListener(nt)

    class Dismiss(dynamic_proxy(OnDismiss)):
        def onDismiss(self, *a, **k):
            try:
                _CENTER_DLG["dlg"] = None
            except Exception:
                pass
            try:   # 【补丁38】用户手动关 -> 顺手关掉宿主的占位详情页
                if int(_CENTER_DLG.get("gen") or 0) == _gen:
                    _center_finish_detail()
            except Exception:
                pass
    dm = Dismiss()
    _CENTER_DLG["proxies"].append(dm)
    dlg.setOnDismissListener(dm)

    dlg.show()
    try:
        w = dlg.getWindow()
        if w is not None:
            w.setBackgroundDrawable(CD(sg(0xFF0E1420)))
            w.addFlags(WM.FLAG_DIM_BEHIND)
            w.setDimAmount(0.6)
            m = act.getResources().getDisplayMetrics()
            w.setLayout(int(m.widthPixels * 0.96), int(m.heightPixels * 0.92))
    except Exception:
        pass
    _CENTER_DLG["dlg"] = dlg
    _CENTER_JAVA["detail"] = "网页版弹窗 " + url
    return True


def _center_q_norm(q=""):
    """落点参数 -> 页面 query。 (完整版见《动漫共和国_源码注释存档.md》)"""
    q = str(q or "").strip()
    if not q:
        return ""
    out = []
    for part in q.replace("?", "").split("&"):
        part = part.strip()
        if not part:
            continue
        out.append(part if "=" in part else "tab=" + part)
    return "&".join(out)


def _center_window_url(q=""):
    """本机页面地址 (网页版弹窗 / 手机浏览器都走它)。q = tab/sub 落点。"""
    port = _center_start_server() or _DM_LOCAL.get("port") or _DM_PORT
    u = "http://127.0.0.1:%d/myuko/center.html" % port
    qs = _center_q_norm(q)
    if qs:
        u += "?" + qs
    return u


def _center_cards_native():
    """「🌸 登录中心」分类下的卡片。点卡片 = 弹星光中心窗口 (落到对应页签)。"""
    if not CENTER_ON:
        return []
    st = _center_status()
    coin = st.get("coinBalance") or 0
    vip = st.get("vipName") or ("未登录" if not st.get("logged") else "普通用户")
    mail = st.get("email") or "未登录"
    last = (_CENTER_LAST.get("msg")[:36] + " · ") if _CENTER_LAST.get("msg") else ""
    # 【补丁28】卡片 = 弹窗入口: 每张卡点开都弹窗, 并落到对应页签
    cards = [
        ("myuko:window", "🪟 打开星光中心", "弹窗 · 官网同款界面", ""),
        ("myuko:status", "🌟 账号状态", "%s · %s · %s金币" % (mail, vip, coin), ""),
        ("myuko:coins", "🎁 领金币与福利", "余额 %s 金币 · 进页面可领取" % coin, "task"),
        ("myuko:tasks", "📋 任务中心", "签到 / 看剧时长 / 广告任务", "task"),
        ("myuko:redeem", "💎 兑换中心", "金币换会员时长 (选套餐)", "redeem"),
        ("myuko:history", "🕘 观看记录", "与 App 同步", "record"),
        ("myuko:favs", "⭐ 我的收藏", "收藏列表", "record"),
        ("myuko:login", "🔑 登录说明", "在弹窗里直接登录", "login"),
        ("myuko:reg", "📮 注册 / 找回口令", "邮箱验证码", "login&sub=reg"),
    ]
    out = []
    for vid, name, remark, q in cards:
        out.append({"vod_id": vid, "vod_name": name, "vod_pic": _center_icon(),
                    "vod_remarks": last + remark,
                    "vod_play_from": "", "vod_play_url": ""})
    return out


def _center_plan_label(n):
    """套餐名去重: "VIP 会员 VIP 会员 3天" -> "VIP 会员 3天" """
    s2 = str(n or "").strip()
    try:
        m = re.match(r"^(.+?)\s+\1\s+(.*)$", s2)
        if m:
            return (m.group(1) + " " + m.group(2)).strip()
    except Exception:
        pass
    return s2


def _center_plan_name(pid):
    """按套餐 id 取套餐名 (给兑换卡当标题)"""
    try:
        for p in (_api_plans() or {}).get("plans") or []:
            if str(p.get("id") or "") == str(pid):
                return _center_plan_label(p.get("name") or pid)
    except Exception:
        pass
    return str(pid)


def _center_detail(vid):
    """myuko:xxx -> 影视仓原生详情页 (文本)"""
    kind, arg = "status", ""
    if isinstance(vid, str) and vid.startswith("myuko:"):
        rest = vid[6:]
        if rest.startswith("plan:"):
            kind, arg = "plan", rest[5:]
        else:
            kind = rest
    st = _center_status()
    L = []
    title = "动漫共和国 · 星光中心"
    if _CENTER_LAST.get("msg") and kind in ("status", "coins", "plan", "reg", "login"):
        _m = _CENTER_LAST["msg"]
        if len(_m) > 46:
            _m = _m[:46] + "…"
        L.append("<b>%s</b>" % _ch(_m))
        L.append("")
    if kind == "status":
        title = "账号状态"
        if st.get("logged"):
            L += ["账号: %s" % _ch(st.get("email")),
                  "会员: %s" % _ch(st.get("vipName") or "普通用户"),
                  "画质: %s" % _ch(st.get("maxQuality") or "-"),
                  "到期: %s" % _ch(_center_exp(st.get("expireTime"))),
                  "金币: %s" % _ch(st.get("coinBalance") or 0)]
        else:
            L += ["还没登录。",
                  "",
                  "影视仓里点 本站 → 站点配置, 把 ext 填成:",
                  '{"user":"你的邮箱","pass":"你的口令"}',
                  "",
                  "保存后重新进入本站, 这里就会显示会员 / 金币。",
                  "详细步骤见「🔑 登录说明」和 登录中心_使用说明.md。"]
    elif kind == "coins":
        title = "金币与福利"
        try:
            r = _api_claim()
        except Exception as e:
            r = {"success": False, "message": str(e)[:120]}
        _msg = r.get("message") or ("领取成功" if r.get("success") else "领取失败")
        if len(_msg) > 46:
            _msg = _msg[:46] + "…"
        _center_note(_msg, r.get("success") is not False)
        st2 = _center_status()
        L += ["领取结果: %s" % _ch(r.get("message") or "-"),
              "当前金币: %s" % _ch(st2.get("coinBalance") or 0),
              "",
              "金币用途: 在下面「💎 兑换」卡片里换 VIP 会员时长 (4K 就靠它)。"]
        try:
            t = _api_tasks() or {}
        except Exception:
            t = {}
        acts = t.get("activities") or []
        L.append("")
        L.append("福利活动 %d 个:" % len(acts))
        for a in acts[:14]:
            title_s = _welfare_title(a.get("title"))
            L.append("· %s · %s · %s" % (
                _ch(title_s), _ch(a.get("rewardUnit") or "奖励"),
                "已领" if a.get("claimed") else "可领"))
    elif kind == "plan":
        title = "💎 兑换 %s" % _center_plan_name(arg)
        try:
            r = _api_redeem(arg)
        except Exception as e:
            r = {"success": False, "message": str(e)[:120]}
        ok = r.get("success") is not False
        _center_note(r.get("message") or ("兑换成功" if ok else "兑换失败"), ok)
        st2 = _center_status()
        L += ["兑换结果: %s" % _ch(r.get("message") or "-"),
              "当前金币: %s" % _ch(st2.get("coinBalance") or 0),
              "会员: %s" % _ch(st2.get("vipName") or "未登录"),
              "画质: %s" % _ch(st2.get("maxQuality") or "-"),
              "",
              "兑换的是会员时长, 4K 线路需要会员才解锁。"]
    elif kind == "tasks":
        title = "任务中心"
        try:
            t = _api_tasks() or {}
        except Exception:
            t = {}
        L.append("会员: %s" % _ch(t.get("vipLabel") or "-"))
        if t.get("redeemTarget"):
            L.append("兑换目标: %s" % _ch(t.get("redeemTarget")))
        L.append("")
        for x in t.get("tasks") or []:
            k = str(x.get("kind") or "")
            if k == "签到":
                if t.get("todaySigned"):
                    note = "今日已自动签到 (连续 %s 天)" % t.get("signDays")
                else:
                    note = "源会自动签到 (每天一次, 奖励金币)"
            elif k == "看广告":
                note = "需在 App 内看广告完成(广告回执无法代劳)"
            else:
                note = "看够时长由服务端自动到账"
            L.append("· %s [%s] 奖励 %s%s · 每日 %s 次" % (
                _ch(x.get("name")), _ch(k), _ch(x.get("rewardAmount")),
                _ch(x.get("rewardUnit")), _ch(x.get("dailyLimit"))))
            L.append("   %s" % _ch(note))
            if x.get("total"):
                try:
                    pct = int(x.get("done") or 0) * 100 // int(x.get("total"))
                except Exception:
                    pct = 0
                L.append("   进度 %s (%s/%s)" % (_center_bar(pct), _ch(x.get("done")),
                                                 _ch(x.get("total"))))
        if not t.get("tasks"):
            L.append("(先登录才有任务)")
    elif kind == "history":
        title = "观看记录"
        try:
            h = _history_list(page=1, size=20) or {}
        except Exception as e:
            h = {}
            L.append("读取失败: %s" % _ch(str(e)[:100]))
        items = h.get("items") or []
        if not items:
            L.append("(还没有观看记录)")
        for x in items:
            L.append("· %s 第%s集 · %s · %s" % (
                _ch(x.get("videoName") or x.get("videoId")),
                _ch(x.get("episodeNum")), _ch(x.get("customText") or ""),
                _center_fmt_ts(x.get("lastPlayTime"))))
    elif kind == "favs":
        title = "我的收藏"
        try:
            f = _favorite_list(page=1, size=20) or {}
        except Exception as e:
            f = {}
            L.append("读取失败: %s" % _ch(str(e)[:100]))
        items = f.get("items") or []
        if not items:
            L.append("(还没有收藏)")
        for x in items:
            L.append("· %s · %s · ID %s" % (
                _ch(x.get("videoName") or x.get("targetId")),
                _ch(x.get("customText") or ""), _ch(x.get("targetId"))))
    elif kind == "login":
        title = "登录说明"
        L += ["① 登录 (影视仓自带输入框, 不需要网页)",
              "",
              "影视仓 → 设置 → 站点配置 → 找到本站 → 配置(ext) → 填:",
              '{"user":"你的邮箱","pass":"你的口令"}',
              "",
              "保存 → 重新进入本站 → 「🌟 账号状态」就能看到会员和金币。",
              "口令不想留在手机上的话, 可以只填 user, 用 refreshToken 自动续期。",
              "",
              "② 注册 / 找回口令 (用邮箱验证码, 同样不走网页)",
              "",
              "ext 里加 mail 和 code 两个字段:",
              '{"mail":"你的邮箱"}',
              "   → 重新进入本站, 源会给你发验证码(6位数字)",
              '{"mail":"你的邮箱","code":"123456"}',
              "   → 重新进入本站, 自动完成注册并登录",
              "找回口令再加一个 reset 字段和新口令:",
              '{"mail":"你的邮箱","code":"123456","reset":1,"pass":"新口令"}',
              "",
              "④ 弹窗能力: " + _center_cap_text(),
              "",
              "③ 账号文件落在你自己的手机上:",
              "/storage/emulated/0/动画/myuko_acc.json"]
    elif kind == "reg":
        title = "注册 / 找回口令"
        m = str(CENTER_MAIL or "")
        c = str(CENTER_CODE or "")
        L += ["当前 ext 里的邮箱: %s" % _ch(m or "(没填)"),
              "当前 ext 里的验证码: %s" % _ch(c or "(没填)"),
              "",
              "步骤:",
              "1) ext 填 {\"mail\":\"你的邮箱\"} → 重新进入本站 → 这里会显示验证码已发送",
              "2) 收邮件拿 6 位码 → ext 填 {\"mail\":\"...\",\"code\":\"123456\"}",
              "3) 重新进入本站 → 自动注册并登录",
              "找回口令: 再加 \"reset\":1 和 \"pass\":\"新口令\"",
              "",
              "说明: 验证码由服务端发到邮箱, 源不会伪造; 同一验证码只能用一次。"]
        if _CENTER_MAIL_SENT.get("mail"):
            L.append("")
            L.append("最近一次发信: %s" % _ch(_center_fmt_ts(_CENTER_MAIL_SENT.get("ts") * 1000)))
    else:
        L.append("未知入口")
    _eps = []
    for _i, _ln in enumerate(L):
        _t = _ln.replace("<b>", "").replace("</b>", "").strip()
        # "#" 是选集分隔符, "$" 是集名/id 分隔符, 文本里都不能有
        _t = _t.replace("#", "·").replace("$", "·")
        if _t:
            _eps.append("%s$info:%d" % (_t[:46], _i))
    vod = {
        "vod_id": str(vid),
        "vod_name": title,
        "vod_pic": _center_icon(),
        "vod_remarks": (st.get("vipName") or "未登录") + " · " + str(st.get("coinBalance") or 0) + "金币",
        "vod_content": "",
        "vod_play_from": "详情",
        "vod_play_url": "#".join(_eps),
    }
    return {"list": [vod]}


def homeContent(filter=None):
    """分类 + 筛选器 + 首页推荐。"""
    cats, filters = _categories()
    if not cats:
        cats = [{"type_id": "1", "type_name": "短剧"}]
    # 【补丁16】分类栏里加一类「登录中心」: 点进去就是登录/任务/兑换/记录
    if CENTER_ON:
        cats = list(cats) + [{"type_id": "myuko_center",
                              "type_name": "🌸 登录中心"}]
    out = {"class": cats}
    if filters:
        out["filters"] = filters
    try:
        out["list"] = _home_video()
    except Exception:
        out["list"] = []
    try:
        _cards = _center_cards_native()[:4]
    except Exception:
        _cards = []
    if _cards:
        out["list"] = list(_cards) + list(out.get("list") or [])
    return out


def _home_video():
    try:
        raw = _call("home.recommend", "POST",
                    body={"pageIndex": 1, "pageSize": 30})
    except Exception as e:
        _log("首页推荐失败: %s" % e)
        return []
    items = []
    # 服务端结构: {"guessYouLike": {"title": "猜你喜欢", "videos": [...]}}
    srcs = [raw]
    if isinstance(raw, dict):
        for k in ("guessYouLike", "recommend", "modules", "sections"):
            v = raw.get(k)
            if isinstance(v, (dict, list)):
                srcs.insert(0, v)
    got = []
    for s in srcs:
        for v in _as_list(s):
            if isinstance(v, dict):
                got.append(v)
        if got:
            break
    for v in got:
        it = _vod_item(v)
        if it:
            items.append(it)
    return items


def homeVideoContent():
    _auto_sign_in_maybe()
    return {"list": _home_video()}


def categoryContent(tid, pg="1", filter=None, extend=None):
    """分类列表。extend 里的筛选值拼到 body。"""
    _auto_sign_in_maybe()
    # 【补丁16】「登录中心」分类: 本机网页入口, 不走服务端
    if str(tid) == "myuko_center":
        _center_mail_flow()
        cards = _center_cards_native()
        return {"list": cards, "page": "1", "pagecount": 1,
                "limit": len(cards), "total": len(cards)}
    try:
        q = {"categoryId": str(tid), "pageIndex": _page_index(pg), "pageSize": 30}
        if isinstance(extend, dict):
            for k, v in extend.items():
                if v in (None, ""):
                    continue
                field = FILTER_FIELD_MAP.get(str(k))
                if field is None:
                    continue        # 未知字段别发给服务端 (会 400)
                if field == "year":
                    try:
                        v = int(str(v).strip())
                    except Exception:
                        continue
                elif field == "sort":
                    v = FILTER_SORT_MAP.get(str(v), str(v))
                    if not v:
                        continue    # 综合排序 = 不传, 用服务端默认
                q[field] = v
        raw = _call("video.categoryList", "POST", body=q)
    except Exception as e:
        _log("分类列表失败: %s" % e)
        return {"list": [], "page": str(pg)}
    items = []
    for v in _as_list(raw):
        if isinstance(v, dict):
            it = _vod_item(v)
            if it:
                items.append(it)
    out = {"list": items, "page": str(pg), "limit": 30}
    if isinstance(raw, dict):
        # 分页信息在 pageinfo 里 (实测 {"total": 1107, "pages": 222})
        pi = raw.get("pageinfo") if isinstance(raw.get("pageinfo"), dict) else {}
        total = _pick(raw, "total", "totalCount", "total_count", "totalItems")
        if total is None:
            total = pi.get("total")
        pc = _pick(raw, "pageCount", "pagecount", "pages", "totalPage", "totalPages")
        if pc is None:
            pc = pi.get("pages")
        if pc is not None:
            try:
                out["pagecount"] = int(pc)
            except Exception:
                out["pagecount"] = pc
        elif total is not None:
            try:
                t = int(total)
                out["total"] = t
                out["pagecount"] = max(1, (t + 29) // 30)
            except Exception:
                out["total"] = total
        if total is not None:
            out.setdefault("total", total)
    return out


def _quality_options(video_id, code=""):
    """取该剧的清晰度档位 (resolve/qualities) —— 服务端下发的画质档。 (完整版见《动漫共和国_源码注释存档.md》)"""
    body = {"videoId": str(video_id)}
    if code:
        body["code"] = code
    try:
        raw = _call("resolve.qualities", "POST", body=body)
    except Exception as e:
        _log("取清晰度失败: %s" % e)
        return [], {}
    inner = raw
    if isinstance(raw, dict) and isinstance(raw.get("data"), dict):
        inner = raw["data"]
    out = []
    for q in _as_list(inner):
        if isinstance(q, dict):
            out.append(q)
        elif q not in (None, ""):
            out.append({"quality": q})
    meta = {}
    if isinstance(inner, dict):
        meta = {"exchangeToken": inner.get("exchangeToken") or "",
                "expiresAt": inner.get("expiresAt"),
                "isClientParse": inner.get("isClientParse")}
    return out, meta


_XCHG_PREFIX = "xchg:"


def _xchg_token(code, num, video_id, quality, token):
    """把"兑换播放直链"需要的参数编成一段串, 放进 vod_play_url 的 url 位。 (完整版见《动漫共和国_源码注释存档.md》)"""
    parts = [_XCHG_PREFIX, str(code or ""),
             str(num if num is not None else ""), str(video_id or ""),
             str(quality or ""), str(token or "")]
    return "|".join(parts)


def _xchg_body(stamp):
    """把 _xchg_token 编出的串还原成 resolve/exchange 的请求体。"""
    if not stamp or not stamp.startswith(_XCHG_PREFIX):
        return None
    p = stamp.split("|")
    if len(p) < 6:
        return None
    body = {"videoId": p[3], "code": p[1], "quality": p[4],
            "exchangeToken": p[5], "prefetch": False}
    try:
        body["episodeNum"] = int(p[2])
    except Exception:
        body["episodeNum"] = p[2]
    return body


def _resolve_episodes(video_id, quality=None, exchange_token="", code=""):
    """取分集 (resolve/episodes)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    q = {"videoId": str(video_id)}
    if code:
        q["code"] = code      # 【实测 2026-12-20】正版通道下 episodes 也要带 code
    try:
        raw = _call("resolve.episodes", "POST", body=q)
    except Exception as e:
        _log("取分集失败: %s" % e)
        return []
    eps = []
    for e in _as_list(raw):
        if not isinstance(e, dict):
            continue
        name = str(_pick(e, "displayName", "name", "title", "episodeName") or "")
        code = str(_pick(e, "code", "sourceCode", "playerCode") or "")
        num = _pick(e, "episodeNum", "episode_num", "index", "num")
        if not name:
            name = str(num if num is not None else "")
        eps.append({
            "name": name,
            "url": "",
            "id": code,
            "code": code,
            "episodeNum": num,
            "quality": quality or "",
            "sourceId": str(_pick(e, "sourceId", "source_id") or ""),
            "headers": _pick(e, "headers", "header") or {},
        })
    return eps


def detailContent(ids):
    """详情: 每个清晰度档位做成一条 TVBox 线路 (画质 = 服务端档位)。"""
    _auto_sign_in_maybe()
    # 【补丁62】ids 可能是空 list (某些壳会这么调) -> 别 IndexError
    if isinstance(ids, (list, tuple)):
        vid = ids[0] if ids else ""
    else:
        vid = ids
    if vid is None or vid == "":
        return {"list": []}
    # 【补丁35】**所有** myuko: 卡片都弹星光中心窗口, 并落到对应页签 (_CENTER_Q)。
    #   坑: 返回的 vod_play_from / vod_play_url 必须留空 —— 影视仓看到"有选集"
    #   就会跳到它自己的详情页, 弹窗被详情页盖住, 看着像"点了没反应"
    #   (之前只有第一张 myuko:window 弹窗, 其余 8 张都走了 _center_detail)。
    if isinstance(vid, str) and vid.startswith("myuko:"):
        try:
            _ok, _msg, _url = _center_open_window(vid)
            if _ok:
                return {"list": [{
                    "vod_id": vid, "vod_name": "🪟 星光中心",
                    "vod_pic": _center_icon(),
                    "vod_remarks": "窗口已打开",
                    "vod_content": "星光中心窗口已打开, 在那个窗口里登录 / 领币 / 兑换 / 看记录。<br>"
                                   "(原生弹窗, 不是网页)",
                    "vod_play_from": "", "vod_play_url": ""}]}
            # 弹窗弹不出来时的兜底: 退回影视仓原生详情页 (至少还能看内容)
            return _center_detail(vid)
        except Exception as e:
            _log("中心详情失败: %s" % str(e)[:120])
            return {"list": []}
    # 【2026-12-21】ext 配了账号就先登录: 会员态下服务端才认这个账号的权益
    #   (不登录的话 4K 线路会被标成 [VIP], 播放时也会回 4032)
    if AUTH_USER or ACCESS_TOKEN:
        _auth_login()
    _err = ""
    try:
        raw = _call("video.detail", "POST", body={"videoId": str(vid)})
    except Exception as e:
        raw = {}
        # 【补丁62】失败原因上屏: 别给用户一张什么都没写的空白卡片
        _err = str(e)[:120]
    d = raw
    if isinstance(raw, dict) and isinstance(raw.get("video"), dict):
        d = raw["video"]
    if not isinstance(d, dict):
        d = {}
    vod = {
        "vod_id": str(vid),
        "vod_name": str(_pick(d, "title", "name", "videoName") or ""),
        "vod_pic": _pic(_pick(d, "cover", "coverUrl", "image", "poster")),
        "vod_content": str(_pick(d, "description", "desc", "intro", "blurb") or ""),
        "vod_remarks": str(_pick(d, "remark", "subtitle", "totalEpisode",
                                  "totalEpisodes", "currentEpisodes") or "")
        + ("(上游播放线路不可用)" if _OFFLINE_VERDICT[0] else "")
        + ("(拉取失败: %s)" % _err if _err else ""),
        "vod_year": str(_pick(d, "year", "releaseYear") or ""),
        "vod_area": str(_pick(d, "area", "region") or ""),
        "vod_class": str(_pick(d, "categoryName", "typeName") or ""),
        "vod_actor": str(_pick(d, "actor", "actors") or ""),
        "vod_director": str(_pick(d, "director") or ""),
    }
    # 【补丁14 2026-12-21】App 打开详情页会顺手打一次 viewerCount (GET), 展示"X 人在看"。
    #   只读接口, 不碰任何权益; 补上以后流量形态与 App 一致。
    try:
        _vc = _call("video.viewerCount", "GET",
                    path="/api/v1/app/client/video/%s/viewerCount" % vid,
                    query={"videoId": str(vid)}) or {}
        _vn = _pick(_vc, "viewerCount", "count", "value")
        if _vn:
            vod["vod_remarks"] = ("%s · %s人在看"
                                 % (vod["vod_remarks"], _vn)).strip(" ·")
    except Exception:
        pass

    froms, urls = [], []
    # 【实测 2026-12-20】正版通道下 resolve/* 必须带 code (播放线路),
    #   取自 video.detail 的 player[].playerCode (如 "cn")。
    # 【补丁65 2026-12-23】播放通道**全部**出线路(原来只取 player 列表的第一条)
    #   站方 detail.player 是**多条**通道: 日语(newup-jp) / 国语(cn) / 英语(en)…
    #   实测: "剧场版 鬼灭之刃 无限城篇" = 日语 + 国语; "疯狂动物城2" = 国语 + 英语;
    #   原来只取第一条 -> 多通道的片子在壳子里只有一条线(另一语言直接没了)。
    #   现在: 每个通道 × 每个清晰度档位 = 一条线路, 多通道时线路名带通道名。
    _pl = _pick(d, "player", "players", "playerList")
    _players = []
    for _p in (_pl if isinstance(_pl, list) else []):
        if isinstance(_p, dict):
            _c = _pick(_p, "playerCode", "code", "player_code")
            if _c and str(_c) not in [x[0] for x in _players]:
                _players.append((str(_c),
                                 str(_pick(_p, "playerName", "name", "player_name") or _c)))
    if not _players:
        _players = [(str(_pick(d, "playerCode") or DEFAULT_PLAYER_CODE), "")]
    _multi = len(_players) > 1
    for pcode, pname in _players:
        quals, meta = _quality_options(vid, pcode)
        if not quals:
            quals = [{"quality": DEFAULT_QUALITY or "auto"}]
        etoken = meta.get("exchangeToken") or ""
        # ext 指定了默认清晰度 -> 只出这一档 (按 quality key 或中文档位名匹配)
        if DEFAULT_QUALITY:
            picked = [q for q in quals
                      if DEFAULT_QUALITY in (str(_quality_key(q)), str(_quality_label(q)))]
            if picked:
                quals = picked
            else:
                _log("ext 指定的清晰度 %s 不在服务端档位里, 仍展示全部: %s"
                     % (DEFAULT_QUALITY, [_quality_label(q) for q in quals]))
        eps_all = _resolve_episodes(vid, None, etoken, pcode)
        for q in quals:
            label = _quality_label(q)
            key = _quality_key(q)
            vip = _quality_vip(q)
            eps = []
            for e in eps_all:
                e = dict(e)
                e["url"] = _xchg_token(e.get("code"), e.get("episodeNum"), vid,
                                       key, etoken)
                eps.append(e)
            if not eps:
                if not vip:
                    continue
                eps = [{"name": "%s(需会员)" % label, "url": "", "id": "", "vip": True}]
            # 多通道时线路名带通道名(国语/日语/英语), 单通道保持原样(不改老习惯)
            flag = label
            if _multi and pname:
                flag = "%s %s" % (pname, label)
            if vip:
                flag = flag + "[VIP]"
            froms.append(flag)
            for e in eps:
                _DM_REG["%s$%s" % (e["name"], e["url"])] = {
                    "vid": str(vid), "eid": e.get("id") or "",
                    "sourceId": e.get("sourceId") or "",
                    "url": e["url"], "name": e["name"], "vip": bool(e.get("vip")),
                    # 弹幕按集取: episodeNum(服务端集号) + playerName(线路码)
                    "episodeNum": e.get("episodeNum"),
                    "playerName": pcode}
            urls.append("#".join("%s$%s" % (e["name"], e["url"]) for e in eps))
            _SRC_BY_FLAG[flag] = key
    if froms:
        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
    # 【新增 2026-12-20】详情页就把第 1 集的弹幕预热掉:
    #   播放器点播放 -> playerContent -> 立刻取弹幕, 此时是**秒回**;
    #   否则首次要等 3~8 秒, 有的播放器等不及就当"没有弹幕"。
    if _DM_PREFETCH and urls:
        try:
            _first = urls[0].split("#")[0]
            if "$" in _first:
                _dm_prefetch(str(vid), _first.split("$", 1)[1])
        except Exception:
            pass
    return {"list": [vod]}


def searchContent(key, quick="", pg="1"):
    """搜索。"""
    try:
        raw = _call("video.search", "POST",
                    body={"keyword": key, "pageIndex": _page_index(pg),
                          "pageSize": 30})
    except Exception as e:
        _log("搜索失败: %s" % e)
        return {"list": [], "page": str(pg)}
    items = []
    for v in _as_list(raw):
        if isinstance(v, dict):
            it = _vod_item(v)
            if it:
                items.append(it)
    out = {"list": items, "page": str(pg)}
    if isinstance(raw, dict):
        pi = raw.get("pageinfo") if isinstance(raw.get("pageinfo"), dict) else {}
        try:
            out["pagecount"] = int(pi.get("pages") or 0) or None
        except Exception:
            out["pagecount"] = None
        try:
            out["total"] = int(pi.get("total") or 0) or None
        except Exception:
            out["total"] = None
    return out


def _split_flag_id(flag, id):
    """线路名 -> (qualityKey, 分集串)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    # 【补丁62】flag/id 可能是 list/None/数字 (壳的怪调用) -> 别 TypeError
    src = flag if isinstance(flag, str) else ("" if flag is None else str(flag))
    ep = id if isinstance(id, str) else ("" if id is None else str(id))
    if "|" in src:
        return src.rsplit("|", 1)[-1], ep
    return _SRC_BY_FLAG.get(src, ""), ep


def isVideoFormat(url):
    return bool(url) and bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts)(?:\?|$)", url or "", re.I))


def manualVideoCheck():
    return True


def _is_announce(url):
    """是不是官方公告片地址 (服务端把播放地址降级时给的那个固定 URL)。"""
    if not url:
        return False
    u = str(url)
    return any(h in u for h in ANNOUNCE_URL_HINTS)


def _rotate_device_id():
    """换一个 device-id (等价于"换台设备"), 绕开服务端对某个 id 的风控降级。"""
    global DEVICE_ID
    DEVICE_ID = "%016x" % random.getrandbits(64)
    _log("已切换 device-id: %s" % DEVICE_ID)
    return DEVICE_ID


def _mint_token(video_id, code="", episode_num=None):
    """取 resolve/qualities: 真实档位 + 兑换凭证 (exchangeToken, 5 分钟有效)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    body = {"videoId": str(video_id)}
    if code:
        body["code"] = code
    if episode_num not in (None, ""):
        body["episodeNum"] = episode_num
    try:
        raw = _call("resolve.qualities", "POST", body=body)
    except Exception as e:
        _log("取播放凭证失败: %s" % e)
        return "", []
    inner = raw
    if isinstance(raw, dict) and isinstance(raw.get("data"), dict):
        inner = raw["data"]
    quals = []
    for q in _as_list(inner):
        if isinstance(q, dict):
            quals.append(q)
    token = ""
    if isinstance(inner, dict):
        token = str(inner.get("exchangeToken") or "")
    return token, quals


def _resolve_play_url(video_id, code, episode_num, quality="", ad_token=""):
    """完整换正片直链: qualities(带 code) -> exchange(带 code+凭证+prefetch=false)。

    服务端若把地址降级成官方公告片 (设备被风控), 换一个 device-id 重取凭证再换。
    """
    q = str(code or DEFAULT_PLAYER_CODE)
    if episode_num in (None, ""):
        episode_num = 1
    for _attempt in (0, 1):
        token, quals = _mint_token(video_id, q, episode_num)
        if not token:
            return ""
        use_q = str(quality or "")
        if not use_q and quals:
            use_q = str(_pick(quals[0], "quality") or "")
        body = {"videoId": str(video_id), "code": q,
                "episodeNum": episode_num, "quality": use_q,
                "exchangeToken": token, "prefetch": False}
        if AD_TOKEN:
            body["adToken"] = AD_TOKEN
        if ad_token:
            body["adToken"] = ad_token
        if PLAYBACK_CAPS:
            body["caps"] = PLAYBACK_CAPS
        if PLAYBACK_SCENE:
            body["playbackScene"] = PLAYBACK_SCENE
        try:
            raw = _call("resolve.exchange", "POST", body=body)
        except Exception as e:
            _log("播放地址兑换失败: %s" % e)
            _msg = str(e)
            if ("4032" in _msg or "会员" in _msg):
                VIP_GATE[(str(video_id), str(use_q))] = True
                VIP_GATE[(str(video_id), str(quality or ""))] = True
                _log("该档位是会员专属 (服务端 4032): %s" % use_q)
            return ""
        got = _pick(raw, "playUrl", "url", "parsed_url")
        if not got:
            return ""
        if not _is_announce(got) or not UPSTREAM_OFFLINE_PROBE:
            return str(got)
        _log("服务端下发官方公告片 (设备被风控), 换 device-id 重试: %s" % got)
        _rotate_device_id()
    return ""


def _note_upstream_offline(video_id, episode, url):
    """记录公告片地址: 出现即判定"被服务端降级", 供详情页备注用。"""
    if not url or not _is_announce(url):
        return False
    key = (str(video_id or ""), str(episode or ""))
    seen = _OFFLINE_SEEN.setdefault(str(url), set())
    seen.add(key)
    if not _OFFLINE_VERDICT[0]:
        _OFFLINE_VERDICT[0] = True
        _log("服务端把播放地址降级成官方公告片 (设备被风控)")
    return True


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
VIP_GATE = {}          # (videoId, quality) -> True (服务端判定该档要会员)
AD_TOKEN = ""          # ext ad_token: App 抓包里的广告凭证
PLAYBACK_CAPS = ""     # ext playback_caps: 客户端能力声明 (如 "4k,hdr")
PLAYBACK_SCENE = ""    # ext playback_scene: 播放场景
VIP_NOTICE = ("该清晰度是会员专属档位 (服务端 code=4032)。影视仓里在站点 ext 填会员账号"
              "(user/pass), 源会自己走「福利中心领会员」换 4K (不需要广告平台); "
              "也可以填 token 或 ad_token, 否则只能看 1080P 线路。")


# (长注释块已移入《动漫共和国_源码注释存档.md》: ======================================================================)
AUTH_USER = ""            # ext user/email/account: 登录账号 (邮箱)
AUTH_PASS = ""            # ext pass/password
AUTH_ACCOUNT_TYPE = "email"
AD_TASK = "watch_ad_vip"  # ext ad_task: 看广告领会员的任务码 (2026-12-20 实测)
AD_TASK_ID = ""          # ext ad_task_id: 手动指定任务 id (一般不用)
AUTH_PUBKEY = ""          # 服务器公钥缓存
AUTH_REFRESH = ""         # refreshToken
AUTH_EXPIRE = 0            # access token 到期时间戳
AD_UNLOCK = False         # 【补丁67】**永久关闭, 没有任何开关能打开它**。
                          # 理由: 伪造广告上报=广告欺诈(会被风控), 而且实测站方广告链
                          # 服务端根本走不通 (claimReward 恒 pending), 开了纯副作用。
WELFARE_UNLOCK = True    # 福利中心领会员换 4K (常开)
# 【补丁66】领取类动作的"不像脚本"节流: 一次只领一条 + 最小间隔 + 当天不重复
WELFARE_MIN_GAP = 60      # 两次福利领取之间的最小间隔(秒)
_WELFARE_LAST = [0.0]     # 上次领取时间戳
_WELFARE_DAY = [""]       # 上次领取的日期(当天不再领)
AUTO_REDEEM = False       # 金币够就自动兑换会员(默认关; ext {"auto_redeem": true})
_REDEEM_DAY = [""]        # 上次自动兑换的日期
# 【补丁68】站方公告兑换码(卡密) -> 直接换会员(SVIP 7天) -> 4K
CARD_KEY = ""            # ext card_key: 手动指定一个兑换码
_CARD_DAY = [""]         # 上次用 ext 卡密的日子(一天一次)
_CODE_DAY = [""]         # 上次扫公告的日子(一天一次)
_CODES_USED = {}          # 已经试过的公告兑换码 -> 1 (本机记账, 不重复试)


def _der_tlv(buf, pos):
    """DER 读一个 TLV -> (tag, content, next_pos)。"""
    tag = buf[pos]
    pos += 1
    ln = buf[pos]
    pos += 1
    if ln & 0x80:
        nb = ln & 0x7F
        ln = int.from_bytes(buf[pos:pos + nb], "big")
        pos += nb
    return tag, buf[pos:pos + ln], pos + ln


def _rsa_pub_from_pem(pem):
    """PEM 公钥 -> (n, e)。"""
    import base64 as _b64
    raw = "".join(l.strip() for l in str(pem).splitlines()
                  if l.strip() and not l.strip().startswith("-----"))
    der = _b64.b64decode(raw)
    _, seq, _ = _der_tlv(der, 0)              # SubjectPublicKeyInfo
    p = 0
    _, _alg, p = _der_tlv(seq, p)              # AlgorithmIdentifier
    _, bits, p = _der_tlv(seq, p)              # BIT STRING
    _, rsa, _ = _der_tlv(bits[1:], 0)          # RSAPublicKey
    q = 0
    _, nb, q = _der_tlv(rsa, q)                # modulus
    _, eb, q = _der_tlv(rsa, q)                # exponent
    return int.from_bytes(nb, "big"), int.from_bytes(eb, "big")


def _rsa_pkcs1v15_encrypt_b64(text, pem):
    """纯标准库 RSA/PKCS1v15 加密 -> base64 (不依赖 pycryptodome/cryptography)。"""
    import base64 as _b64
    n, e = _rsa_pub_from_pem(pem)
    k = (n.bit_length() + 7) // 8
    m = text.encode("utf-8") if isinstance(text, str) else bytes(text)
    if len(m) > k - 11:
        raise ValueError("密码太长")
    need = k - 3 - len(m)
    ps = bytearray()
    while len(ps) < need:
        for b in os.urandom(need):
            if b:
                ps.append(b)
            if len(ps) >= need:
                break
    em = b"\x00\x02" + bytes(ps) + b"\x00" + m
    c = pow(int.from_bytes(em, "big"), e, n)
    return _b64.b64encode(c.to_bytes(k, "big")).decode("ascii")


def _auth_pubkey():
    """取服务器 RSA 公钥 (缓存)。"""
    global AUTH_PUBKEY
    if AUTH_PUBKEY:
        return AUTH_PUBKEY
    try:
        r = _call("auth.encryptKey", "GET", path="/api/v1/user/encrypt-key")
    except Exception as e:
        _log("取登录公钥失败: %s" % str(e)[:120])
        return ""
    AUTH_PUBKEY = str((r or {}).get("publicKey") or "")
    return AUTH_PUBKEY


def _auth_login(force=False):
    """拿登录态 (access token) —— 带锁, 防止并发请求重复登录。 (完整版见《动漫共和国_源码注释存档.md》)"""
    with _AUTH_LOCK:
        return _auth_login_impl(force)


def _auth_login_impl(force=False):
    """拿登录态 (access token)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global ACCESS_TOKEN, AUTH_REFRESH, AUTH_EXPIRE, AUTH_USER, AUTH_PASS
    now_ms = int(time.time() * 1000)
    if (not force and ACCESS_TOKEN and AUTH_EXPIRE
            and AUTH_EXPIRE > now_ms + 60000):
        return ACCESS_TOKEN
    d = _acc_load()
    if not AUTH_USER and d.get("account"):
        AUTH_USER = str(d.get("account"))
    if not AUTH_PASS and d.get("password"):
        AUTH_PASS = str(d.get("password"))
    if not force and not ACCESS_TOKEN:
        if _acc_token_valid(d):
            ACCESS_TOKEN = str(d.get("token") or "")
            try:
                AUTH_EXPIRE = int(d.get("expire") or 0)
            except Exception:
                AUTH_EXPIRE = 0
            AUTH_REFRESH = str(d.get("refresh") or "")
            _log("复用本机登录态 (token 未过期)")
            return ACCESS_TOKEN
        if _acc_refresh():
            _log("已用 refreshToken 续期登录态")
            return ACCESS_TOKEN
    if not AUTH_USER or not AUTH_PASS:
        return ""
    pem = _auth_pubkey()
    if not pem:
        return ""
    try:
        enc = _rsa_pkcs1v15_encrypt_b64(AUTH_PASS, pem)
    except Exception as e:
        _log("密码加密失败: %s" % str(e)[:120])
        return ""
    body = {"account": AUTH_USER, "accountType": AUTH_ACCOUNT_TYPE,
            "password": enc}
    body.update(_api_device_fields())   # 设备字段和 App 完全一致 (见逆向结论 24)
    try:
        r = _call("auth.login", "POST", body=body)
    except Exception as e:
        _log("登录失败: %s" % str(e)[:140])
        return ""
    r = r or {}
    tok = str(r.get("token") or "")
    if not tok:
        _log("登录没拿到 token: %s" % str(r.get("message") or r)[:140])
        return ""
    ACCESS_TOKEN = tok
    AUTH_REFRESH = str(r.get("refreshToken") or "")
    try:
        AUTH_EXPIRE = int(r.get("expireTime") or 0)
    except Exception:
        AUTH_EXPIRE = 0
    try:
        _rexp = int(r.get("refreshExpireTime") or 0)
    except Exception:
        _rexp = 0
    _acc_set(account=AUTH_USER, password=AUTH_PASS, token=tok,
             expire=AUTH_EXPIRE, refresh=AUTH_REFRESH,
             refresh_expire=_rexp)
    usr = r.get("user") or {}
    _log("登录成功: %s" % (usr if isinstance(usr, dict) else usr))
    return ACCESS_TOKEN

def _vip_state():
    """当前会员状态 (游客/未登录返回 {}): vipName / maxQuality / expireTime。"""
    try:
        return _call("vip.info", "POST", body={}) or {}
    except Exception as e:
        _log("会员状态拉取失败: %s" % str(e)[:120])
        return {}


_SIGN_DAY = [""]        # 已经签到成功的日期 (YYYY-MM-DD)
_SIGN_TS = [0.0]          # 上次尝试时间戳 (失败重试节流 5 分钟)


def _auto_sign_in():
    """每日签到 (对标「山楂/秒看」的通行证机制)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    day = time.strftime("%Y-%m-%d")
    if _SIGN_DAY[0] == day:
        return 0
    now = time.time()
    if (now - _SIGN_TS[0]) < 300:
        return 0
    _SIGN_TS[0] = now
    try:
        if not _auth_login():
            return 0
        r = _call("vip.signIn", "POST", body={}) or {}
    except Exception as e:
        msg = str(e)
        if "已经签过" in msg or "已签到" in msg:
            _SIGN_DAY[0] = day
            return 0
        _log("每日签到失败: %s" % msg[:120])
        return 0
    _SIGN_DAY[0] = day
    try:
        coin = int(r.get("coinReward") or 0)
    except Exception:
        coin = 0
    if coin:
        _log("每日签到: +%d 金币 (连续 %s 天, 余额 %s)"
             % (coin, r.get("continuousSignDays"), r.get("coinBalance")))
    return coin


def _auto_sign_in_maybe():
    """后台线程做每日签到 (不阻塞源响应)。"""
    try:
        import threading
        threading.Thread(target=_auto_sign_in, daemon=True).start()
    except Exception:
        pass


def _welfare_unlock_vip(max_claims=1):
    """福利中心领会员 -> 解锁 4K (实测 2026-12-21 可行, **不依赖广告平台**)。

    【补丁66 2026-12-23】**一次只领一条**, 不再批量领:
      站方风控会把「脚本批量领取福利活动奖励」判成作弊, 会员时长和金币直接收回
      (2026-12-23 用户实测收到《福利活动奖励收回通知》)。
      原实现一次最多连领 20 条 —— 正是被风控抓到的形态。
      现在: 每次调用最多领 1 条, 两次领取间隔 >= WELFARE_MIN_GAP 秒,
      当天领过就不再领; 领完立即复查会员状态。
    (完整版见《动漫共和国_源码注释存档.md》)
    """
    if not WELFARE_UNLOCK:
        return False, ""
    if not _auth_login():
        _log("领福利要登录态: ext 里填 user/pass 或 token")
        return False, ""
    st = _vip_state()
    if st.get("isVip") or str(st.get("maxQuality") or "") == "4k":
        return True, str(st.get("expireTime") or "")
    day = time.strftime("%Y-%m-%d")
    if _WELFARE_DAY[0] == day:
        _log("福利今天已经领过了(不重复领, 防批量领取特征)")
        return False, ""
    if time.time() - _WELFARE_LAST[0] < WELFARE_MIN_GAP:
        _log("距上次领取不到 %ds, 这次不领(防批量领取特征)" % WELFARE_MIN_GAP)
        return False, ""
    try:
        hub = _call("welfare.hub", "POST", body={}) or {}
    except Exception as e:
        _log("福利中心拉取失败: %s" % str(e)[:120])
        return False, ""
    acts = []
    for a in (hub.get("activities") or []):
        if not isinstance(a, dict):
            continue
        try:
            rt = int(a.get("rewardType") or 0)
        except Exception:
            continue
        if rt == 2 and a.get("id"):
            # 服务端已标记领过的跳过(claimed/claimedToday/status)
            if str(a.get("claimed") or a.get("claimedToday") or "") in ("1", "true", "True"):
                continue
            if str(a.get("status") or "") in ("2", "claimed", "received"):
                continue
            # 本地记账: 这个活动今天已经领过就别再领(与弹窗按钮同一套账)
            if _claim_done(str(a.get("id"))):
                continue
            acts.append(a)
    if not acts:
        _log("福利中心没有可领的会员活动(今天没有新的)")
        return False, ""
    got = 0
    for a in acts[:max(1, int(max_claims or 1))]:
        try:
            r = _call("welfare.claim", "POST",
                        body={"activityId": str(a.get("id"))}) or {}
            got += 1
            _WELFARE_LAST[0] = time.time()
            _WELFARE_DAY[0] = day
            try:
                _claim_mark(str(a.get("id")))
            except Exception:
                pass
            _log("领福利 %-16s -> %s" % (a.get("title"), r.get("message")))
        except Exception as e:
            _log("领福利 %s 失败: %s" % (a.get("title"), str(e)[:110]))
            break
    st = _vip_state()
    ok = bool(st.get("isVip")) or str(st.get("maxQuality") or "") == "4k"
    _log("会员状态: %s / maxQuality=%s / 到期=%s" %
          (st.get("vipName"), st.get("maxQuality"), st.get("expireTime")))
    return ok, str(st.get("expireTime") or "")


def _vip_task_info(task_code=None):
    """从会员任务中心取任务 id (complete 接口只认 taskId)。"""
    task_code = task_code or AD_TASK
    tid = AD_TASK_ID
    try:
        lst = _call("vip.taskList", "POST", body={})
    except Exception as e:
        _log("会员任务列表拉取失败: %s" % str(e)[:120])
        return tid
    for t in ((lst or {}).get("tasks") or []):
        if not isinstance(t, dict):
            continue
        if str(t.get("taskCode") or "") == task_code:
            tid = str(t.get("id") or tid)
            _log("会员任务: %s (%s), 每天 %s 次" % (task_code, t.get("name"),
                                                t.get("dailyLimit")))
            break
    if not tid:
        _log("会员任务表里没有 taskCode=%s" % task_code)
    return tid


def _ad_open_session(task_code=None, slot="task_reward"):
    """开一个激励视频会话 -> (nonce, signature)。"""
    task_code = task_code or AD_TASK
    try:
        pr = _call("ad.prepareRewardSession", "POST",
                   body={"slotCode": slot, "taskCode": task_code,
                         "isVertical": False})
    except Exception as e:
        _log("广告会话准备失败: %s" % str(e)[:120])
        return "", ""
    pr = pr or {}
    return str(pr.get("nonce") or ""), str(pr.get("signature") or "")


def _ad_report_complete(nonce, signature="", slot="task_reward"):
    """上报「广告看完了」。广告位 s2sVerify=false, 服务端不二次核验。"""
    if not nonce:
        return False
    try:
        _call("ad.reportEvent", "POST",
              body={"slotCode": slot, "nonce": nonce, "signature": signature,
                    "eventType": "complete", "duration": 15000,
                    "clientTs": int(time.time() * 1000),
                    "extra": "{}", "adv": "{}"})
        return True
    except Exception as e:
        _log("广告事件上报失败: %s" % str(e)[:120])
        return False


def _ad_claim(nonce, task_code=None, slot="task_reward"):
    """领广告奖励 -> adToken (单集 4K 解锁凭证)。"""
    task_code = task_code or AD_TASK
    if not nonce:
        return ""
    try:
        cr = _call("ad.claimReward", "POST",
                   body={"slotCode": slot, "taskCode": task_code,
                         "nonce": nonce})
    except Exception as e:
        _log("广告领奖失败: %s" % str(e)[:140])
        return ""
    cr = cr or {}
    at = str(cr.get("adToken") or "")
    _log("广告领奖: status=%s adToken=%s" % (cr.get("status"), at[:16] or "(空)"))
    return at


def _vip_task_complete(task_id, task_code, nonce):
    """提交会员任务 -> 服务端发会员时长。返回 (ok, 回包/错误文本)。"""
    try:
        r = _call("vip.taskComplete", "POST",
                  body={"taskId": str(task_id), "taskCode": str(task_code),
                        "nonce": str(nonce)})
        _log("会员任务完成: %s" % str(r)[:220])
        return True, str(r)[:220]
    except Exception as e:
        _log("会员任务提交失败: %s" % str(e)[:220])
        return False, str(e)[:220]


def _vip_unlock_by_ad(task_code=None):
    """App 自己的 4K 解锁链: 看广告领会员 -> 发 SVIP 时长 -> 4K 门槛自动满足。 (完整版见《动漫共和国_源码注释存档.md》)"""
    task_code = task_code or AD_TASK
    if not AD_UNLOCK:
        return False, ""
    if not _auth_login():
        _log("看广告领会员要登录态: ext 里填 user/pass 或 token")
        return False, ""
    tid = _vip_task_info(task_code)
    if not tid:
        return False, ""
    # 【补丁66 2026-12-23】**只做一次**: 一个会话 + 一次上报 + 一次提交。
    #   原实现失败会重开新会话连打 3 次 —— 那是明显的脚本特征, 容易被风控盯上。
    nonce, sig = _ad_open_session(task_code)
    if not nonce:
        return False, ""
    _ad_report_complete(nonce, sig)
    ok, _txt = _vip_task_complete(tid, task_code, nonce)
    ad_token = ""
    if not ok:
        # 领奖再提交(顺序 2), 同样只试一次。
        # 【补丁66】只有**真的领到 adToken** 才再提交一次 —— 服务端若回 pending
        #   (等待广告平台确认), 再提交一次的结果完全一样, 纯属多打一次请求,
        #   白白多一个脚本特征。
        ad_token = _ad_claim(nonce, task_code)
        if ad_token:
            ok, _txt = _vip_task_complete(tid, task_code, nonce)
    return ok, ad_token


def _center_result(url):
    """本机页面 (登录中心) -> 让影视仓用 WebView 打开。 (完整版见《动漫共和国_源码注释存档.md》)"""
    out = {"parse": 1, "jx": 0, "url": url,
           "header": {"User-Agent": APP_UA},
           "format": "text/html",
           "desc": "动漫共和国 · 星光中心"}
    if not CENTER_PARSE:
        out["parse"] = 0
        out.pop("format", None)
    if CENTER_PLAYURL:
        out["playUrl"] = CENTER_PLAYURL
    return out


def _play_inner(quality, ep):
    """把分集串还原成播放地址。 (完整版见《动漫共和国_源码注释存档.md》)"""
    # 【2026-12-21】播放前必须带登录态: 会员账号的权益是按 token 判的
    if AUTH_USER or ACCESS_TOKEN:
        _auth_login()
    if not ep:
        return {"parse": 0, "url": "", "header": {}}
    parts = ep.split("$", 1)
    url = parts[1] if len(parts) > 1 else parts[0]
    headers = {}
    if not url:
        # 会员专属档位的占位分集: 明确回报原因, 不要黑屏
        msg = "该清晰度需要会员; 请在影视仓站点 ext 里配置账号/token"
        return {"parse": 0, "url": "", "header": headers, "error": msg, "msg": msg}
    if url.startswith("http://127.0.0.1") and "/myuko/" in url:
        return _center_result(url)
    if url.startswith("http"):
        return {"parse": 0, "url": url, "header": headers}
    body = _xchg_body(url)
    if body:
        got = _resolve_play_url(body.get("videoId"), body.get("code"),
                                body.get("episodeNum"), body.get("quality"))
        if got:
            return {"parse": 0, "url": got, "header": headers}
        # 【修 2026-12-20】会员门槛要在这里判: _resolve_play_url 拿到
        #   code=4032 时会置 VIP_GATE 并返回空串, 所以必须在"没拿到直链"时判;
        #   之前放在 got 分支里永远走不到 -> 4K 线路返回一串 xchg 垃圾, 黑屏。
        _vq = str(body.get("quality") or "")
        _vid = str(body.get("videoId") or "")
        if VIP_GATE.get((_vid, _vq)) or VIP_GATE.get((_vid, "")):
            # 【2026-12-21】4K 闸门 = 账号等级, 三条路依次试:
            #   a) 已经是会员 (maxQuality=4k) -> 直接重换
            #   b) 福利中心领会员 (实测可行, 不依赖广告平台)
            #   c) 看广告领会员 (要广告平台 s2s 确认, 常常被卡)
            _code = body.get("code")
            _ep = body.get("episodeNum")
            _st = _vip_state()
            if _st.get("isVip") or str(_st.get("maxQuality") or "") == "4k":
                got = _resolve_play_url(_vid, _code, _ep, _vq)
                if got:
                    return {"parse": 0, "url": got, "header": headers,
                            "msg": "4K 已解锁(会员态)"}
            # 【补丁66】金币够就自动换一次会员(默认关) —— 走购买, 不受"福利收回"影响
            _rok, _rmsg = _auto_redeem_once()
            if _rok:
                got = _resolve_play_url(_vid, _code, _ep, _vq)
                if got:
                    return {"parse": 0, "url": got, "header": headers,
                            "msg": "会员已自动兑换并解锁"}
            # 【补丁68】站方公告兑换码 (公开活动码) -> 换到就是 SVIP -> 4K
            _pk, _ = _pickup_codes()
            if _pk:
                got = _resolve_play_url(_vid, _code, _ep, _vq)
                if got:
                    return {"parse": 0, "url": got, "header": headers,
                            "msg": "4K 已用站方公告兑换码解锁"}
            _ok, _exp = _welfare_unlock_vip()
            if _ok:
                got = _resolve_play_url(_vid, _code, _ep, _vq)
                if got:
                    return {"parse": 0, "url": got, "header": headers,
                            "msg": "4K 已解锁(福利中心领会员, 到期 %s)" % _exp}
            _ok2, _at = _vip_unlock_by_ad()
            if _ok2:
                got = _resolve_play_url(_vid, _code, _ep, _vq)
                if got:
                    return {"parse": 0, "url": got, "header": headers,
                            "msg": "4K 已用广告解锁 (看广告领会员)"}
                if _at:
                    got = _resolve_play_url(_vid, _code, _ep, _vq, ad_token=_at)
                    if got:
                        return {"parse": 0, "url": got, "header": headers,
                                "msg": "4K 已用广告解锁"}
            return {"parse": 0, "url": "", "header": headers,
                    "error": VIP_NOTICE, "msg": VIP_NOTICE}
        # 兜底: 直接用详情页时代币再换一次 (凭证过期/设备被标记时可能失败)
        try:
            raw = _call("resolve.exchange", "POST", body=body)
            got = _pick(raw, "playUrl", "url", "parsed_url")
            if got:
                url = str(got)
                if _note_upstream_offline(body.get("videoId"),
                                          body.get("episodeNum"), url):
                    return {"parse": 0, "url": "", "header": headers,
                            "error": OFFLINE_NOTICE, "msg": OFFLINE_NOTICE}
                return {"parse": 0, "url": url, "header": headers}
        except Exception as e:
            _log("播放地址兑换失败: %s" % e)
    try:
        raw = _call("resolve.exchange", "POST",
                    body={"quality": quality, "target": url})
        got = _pick(raw, "url", "playUrl", "parsed_url")
        if got:
            return {"parse": 0, "url": str(got), "header": headers}
    except Exception as e:
        _log("播放地址兑换失败: %s" % e)
    return {"parse": 0, "url": url, "header": headers}


def _play(quality, ep):
    """播放入口: 拿到直链后再挂上弹幕地址。"""
    res = _play_inner(quality, ep)
    if res.get("url"):
        # 与 App 同一个上报接口: 影视仓看过什么, App 历史记录里就有
        try:
            _history_upload_from_ep(ep)
        except Exception as e:
            _log("观看记录上报失败: %s" % str(e)[:100])
    try:
        res.update(_dm_payload(ep))
    except Exception as e:
        _log("弹幕挂载失败: %s" % e)
    return res


def playerContent(quan, flag, id):
    """老式模块级入口: playerContent(quan, flag, id)。"""
    _auto_sign_in_maybe()
    quality, ep = _split_flag_id(flag, id)
    return _play(quality, ep)


def destroy():
    """影视仓卸下源时调用: 关掉本机弹幕路由, 避免线程/端口泄漏。"""
    global _DM_SRV
    srv = _DM_SRV
    _DM_SRV = None
    if srv is not None:
        try:
            srv.shutdown()
        except Exception:
            pass
        try:
            srv.server_close()
        except Exception:
            pass
        _log("弹幕路由已关闭")


# (长注释块已移入《动漫共和国_源码注释存档.md》: ----------------------------------------------------------------------)
_DM_ENABLED = True
_DM_PORT = 9979
_DM_LOCAL = {"port": 0}
_DM_SRV = None
_DM_CACHE = {}          # key -> {"items": [...], "t": ts, "err": ""}
_DM_WARM = {}           # 预热缓冲: 后台先取回来的弹幕 (不算缓存, 只是别重复上上游)
_DM_REG = {}            # 分集串(第1集$url) -> {vid, eid, url, name} (detailContent 建立)
_DM_TTL = 900
_DM_PREFETCH = True       # 详情页预热第 1 集 (常开)
_DM_INFLIGHT = set()      # 正在预热的 (vid, ep)
_DM_PUSH_LOCAL = True      # 老壳兼容: 打壳自己的 9978 action 补推一次弹幕
_DM_PUSHED = {}            # vid -> 上次补推时间戳 (240 秒内不重复推)
_DM_HIT = {}               # vid -> 播放器最后一次取弹幕的时间戳
_DM_ERR_TTL = 60           # 取空/失败的缓存秒数 (比正常缓存短)
_DM_IN_PLAYER = "list"     # playerContent 里 danmaku 字段形态 (固定 list, 无 ext 开关)


def _dm_rows(raw):
    """从各种包裹形态里取出弹幕条目数组"""
    rows = _as_list(raw)
    if rows:
        return rows
    if isinstance(raw, dict):
        for k in ("danmakuList", "danmaku", "commentList", "comments", "list", "items", "data", "result"):
            v = raw.get(k)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                rows = _as_list(v)
                if rows:
                    return rows
    return []


def _dm_fetch(video_id, ep_id, ep_url, source_id="", player_name="",
              episode_num=None):
    """取一集弹幕, 返回 [(秒, 文本, 模式, 颜色, 字号)] (完整版见《动漫共和国_源码注释存档.md》)"""

    def _one(extra):
        q = {"videoId": video_id}
        if ep_id:
            q["episodeId"] = ep_id
        # [实测 2026-12-20] App 真实请求体 = videoId + playerName + episodeNum,
        # 服务端才会返回**按集**的整集弹幕 (poolKey=v:<vid>:p:<code>:e:<num>),
        # 仙逆第 1 集实测 3973 条; 只传 videoId 只有视频级的 6 条小池。
        if player_name and episode_num not in (None, "", 0):
            q["playerName"] = player_name
            try:
                q["episodeNum"] = int(episode_num)
            except Exception:
                q["episodeNum"] = episode_num
        if extra:
            q.update(extra)
        try:
            raw = _call("comment.danmaku", "POST", body=dict(q))
        except Exception as e:
            _log("弹幕获取失败: %s" % e)
            return []
        out = []
        for it in _dm_rows(raw):
            if not isinstance(it, dict):
                continue
            txt = _pick(it, "content", "text", "comment", "msg", "danmakuText", "words")
            if txt in (None, ""):
                continue
            t = _pick(it, "time", "progress", "videoTime", "playTime", "timestamp", "offset")
            try:
                t = float(t)
            except Exception:
                t = 0.0
            col = _pick(it, "color", "colorValue", "fontColor")
            try:
                col = int(str(col).lstrip("#"), 16)
            except Exception:
                col = 16777215
            try:
                size = int(_pick(it, "size", "fontSize") or 25)
            except Exception:
                size = 25
            try:
                mode = int(_pick(it, "mode", "danmakuType", "type") or 1)
            except Exception:
                mode = 1
            out.append((t, str(txt), mode, col, size))
        return out

    items = []
    if player_name and episode_num not in (None, "", 0):
        items = _one({})            # 1) App 形状: 按集整集弹幕 (最优)
    if not items:
        items = _one({})            # 2) 视频级小池 (只有几条)
    if not items and source_id:
        items = _one({"sourceId": source_id})   # 3) source 池 (基本是空)
    if not items and source_id:
        items = _one({"sourceId": source_id})
    unit = DM_TIME_UNIT
    if unit not in ("ms", "s"):
        unit = "ms"
    if unit == "ms":
        items = [(t / 1000.0, txt, mode, color, size) for (t, txt, mode, color, size) in items]
    items.sort(key=lambda x: x[0])
    return items


def _dm_items_to_xml(items, chat_id=""):
    """B 站 XML 弹幕格式 (与用户实测能出的「短剧之家」同形)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    head = ('<i><chatserver>myuko</chatserver><chatid>%s</chatid><mission>0</mission>'
            '<maxlimit>99999</maxlimit><state>0</state><real_name>0</real_name>'
            '<source>k-v</source>')
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           head % _html.escape(str(chat_id or ""), quote=False)]
    for t, txt, mode, color, size in items:
        # 【修 2026-12-20】B 站 XML 的 p 属性第一个字段是**秒**(可带小数)。
        #   之前写成 int(t*1000) = 毫秒, 播放器把 6040 当成 6040 秒,
        #   全部弹幕落在片尾之外 -> 看着就是"一条弹幕都没有"。
        try:
            m = int(mode)
        except Exception:
            m = 1
        if m not in (1, 4, 5):
            m = 1
        try:
            sz = int(size)
        except Exception:
            sz = 25
        if sz < 12 or sz > 36:
            sz = 25
        p = "%.2f,%d,%d,%d,0,0,0,0" % (float(t), m, sz, int(color))
        out.append('<d p="%s">%s</d>' % (p, _html.escape(txt, quote=False)))
    out.append('</i>')
    return "".join(out)

def _dm_items_to_json(items):
    rows = [{"time": t, "text": txt, "mode": mode, "color": color, "size": size}
            for t, txt, mode, color, size in items]
    return json.dumps({"code": 0, "data": rows}, ensure_ascii=False)


def _dm_key(vid, ep):
    return "%s|%s" % (vid, ep)


def _dm_lookup(ep):
    """从分集串还原弹幕条目。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not ep:
        return {}
    if ep in _DM_REG:
        return _DM_REG[ep]
    bare = ep.split("$", 1)[1] if "$" in ep else ep
    for v in _DM_REG.values():
        if v.get("url") and v["url"] == bare:
            return v
    for v in _DM_REG.values():
        if v.get("eid") and v["eid"] == bare:
            return v
    return {}


def _dm_resolve(vid, ep):
    """把 (videoId, ep标识) 还原成 {"eid","url","episodeNum","playerName"}。"""
    v = _dm_lookup(ep)
    if v and v.get("sourceId"):
        return {"eid": v.get("eid") or "", "url": v.get("url") or "",
                "sourceId": v.get("sourceId"),
                "episodeNum": v.get("episodeNum"),
                "playerName": v.get("playerName") or ""}
    if v and (not vid or v.get("vid") == vid):
        return v
    return {"eid": ep or "", "url": "", "sourceId": "",
            "episodeNum": None, "playerName": ""}

def _dm_load(vid, ep):
    """真正去上游取一集弹幕 (不走缓存, 也不等别人)。"""
    info = _dm_resolve(vid, ep)
    return _dm_fetch(vid, info.get("eid", ""), info.get("url", ""),
                      info.get("sourceId", ""),
                      info.get("playerName") or DEFAULT_PLAYER_CODE,
                      info.get("episodeNum"))


def _dm_store(key, items):
    """存一份取回来的弹幕: 预热缓冲必存, 缓存按 _DM_TTL。"""
    rec = {"items": items, "t": time.time(), "err": "" if items else "empty"}
    _DM_WARM[key] = rec
    if _DM_TTL > 0:
        _DM_CACHE[key] = rec
    return rec


def _dm_get(vid, ep):
    """取一集弹幕 (给播放器路由用)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    key = _dm_key(vid, ep)
    # 后台正在预热这一集 -> 等它 (最多 20 秒), 拿到就直接用
    if key in _DM_INFLIGHT:
        for _i in range(200):
            time.sleep(0.1)
            st = _DM_CACHE.get(key) or _DM_WARM.get(key)
            if st and not st.get("err"):
                return st.get("items") or []
            if key not in _DM_INFLIGHT:
                break
    if _DM_TTL > 0:
        st = _DM_CACHE.get(key)
        if st:
            ttl = _DM_ERR_TTL if st.get("err") else _DM_TTL
            if (time.time() - st.get("t", 0)) < ttl:
                if st.get("err"):
                    # 上次是失败 (多半撞了限流): 播放器这次真来要, 就再试一次
                    _log("弹幕上次取空, 重试一次")
                else:
                    return st.get("items") or []
    else:
        # 不缓存模式: 但同一次播放别把 780KB 重复拉两遍 (预热缓冲仍然有效)
        st = _DM_WARM.get(key)
        if st and not st.get("err") and (time.time() - st.get("t", 0)) < 300:
            return st.get("items") or []
    items = _dm_load(vid, ep)
    _dm_store(key, items)
    return items


def _dm_prefetch(vid, ep):
    """后台预热这一集的弹幕 —— 播放器来取时是秒回 (否则首次要 3~5 秒)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not _DM_PREFETCH or not vid or not ep:
        return
    key = _dm_key(vid, ep)
    if key in _DM_INFLIGHT:
        return
    if len(_DM_INFLIGHT) >= 2:
        return      # 已经有 2 个预热在跑, 别把上游打爆 (详情节最多预热第 1 集)
    st = _DM_CACHE.get(key)
    if st and not st.get("err"):
        return
    _DM_INFLIGHT.add(key)

    def _run():
        try:
            time.sleep(0.8)      # 错开一点, 别和壳自己的请求撞在一起
            # 注意: 这里必须走 _dm_load, 不能走 _dm_get ——
            # _dm_get 会发现 key 在 _DM_INFLIGHT 里然后**等自己** (最多 20 秒)。
            items = _dm_load(vid, ep)
            _dm_store(key, items)
            _log("弹幕预热: %d 条" % len(items or []))
        except Exception as e:
            _log("弹幕预热失败: %s" % str(e)[:100])
        finally:
            _DM_INFLIGHT.discard(key)

    try:
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass

# (长注释块已移入《动漫共和国_源码注释存档.md》: ======================================================================)
_CENTER_HTML_GZ = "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"
# 弹窗页面: gzip+base64 内嵌 (省体积, 运行时解回; 内容一字未改)
_CENTER_HTML = zlib.decompress(_b64.b64decode(_CENTER_HTML_GZ)).decode("utf-8")
CENTER_ON = True         # 登录中心 (常开)
_ACC_CACHE = {}
_AUTH_LOCK = threading.RLock()   # 登录互斥锁 (别让并发请求重复用密码登录)


ACC_DIRS = ("/storage/emulated/0/动画", "/storage/emulated/0/TVBox")


def _acc_candidates():
    """账号文件的候选路径 (按优先级排)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    cands = []
    for _d in ACC_DIRS:
        cands.append(os.path.join(_d, "myuko_acc.json"))
    try:
        d = os.path.dirname(os.path.abspath(__file__))
        if d:
            cands.append(os.path.join(d, "myuko_acc.json"))
    except Exception:
        pass
    try:
        cands.append(os.path.join(tempfile.gettempdir(), "myuko_acc.json"))
    except Exception:
        pass
    return cands


def _acc_path(create=True):
    """账号文件放哪儿 (目录不存在就现场建一个)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    cands = _acc_candidates()
    for p in cands:
        try:
            if p and os.path.exists(p):
                return p
        except Exception:
            continue
    for p in cands:
        _d = os.path.dirname(p) or "."
        try:
            if not os.path.isdir(_d):
                if not create:
                    continue
                try:
                    os.makedirs(_d, exist_ok=True)
                except Exception:
                    continue
            if os.access(_d, os.W_OK):
                return p
        except Exception:
            continue
    return ""

def _acc_load():
    """读本机存的登录态 (所有候选目录都扫一遍, 换目录也不会丢)。"""
    global _ACC_CACHE
    if _ACC_CACHE:
        return _ACC_CACHE
    for p in _acc_candidates():
        try:
            if p and os.path.exists(p):
                d = json.load(open(p, encoding="utf-8"))
                if d:
                    _ACC_CACHE = d
                    return _ACC_CACHE
        except Exception:
            continue
    _ACC_CACHE = {}
    return _ACC_CACHE or {}


def _acc_save(d):
    global _ACC_CACHE
    _ACC_CACHE = d or {}
    try:
        p = _acc_path()
        if p:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(_ACC_CACHE, f, ensure_ascii=False, indent=1)
    except Exception as e:
        _log("账号信息保存失败: %s" % str(e)[:100])
    return _ACC_CACHE


def _acc_set(account="", password="", token="", expire=0, refresh="",
             refresh_expire=0, keep_password=None):
    """把登录态存到本机 (下次启动直接用, 不用再输密码)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    d = _acc_load()
    if account:
        d["account"] = str(account)
    if keep_password is None:
        keep_password = ACC_STORE_PASSWORD
    if password:
        if keep_password:
            d["password"] = str(password)
        else:
            d.pop("password", None)
    elif keep_password is False:
        d.pop("password", None)
    if token:
        d["token"] = str(token)
    if expire:
        d["expire"] = int(expire)
    if refresh:
        d["refresh"] = str(refresh)
    if refresh_expire:
        d["refreshExpire"] = int(refresh_expire)
    try:                      # 设备标识一起存 (重启后还是同一台设备)
        d["deviceId"] = _device_id()
    except Exception:
        pass
    _acc_save(d)
    return d


def _acc_token_valid(d=None):
    """本机存的 access token 还有效吗 (expire 是毫秒)。"""
    d = d if d is not None else _acc_load()
    tok = str(d.get("token") or "")
    if not tok:
        return False
    try:
        exp = int(d.get("expire") or 0)
    except Exception:
        exp = 0
    if exp and exp <= int(time.time() * 1000) + 60000:
        return False
    return True


def _acc_refresh():
    """用 refreshToken 换一个新的 access token。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global ACCESS_TOKEN, AUTH_REFRESH, AUTH_EXPIRE
    d = _acc_load()
    ref = str(d.get("refresh") or "")
    if not ref:
        return ""
    try:
        rexp = int(d.get("refreshExpire") or 0)
    except Exception:
        rexp = 0
    if rexp and rexp <= int(time.time() * 1000):
        return ""
    body = {"refreshToken": ref}
    body.update(_api_device_fields())
    try:
        r = _call("auth.refreshToken", "POST", body=body) or {}
    except Exception as e:
        _log("刷新登录态失败: %s" % str(e)[:120])
        return ""
    tok = str(r.get("token") or "")
    if not tok:
        return ""
    ACCESS_TOKEN = tok
    try:
        AUTH_EXPIRE = int(r.get("expireTime") or 0)
    except Exception:
        AUTH_EXPIRE = 0
    try:
        _rexp = int(r.get("refreshExpireTime") or 0)
    except Exception:
        _rexp = 0
    AUTH_REFRESH = str(r.get("refreshToken") or ref)
    _acc_set(token=tok, expire=AUTH_EXPIRE, refresh=AUTH_REFRESH,
             refresh_expire=_rexp)
    return tok


def _auto_refresh_on_auth_error(msg):
    """登录态失效时自动刷新一次 (只认真正的鉴权错误)。"""
    low = str(msg or "").lower()
    if not any(k in low for k in ("未登录", "登录已过期", "登录失效", "登录状态",
                                  "token已过期", "token 失效", "token无效",
                                  "unauthorized", "401")):
        return False
    d = _acc_load()
    if not d.get("refresh"):
        return False
    try:
        return bool(_acc_refresh())
    except Exception:
        return False

def _acc_clear():
    """退出登录: 清内存 + **删掉本机所有候选目录下的账号文件**。 (完整版见《动漫共和国_源码注释存档.md》)"""
    global _ACC_CACHE, AUTH_USER, AUTH_PASS
    _ACC_CACHE = {}
    try:
        AUTH_USER = ""
        AUTH_PASS = ""
    except Exception:
        pass
    for p in _acc_candidates():
        try:
            if p and os.path.exists(p):
                os.remove(p)
                _log("已删除账号文件: %s" % p)
        except Exception as e:
            _log("账号文件删除失败: %s" % str(e)[:80])
    return True


def _api_enc_password(pw):
    """密码用服务器公钥 RSA PKCS1v15 加密 (服务端只认这个)。"""
    pem = _auth_pubkey()
    if not pem:
        return ""
    try:
        return _rsa_pkcs1v15_encrypt_b64(pw or "", pem)
    except Exception as e:
        _log("密码加密失败: %s" % str(e)[:100])
        return ""


def _api_device_fields():
    """登录时的设备字段 (字段名和取值都对齐 App, 见逆向结论 24)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    b = _android_build()
    name = ("%s %s" % (b.get("brand", ""), b.get("model", ""))).strip()
    dm = ("%s %s" % (b.get("manufacturer", ""), b.get("model", ""))).strip()
    osv = (b.get("release") or "").strip()
    ov = DEVICE_OVERRIDE or {}
    return {"deviceId": _device_id(),
            "deviceIdSource": str(ov.get("device_source") or DEVICE_SOURCE
                                  or "uuid_timestamp"),
            "deviceName": str(ov.get("device_name") or name or "Unknown"),
            "deviceModel": str(ov.get("device_model") or dm or "Unknown"),
            "os": str(ov.get("os") or ("AndroidTV" if _is_tv() else "Android")),
            "osVersion": str(ov.get("os_version") or osv or "Unknown"),
            "appVersion": APP_VERSION}


def _api_login(account, password):
    """登录并把账号记到本地 (下次启动自动登录)。"""
    global ACCESS_TOKEN, AUTH_REFRESH, AUTH_EXPIRE, AUTH_USER, AUTH_PASS
    account = str(account or "").strip()
    if not account or not password:
        return {"success": False, "message": "邮箱和密码都要填"}
    enc = _api_enc_password(password)
    if not enc:
        return {"success": False, "message": "取不到服务器公钥, 稍后再试"}
    body = {"account": account, "accountType": "email", "password": enc}
    body.update(_api_device_fields())
    try:
        r = _call("auth.login", "POST", body=body) or {}
    except Exception as e:
        return {"success": False, "message": "登录失败: %s" % str(e)[:180]}
    tok = str(r.get("token") or "")
    if not tok:
        return {"success": False,
                "message": str(r.get("message") or "没拿到登录态")[:180]}
    ACCESS_TOKEN = tok
    AUTH_REFRESH = str(r.get("refreshToken") or "")
    try:
        AUTH_EXPIRE = int(r.get("expireTime") or 0)
    except Exception:
        AUTH_EXPIRE = 0
    try:
        _rexp = int(r.get("refreshExpireTime") or 0)
    except Exception:
        _rexp = 0
    _acc_set(account, password, tok, AUTH_EXPIRE, AUTH_REFRESH, _rexp)
    # 【补丁30】登录成功后把账号/口令同步进内存全局:
    #   _api_state() 要用 AUTH_USER 显示账号, _auth_login() 也要靠它续期。
    #   之前没设 -> 看着像"没登录", 观看记录/收藏自然全取不到。
    AUTH_USER = account
    try:
        AUTH_PASS = str(_acc_load().get("password") or "")
    except Exception:
        AUTH_PASS = ""
    usr = r.get("user") or {}
    return {"success": True, "email": account,
            "message": "登录成功: %s" % (usr.get("name") or account)}


def _api_register(email, code, password):
    """注册 (邮箱验证码)。注册成功直接带上登录态。"""
    global ACCESS_TOKEN, AUTH_REFRESH, AUTH_EXPIRE
    email = str(email or "").strip()
    code = str(code or "").strip()
    if not email or not code or not password:
        return {"success": False, "message": "邮箱 / 验证码 / 密码都要填"}
    if len(password) < 6:
        return {"success": False, "message": "密码至少 6 位"}
    enc = _api_enc_password(password)
    body = {"email": email, "password": enc, "passwordConfirm": enc,
            "verifyCode": code, "agreeTerms": True}
    body.update(_api_device_fields())
    try:
        r = _call("auth.register", "POST", body=body) or {}
    except Exception as e:
        return {"success": False, "message": "注册失败: %s" % str(e)[:200]}
    tok = str(r.get("token") or "")
    if tok:
        ACCESS_TOKEN = tok
        AUTH_REFRESH = str(r.get("refreshToken") or "")
        try:
            AUTH_EXPIRE = int(r.get("expireTime") or 0)
        except Exception:
            AUTH_EXPIRE = 0
        try:
            _rexp = int(r.get("refreshExpireTime") or 0)
        except Exception:
            _rexp = 0
        _acc_set(email, password, tok, AUTH_EXPIRE, AUTH_REFRESH, _rexp)
    return {"success": True, "email": email,
            "message": str(r.get("message") or "注册成功")[:200]}


def _api_sendcode(email, scene=""):
    """发邮箱验证码 (scene 留空 = 注册; 'reset_password' = 忘记密码)。"""
    email = str(email or "").strip()
    if not email:
        return {"success": False, "message": "邮箱不能为空"}
    body = {"email": email}
    if scene:
        body["scene"] = str(scene)
    try:
        r = _call("auth.sendVerifyCode", "POST", body=body) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:200]}
    return {"success": True, "retryAfter": r.get("retryAfter"),
            "message": str(r.get("message") or "验证码已发送")[:200]}


def _api_reset(email, code, password):
    """忘记密码: 用邮箱验证码重置。"""
    email = str(email or "").strip()
    code = str(code or "").strip()
    if not email or not code or not password:
        return {"success": False, "message": "邮箱 / 验证码 / 新密码都要填"}
    if len(password) < 6:
        return {"success": False, "message": "新密码至少 6 位"}
    enc = _api_enc_password(password)
    try:
        r = _call("auth.resetPassword", "POST",
                   body={"email": email, "password": enc,
                         "passwordConfirm": enc, "verifyCode": code}) or {}
    except Exception as e:
        return {"success": False, "message": "重置失败: %s" % str(e)[:200]}
    ok = bool(r.get("success", True))
    if ok:
        _acc_set(email, password)
    return {"success": ok,
            "message": str(r.get("message") or "密码已重置")[:200]}


def _api_change_password(old_pw, new_pw):
    """已登录状态下改密码。"""
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    eo = _api_enc_password(old_pw)
    en = _api_enc_password(new_pw)
    try:
        r = _call("auth.changePassword", "POST",
                   body={"oldPassword": eo, "newPassword": en,
                         "passwordConfirm": en}) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:200]}
    ok = bool(r.get("success", True))
    if ok:
        _acc_set(AUTH_USER, new_pw)
    return {"success": ok, "message": str(r.get("message") or "密码已改")[:200]}


def _api_plans():
    """会员套餐 (金币价)。"""
    try:
        r = _call("vip.plans", "POST", body={}) or {}
    except Exception as e:
        return {"plans": [], "message": str(e)[:160]}
    out = []
    for g in (r.get("groups") or []):
        for p in (g.get("plans") or []):
            out.append({"id": str(p.get("id") or ""),
                        "name": "%s %s" % (g.get("name") or "", p.get("name") or ""),
                        "durationHours": p.get("durationHours"),
                        "coinPrice": p.get("coinPrice"),
                        "level": g.get("name")})
    return {"plans": out}


def _auto_redeem_once():
    """金币够套餐价时自动兑换一次(默认关, ext {"auto_redeem": true} 打开)。

    【补丁66 2026-12-23】金币兑换走的是**购买**(payMethod=3), 不属于"福利活动奖励",
    不会被站方的"福利活动奖励收回"波及(站方原话: 通过其他方式获得的会员不受影响)。
    一天最多自动换一次, 换完当天不再换。
    """
    if not AUTO_REDEEM:
        return False, ""
    if not _auth_login():
        return False, ""
    day = time.strftime("%Y-%m-%d")
    if _REDEEM_DAY[0] == day:
        return False, ""
    st = _vip_state()
    if st.get("isVip") or str(st.get("maxQuality") or "") == "4k":
        return True, str(st.get("expireTime") or "")
    try:
        coins = int(st.get("coinBalance") or 0)
    except Exception:
        coins = 0
    plans = (_api_plans() or {}).get("plans") or []
    cand = []
    for p in plans:
        try:
            price = int(p.get("coinPrice") or 0)
        except Exception:
            price = 0
        if price and coins >= price:
            cand.append((price, str(p.get("id") or "")))
    if not cand:
        return False, ""
    cand.sort()
    price, pid = cand[0]
    _log("金币 %s 够兑换套餐(%s), 自动换一次" % (coins, price))
    r = _api_redeem(pid)
    _REDEEM_DAY[0] = day
    _log("自动兑换: %s" % str(r.get("message") or "")[:120])
    return bool(r.get("success")), str(r.get("message") or "")[:120]


def _codes_path():
    """兑换码记账文件 (放账号文件旁边)。"""
    for p in _acc_candidates():
        try:
            if p and os.path.exists(p):
                return os.path.join(os.path.dirname(p), "myuko_codes.json")
        except Exception:
            continue
    for p in _acc_candidates():
        d = os.path.dirname(p) or "."
        try:
            if os.path.isdir(d) and os.access(d, os.W_OK):
                return os.path.join(d, "myuko_codes.json")
        except Exception:
            continue
    return ""


def _codes_load():
    global _CODES_USED
    try:
        p = _codes_path()
        if p and os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            if isinstance(d, dict):
                _CODES_USED = d
    except Exception:
        pass
    return _CODES_USED


def _codes_save():
    try:
        p = _codes_path()
        if p:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(_CODES_USED, f, ensure_ascii=False, indent=1)
    except Exception as e:
        _log("兑换码记账保存失败: %s" % str(e)[:100])


def _notice_codes():
    """从站方公告里抠出「兑换码 xxx」。"""
    try:
        r = _call("notice.list", "POST", body={}) or {}
    except Exception as e:
        _log("公告拉取失败: %s" % str(e)[:100])
        return []
    txt = ""
    for n in (r.get("notices") or []):
        txt += " " + str(n.get("title") or "") + " " + str(n.get("content") or "")
    plain = re.sub(r"<[^>]+>", " ", txt)
    plain = re.sub(r"\s+", " ", plain)
    out = []
    for mm in re.finditer(r"(兑换码|卡密|激活码|优惠码)\s*[:：]?\s*([A-Za-z0-9][A-Za-z0-9_\-]{3,23})", plain):
        c = mm.group(2)
        if c not in out:
            out.append(c)
    return out


def _redeem_code(card):
    """用一个卡密换会员 -> (ok, 说明)。"""
    if not card:
        return False, ""
    try:
        r = _call("vip.redeem", "POST", body={"cardKey": str(card)}) or {}
    except Exception as e:
        return False, str(e)[:140]
    return True, str(r)[:200]


def _try_card_key():
    """ext 里指定的卡密 -> 换会员 (一天一次)。"""
    if not CARD_KEY:
        return False, ""
    day = time.strftime("%Y-%m-%d")
    if _CARD_DAY[0] == day:
        return False, ""
    _CARD_DAY[0] = day
    if not _auth_login():
        return False, ""
    ok, msg = _redeem_code(CARD_KEY)
    _log("指定卡密 %s -> %s" % (str(CARD_KEY)[:10], msg))
    return ok, msg


def _pickup_codes():
    """扫站方公告里的兑换码并兑换 (一天一次; 只兑没兑过的)。

    【补丁68 2026-12-23】站方的兑换码是**公开公告**里发的(横幅位, 会轮播):
    实测公告写着「7天 SVIP 兑换码 vip789」-> vip.redeem 直接换 7 天 SVIP -> 4K 可用。
    每个码每个账号限兑一次(重复兑服务端回 4006「已达最大兑换次数」)。
    源每天扫一次公告, 遇到没兑过的码就换一次 = 会员/4K 自动续期。
    """
    if not (AUTH_USER or ACCESS_TOKEN):
        return False, ""
    day = time.strftime("%Y-%m-%d")
    if _CODE_DAY[0] == day:
        return False, ""
    _CODE_DAY[0] = day
    if not _auth_login():
        return False, ""
    _codes_load()
    cands = _notice_codes()
    if not cands:
        return False, ""
    got = False
    tries = 0
    for c in cands:
        if _CODES_USED.get(c):
            continue
        if tries >= 3:
            break
        tries += 1
        ok, msg = _redeem_code(c)
        _CODES_USED[c] = 1
        _codes_save()
        _log("公告兑换码 %s -> %s" % (c, msg))
        if ok:
            got = True
    return got, ""


def _code_pickup_boot():
    """后台线程: ext 卡密 + 公告兑换码 (各一天一次, 失败不打扰用户)。"""
    try:
        _try_card_key()
    except Exception as e:
        _log("指定卡密异常: %s" % str(e)[:100])
    try:
        _pickup_codes()
    except Exception as e:
        _log("公告兑换码异常: %s" % str(e)[:100])


def _api_redeem(plan_id=""):
    """金币兑换会员 (payMethod=3 = 金币支付, 实测能扣币发货)。"""
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    pid = str(plan_id or "")
    if not pid:
        plans = (_api_plans() or {}).get("plans") or []
        if plans:
            pid = str(plans[0].get("id") or "")
    if not pid:
        return {"success": False, "message": "没有可用套餐"}
    body = {"planId": pid, "payMethod": 3,
            "idempotencyKey": "%d-%s" % (int(time.time() * 1000),
                                          uuid.uuid4().hex[:8])}
    try:
        r = _call("vip.subscribe", "POST", body=body) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:200]}
    ok = bool(r.get("coinDeducted") or r.get("vipGranted"))
    return {"success": ok, "orderId": r.get("orderId"),
            "message": str(r.get("message") or "")[:200],
            "state": _api_state()}


def _claim_done(activity_id, day=""):
    """今天这个活动是不是已经领过了 (本地记账, 别反复刷)。"""
    day = day or time.strftime("%Y-%m-%d")
    claims = (_acc_load().get("claims") or {})
    return str(activity_id) in (claims.get(day) or [])


def _claim_mark(activity_id, day=""):
    """记一笔: 这个活动今天领过了。"""
    day = day or time.strftime("%Y-%m-%d")
    d = _acc_load()
    claims = d.get("claims") or {}
    lst = list(claims.get(day) or [])
    if str(activity_id) not in lst:
        lst.append(str(activity_id))
    claims[day] = lst
    if len(claims) > 7:
        ks = sorted(claims.keys())[-7:]
        claims = dict((k, claims[k]) for k in ks)
    d["claims"] = claims
    _acc_save(d)


def _api_claim(max_claims=40):
    """领福利中心的活动 (金币 + 会员时长)。"""
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    try:
        hub = _call("welfare.hub", "POST", body={}) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:160]}
    got = []
    n = 0
    for a in (hub.get("activities") or []):
        if not isinstance(a, dict) or not a.get("id"):
            continue
        if a.get("claimed"):
            continue
        if _claim_done(str(a.get("id"))):
            continue
        try:
            r = _call("welfare.claim", "POST",
                       body={"activityId": str(a.get("id"))}) or {}
        except Exception:
            continue
        n += 1
        if r.get("success"):
            _claim_mark(str(a.get("id")))
            got.append(str(r.get("message") or "")[:24])
        if n >= max_claims:
            break
    return {"success": True, "claimed": len(got),
            "message": ("领了 %d 个: %s" % (len(got), " / ".join(got[:6]))
                        if got else "没有可领的 (今天都领过了)"),
            "state": _api_state()}


def _api_state():
    """当前登录 / 会员 / 金币状态。"""
    try:
        if not _auth_login():
            return {"logged": False, "message": "未登录"}
        st = _call("vip.info", "POST", body={}) or {}
        return {"logged": True, "email": AUTH_USER,
                "vipName": st.get("vipName"), "isVip": st.get("isVip"),
                "maxQuality": st.get("maxQuality"),
                "expireTime": st.get("expireTime"),
                "coinBalance": st.get("coinBalance"),
                "dailyDownloadLimit": st.get("dailyDownloadLimit")}
    except Exception as e:
        return {"logged": False, "message": str(e)[:160]}


def _reward_unit(rt):
    """任务奖励单位 (rewardType -> 文案)。"""
    return {1: "金币", 2: "小时会员", 3: "天会员", 5: "次", 6: "分钟"}.get(int(rt or 0), "")


_WELFARE_TITLES = {
    "big_amt": "大额福利 · 会员时长",
    "mint_1000_svipbuy": "SVIP 体验金",
    "t_base_1": "基础福利 · 会员时长",
    "t_serverSi_8": "服务器签到福利",
}


def _welfare_title(key):
    """福利活动的 title 是 i18n key (t_svipHour_9 / t_at5_5 ...), 这里翻成中文。"""
    k = str(key or "")
    if k in _WELFARE_TITLES:
        return _WELFARE_TITLES[k]
    m = re.match(r"^t_svipHour_(\d+)$", k)
    if m:
        return "SVIP 体验 · %s 小时" % m.group(1)
    m = re.match(r"^t_levelCod_(\d+)$", k)
    if m:
        return "等级礼包 · %s 级" % m.group(1)
    m = re.match(r"^t_at(\d+)_(\d+)$", k)
    if m:
        return "活动 %s · 会员时长" % m.group(1)
    m = re.match(r"^t_(\w+?)_(\d+)$", k)
    if m:
        return "%s 福利" % m.group(1)
    return k


def _api_tasks():
    """任务中心: 会员任务 + 福利活动 (对齐 App 的「任务中心 / 福利中心」)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not _auth_login():
        return {"success": False, "message": "还没登录", "tasks": [],
                "activities": []}
    out = {"success": True, "tasks": [], "activities": [],
           "redeemTarget": "", "redeemTargetCoins": 0,
           "todaySigned": False, "signDays": 0}
    try:
        tl = _call("vip.taskList", "POST", body={}) or {}
    except Exception:
        tl = {}
    out["vipLabel"] = str(tl.get("vipLabel") or "")
    out["vipExpireTime"] = str(tl.get("vipExpireTime") or "")
    out["redeemTarget"] = str(tl.get("redeemTargetLabel") or "")
    # 今日签到状态: 服务端 taskList 顶层直接给 (todaySigned / currentSignDays)
    out["todaySigned"] = bool(tl.get("todaySigned"))
    try:
        out["signDays"] = int(tl.get("currentSignDays") or tl.get("continuousSignDays") or 0)
    except Exception:
        out["signDays"] = 0
    try:
        out["redeemTargetCoins"] = int(tl.get("redeemTargetCoins") or 0)
    except Exception:
        out["redeemTargetCoins"] = 0
    for t in (tl.get("tasks") or []):
        if not isinstance(t, dict):
            continue
        pg = t.get("progress") or {}
        try:
            ttype = int(t.get("taskType") or 0)
        except Exception:
            ttype = 0
        try:
            rt = int(t.get("rewardType") or 0)
        except Exception:
            rt = 0
        try:
            amt = float(t.get("rewardAmount") or 0)
        except Exception:
            amt = 0
        try:
            done = int(pg.get("current") or 0)
        except Exception:
            done = 0
        try:
            total = int(pg.get("total") or t.get("dailyLimit") or 0)
        except Exception:
            total = 0
        out["tasks"].append({
            "id": str(t.get("id") or ""),
            "code": str(t.get("taskCode") or ""),
            "name": str(t.get("name") or ""),
            "desc": str(t.get("description") or ""),
            "tag": str(t.get("tag") or ""),
            "rewardType": rt,
            "rewardAmount": int(amt),
            "rewardUnit": _reward_unit(rt),
            "dailyLimit": t.get("dailyLimit"),
            "done": done,
            "total": total,
            "auto": (ttype == 1),
            "kind": {1: "签到", 2: "看广告", 10: "看剧时长"}.get(ttype, "任务"),
        })
    try:
        hub = _call("welfare.hub", "POST", body={}) or {}
    except Exception:
        hub = {}
    for a in (hub.get("activities") or []):
        if not isinstance(a, dict) or not a.get("id"):
            continue
        try:
            rt = int(a.get("rewardType") or 0)
        except Exception:
            rt = 0
        out["activities"].append({
            "id": str(a.get("id")),
            "title": _welfare_title(a.get("title")),
            "raw": str(a.get("title") or ""),
            "rewardType": rt,
            "rewardUnit": _reward_unit(rt),
            "claimed": bool(a.get("claimed")),
            "limit": a.get("perUserLimit"),
        })
    out["activities"] = [a for a in out["activities"]
                          if not a.get("claimed")
                          and not str(a.get("raw") or "").startswith("probe")][:12]
    return out


def _api_claim_one(activity_id):
    """领指定的一个福利活动 (welfare/claim {activityId})。"""
    activity_id = str(activity_id or "").strip()
    if not activity_id:
        return {"success": False, "message": "缺少 activityId"}
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    if _claim_done(activity_id):
        return {"success": False, "message": "今天已经领过这个活动了"}
    try:
        r = _call("welfare.claim", "POST",
                  body={"activityId": activity_id}) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:160]}
    if r.get("success"):
        _claim_mark(activity_id)
    return {"success": bool(r.get("success")),
            "message": str(r.get("message") or ("领取成功" if r.get("success")
                                                else "领取失败"))[:160],
            "state": _api_state()}



def _api_accpref(keep=None):
    """开关: 要不要在本机缓存登录口令。

    关掉之后靠 refreshToken 自动续期 (约 15 天), 账号文件里就不留口令了。
    """
    global ACC_STORE_PASSWORD
    if keep is None:
        # 只读状态 (页面初始化时调用), 不能把开关翻过来
        return {"success": True, "keepPassword": ACC_STORE_PASSWORD,
                "message": "当前: " + ("记住口令" if ACC_STORE_PASSWORD
                                  else "不记口令")}
    keep = bool(keep)
    ACC_STORE_PASSWORD = keep
    d = _acc_load()
    if keep:
        if d.get("password"):
            _acc_set(password=str(d.get("password")))
    else:
        d = dict(d)
        d.pop("password", None)
        _acc_save(d)
    return {"success": True, "keepPassword": keep,
            "message": "已开启: 记住口令" if keep else "已关闭: 只用 refreshToken 续期"}

def _center_api(action, body=None):
    """登录中心的 API 分发。"""
    body = body or {}
    a = str(action or "").strip()
    if a == "state":
        return _api_state()
    if a == "plans":
        return _api_plans()
    if a == "login":
        return _api_login(body.get("account"), body.get("password"))
    if a == "register":
        return _api_register(body.get("email"), body.get("code"),
                             body.get("password"))
    if a == "sendcode":
        return _api_sendcode(body.get("email"), body.get("scene"))
    if a == "reset":
        return _api_reset(body.get("email"), body.get("code"),
                          body.get("password"))
    if a == "changepw":
        return _api_change_password(body.get("oldPassword"),
                                    body.get("newPassword"))
    if a == "coins":
        return _api_claim()
    if a == "redeem":
        return _api_redeem(body.get("planId"))
    if a == "tasks":
        return _api_tasks()
    if a == "claimone":
        return _api_claim_one(body.get("activityId"))
    if a == "accpref":
        return _api_accpref(body.get("keepPassword"))
    if a == "history":
        return _history_list(body.get("page"), body.get("size"))
    if a == "favorite":
        return _favorite_add(body.get("videoId"))
    if a == "favlist":
        return _favorite_list(body.get("page"), body.get("size"))
    if a == "favstatus":
        return _favorite_status(body.get("videoIds") or [body.get("videoId")])
    if a == "favdelete":
        return _favorite_delete(body.get("videoId"))
    if a == "logout":
        global ACCESS_TOKEN, AUTH_EXPIRE, AUTH_REFRESH
        ACCESS_TOKEN = ""
        AUTH_EXPIRE = 0
        AUTH_REFRESH = ""
        _acc_clear()          # 顺带删掉本机的账号文件
        try:                  # 状态缓存也得清, 否则 60 秒内还显示"已登录"
            _CENTER_ST["data"] = {}
            _CENTER_ST["ts"] = 0
        except Exception:
            pass
        return {"success": True, "message": "已退出登录, 本机账号文件已删除"}
    return {"success": False, "message": "未知操作: %s" % a}


# (长注释块已移入《动漫共和国_源码注释存档.md》: ======================================================================)
HISTORY_ON = True       # 观看记录上报 (常开)


def _history_upload(video_id, episode_num=1, code="", episode_name="",
                     duration_ms=0, progress_ms=0, total_ms=0):
    """上报观看记录 (App 的历史记录里就能看到影视仓看过什么)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not HISTORY_ON or not video_id:
        return False
    if not _auth_login():
        return False
    now = int(time.time() * 1000)
    dur = int(duration_ms or 0)
    prog = int(progress_ms or 0)
    total = int(total_ms or dur or 0)
    status = 1 if (total <= 0 or prog > total) else 3
    # 频次自律: 同一集在 HISTORY_GAP 秒内不重复上报 (App 也不是每次点播都报)
    key = "%s#%s" % (video_id, episode_num)
    last = _HIST_LAST.get(key) or 0
    if last and (now - last) < HISTORY_GAP * 1000:
        return False
    body = {"videoId": str(video_id), "episodeNum": int(episode_num or 1),
            "deviceId": _device_id(), "platform": PLATFORM,
            "appVersion": APP_VERSION, "lastPlayTime": now,
            "playDuration": dur, "playProgress": prog,
            "totalDuration": total, "playStatus": status,
            "reportSource": "app", "videoSource": str(code or "")}
    try:
        r = _call("history.upload", "POST", body=body) or {}
    except Exception as e:
        _log("观看记录上报失败: %s" % str(e)[:120])
        return False
    _HIST_LAST[key] = now
    _log("观看记录已上报: %s 第%s集 (status=%d)" % (video_id, episode_num, status))
    return True

def _history_upload_from_ep(ep):
    """播放成功后按分集串上报观看记录。"""
    try:
        parts = str(ep or "").split("$", 1)
        if len(parts) < 2:
            return False
        body = _xchg_body(parts[1]) or {}
        vid = body.get("videoId")
        if not vid:
            return False
        return _history_upload(vid, body.get("episodeNum"), body.get("code"),
                              parts[0])
    except Exception as e:
        _log("观看记录上报异常: %s" % str(e)[:100])
        return False


def _history_list(page=1, size=20):
    """观看记录列表。"""
    if not _auth_login():
        return {"items": [], "message": "还没登录"}
    try:
        r = _call("history.list", "POST",
                  body={"pageIndex": int(page or 1), "pageSize": int(size or 20),
                        "distinctVideo": True, "seriesMerge": 0}) or {}
    except Exception as e:
        return {"items": [], "message": str(e)[:160]}
    pi = r.get("pageinfo") or {}
    return {"items": (r.get("playHistorys") or []),
            "total": pi.get("total", 0), "pages": pi.get("pages", 0)}


def _favorite_add(video_id, target_type=1):
    """收藏 (targetType=1 = 视频)。"""
    if not video_id:
        return {"success": False, "message": "缺少 videoId"}
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    try:
        r = _call("favorite.create", "POST",
                  body={"targetId": str(video_id),
                        "targetType": int(target_type)}) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:160]}
    return {"success": bool(r.get("success", True)),
            "message": str(r.get("message") or "已收藏")[:160]}


def _favorite_status(video_ids, target_type=1):
    """查收藏状态 -> {"statusMap": {vid: true/false}}。"""
    ids = [str(x) for x in (video_ids or []) if str(x)]
    if not ids:
        return {"statusMap": {}}
    if not _auth_login():
        return {"statusMap": {}, "message": "还没登录"}
    try:
        r = _call("favorite.status", "POST",
                  body={"targetType": int(target_type), "targetIds": ids}) or {}
    except Exception as e:
        return {"statusMap": {}, "message": str(e)[:160]}
    return {"statusMap": (r.get("statusMap") or {})}


def _favorite_delete(video_id, target_type=1):
    """取消收藏。"""
    if not _auth_login():
        return {"success": False, "message": "还没登录"}
    try:
        r = _call("favorite.delete", "POST",
                  body={"targetId": str(video_id),
                        "targetType": int(target_type)}) or {}
    except Exception as e:
        return {"success": False, "message": str(e)[:160]}
    return {"success": bool(r.get("success", True)),
            "message": str(r.get("message") or "已取消")[:160]}


class _DMHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        # Chrome Private Network Access: 播放器(WebView)访问 127.0.0.1 必须带这个头,
        # 少了它浏览器在预检阶段就拦掉 -> 表现为"一直取不到弹幕"。
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def do_HEAD(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        if path.startswith("/dr_dm"):
            self.send_response(200)
            self.send_header("Content-Type", "application/xml; charset=utf-8")
            self.send_header("Content-Length", "0")
            self.send_header("Access-Control-Allow-Origin", "*")
            # Chrome Private Network Access: 播放器(WebView)访问 127.0.0.1 必须带这个头,
            # 少了它浏览器在预检阶段就拦掉 -> 表现为"一直取不到弹幕"。
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            return
        self.send_response(404)
        self.send_header("Content-Length", "0")
        self.end_headers()
        self.close_connection = True
    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Max-Age", "86400")
        self.send_header("Content-Length", "0")
        self.end_headers()
        self.close_connection = True

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/")
        if not path.startswith("/myuko/api"):
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        try:
            _n = int(self.headers.get("Content-Length") or 0)
        except Exception:
            _n = 0
        _raw = self.rfile.read(_n) if _n > 0 else b"{}"
        try:
            _body = json.loads(_raw.decode("utf-8", "replace") or "{}")
        except Exception:
            _body = {}
        try:
            _out = _center_api(path[len("/myuko/api/"):], _body)
        except Exception as _e:
            _out = {"success": False, "message": "服务端异常: %s" % str(_e)[:200]}
        self._send(200, json.dumps(_out, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(parsed.query)
        path = parsed.path.rstrip("/")
        if path.startswith("/myuko/icon.jpg"):
            try:
                import base64 as _b64
                self._send(200, _b64.b64decode(APP_ICON_B64), "image/jpeg")
            except Exception:
                self._send(404, b"", "text/plain")
            return
        if (path.startswith("/myuko/hero.jpg") or path.startswith("/myuko/sub.jpg")
                or path.startswith("/myuko/brand.woff2")):
            _fn = ("hero.jpg" if path.startswith("/myuko/hero")
                   else ("sub.jpg" if path.startswith("/myuko/sub") else "brand.woff2"))
            _ct = "font/woff2" if _fn.endswith(".woff2") else "image/jpeg"
            for _d in _asset_dirs():
                try:
                    with open(os.path.join(_d, _fn), "rb") as _f:
                        self._send(200, _f.read(), _ct)
                        return
                except Exception:
                    continue
            try:
                _data = _asset_fetch(_ASSET_URLS.get(_fn, ""), timeout=10)
                if _data:
                    self._send(200, _data, _ct)
                    return
            except Exception:
                pass
            self._send(404, b"", "text/plain")
            return
        if path.startswith("/myuko/center"):
            self._send(200, _CENTER_HTML.encode("utf-8"),
                       "text/html; charset=utf-8")
            return
        if path.startswith("/myuko/api/"):
            try:
                _out = _center_api(path[len("/myuko/api/"):], {})
            except Exception as _e:
                _out = {"success": False, "message": str(_e)[:200]}
            self._send(200, json.dumps(_out, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
            return
        vid = (q.get("vid") or [""])[0]
        _DM_HIT[vid] = time.time()
        ep = (q.get("ep") or q.get("id") or [""])[0]
        fmt = ((q.get("fmt") or ["xml"])[0] or "xml").lower()
        if path.startswith("/dr_dm"):
            items = _dm_get(vid, ep)
            if path.endswith("debug"):
                body = json.dumps({"vid": vid, "ep": ep, "count": len(items),
                                   "err": _DM_CACHE.get(_dm_key(vid, ep), {}).get("err", "")},
                                  ensure_ascii=False).encode("utf-8")
                self._send(200, body, "application/json; charset=utf-8")
                return
            if fmt == "json":
                self._send(200, _dm_items_to_json(items).encode("utf-8"),
                           "application/json; charset=utf-8")
            else:
                self._send(200, _dm_items_to_xml(items, vid).encode("utf-8"),
                           "application/xml; charset=utf-8")
            return
        self._send(404, b"not found", "text/plain; charset=utf-8")



def _favorite_list(page=1, size=20):
    """收藏列表 (对齐 App 的 favorite/list 接口)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not _auth_login():
        return {"items": [], "message": "还没登录"}
    try:
        r = _call("favorite.list", "POST",
                  body={"pageIndex": int(page or 1),
                        "pageSize": int(size or 20)}) or {}
    except Exception as e:
        return {"items": [], "message": str(e)[:160]}
    pi = r.get("pageinfo") or {}
    return {"items": (r.get("userFavorites") or []),
            "total": pi.get("total", 0)}

def _dm_start_server(force=False):
    """起本机弹幕路由 (只起一次), 返回端口。

    【补丁28】force=True 时无视弹幕开关 —— 星光中心的网页版弹窗也靠这个本机服务。"""
    global _DM_SRV
    if (not _DM_ENABLED and not force) or _DM_SRV is not None:
        return _DM_LOCAL.get("port", 0)
    for port in (_DM_PORT, 0):
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), _DMHandler)
        except Exception:
            continue
        try:
            srv.daemon_threads = True
        except Exception:
            pass
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _DM_SRV = srv
        _DM_LOCAL["port"] = srv.server_address[1]
        _log("弹幕路由: http://127.0.0.1:%d/dr_dm" % srv.server_address[1])
        return _DM_LOCAL["port"]
    return 0


def _dm_payload(ep):
    """playerContent 的 danmaku 字段 (B 站 XML 的本机路由)。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not _DM_ENABLED or _DM_IN_PLAYER == "off":
        return {}
    info = _dm_lookup(ep) or {}
    vid = info.get("vid") or ""
    if not vid:
        return {}
    port = _dm_start_server()
    if not port:
        return {}
    # [新增 2026-12-20] ep 必须用**分集唯一串**(兑换令牌), 不能用 code:
    #   code 是线路码(如 "cn"), 所有集都一样 -> 永远命中第 1 集的弹幕。
    #   _n 是每次都变的 nonce: 壳/播放器按 URL 缓存, 加 nonce 才能每次都新取。
    q = urllib.parse.urlencode({"vid": vid, "ep": info.get("url") or ep,
                                "fmt": "xml",
                                "_n": "%d%04x" % (int(time.time() * 1000),
                                                 random.randint(0, 0xffff))})
    url = "http://127.0.0.1:%d/dr_dm?%s" % (port, q)
    _dm_prefetch(vid, info.get("url") or ep)
    # 老壳补推; 预载下一集的那次请求不推 (会把下一集弹幕塞给正在播的这集)
    if _dm_note_request(info.get("url") or ep):
        _dm_push_local(url, vid, info.get("url") or ep)
    if _DM_IN_PLAYER == "url":
        return {"danmaku": url}
    return {"danmaku": [{"name": "动漫共和国弹幕", "url": url}]}


_DM_REQ = []             # 最近 8 秒的播放请求 [(ep, t)], 用来区分"正在播"和"预载下一集"


def _dm_note_request(ep):
    """记一次播放请求; 返回 False 表示这是影视仓预载下一集, 不该推弹幕。 (完整版见《动漫共和国_源码注释存档.md》)"""
    now = time.time()
    _DM_REQ.append((str(ep or ""), now))
    del _DM_REQ[:-8]
    if len(_DM_REQ) >= 2:
        prev_ep, prev_t = _DM_REQ[-2]
        if prev_ep != str(ep or "") and now - prev_t < 6.0:
            return False
    return True


def _dm_push_local(url, vid, ep=""):
    """老壳不读 playerContent.danmaku 时, 用壳自己的 9978 action 补推一次。 (完整版见《动漫共和国_源码注释存档.md》)"""
    if not _DM_PUSH_LOCAL or not url or not vid:
        return
    now = time.time()
    if now - float(_DM_PUSHED.get(vid) or 0) < 240:
        return
    _DM_PUSHED[vid] = now

    def _run():
        try:
            for _i in range(8):
                time.sleep(4.0)
                if _DM_HIT.get(vid, 0) > time.time() - 30:
                    return      # 播放器自己来取过了, 不用推
                if requests is None:
                    return
                target = ("http://127.0.0.1:9978/action?do=refresh&type=danmaku&path="
                          + urllib.parse.quote(url, safe=""))
                try:
                    sess = requests.Session()
                    sess.trust_env = False
                    resp = sess.get(target, timeout=3)
                    _log("弹幕补推: HTTP %s %s" % (resp.status_code,
                                                (resp.text or "")[:100]))
                except Exception as e:
                    _log("弹幕补推失败: %s" % str(e)[:120])
                    continue
                return
        except Exception:
            pass

    try:
        threading.Thread(target=_run, daemon=True).start()
    except Exception:
        pass

class Spider(_BaseSpider):
    def getName(self):
        return APP_NAME

    def init(self, extend=""):
        try:
            _do_init(extend=extend)
        except Exception as e:
            _log("init 失败: %s" % e)

    def isVideoFormat(self, url):
        return isVideoFormat(url)

    def manualVideoCheck(self):
        return True

    def homeContent(self, filter=False):
        return homeContent(filter)

    def homeVideoContent(self):
        return homeVideoContent()

    def categoryContent(self, tid, pg="1", filter=False, extend=None):
        return categoryContent(tid, pg, filter, extend)

    def detailContent(self, ids):
        return detailContent(ids)

    def searchContent(self, key, quick=False, pg="1"):
        return searchContent(key, quick, pg)

    def playerContent(self, flag, id, vipFlags=None):
        quality, ep = _split_flag_id(flag, id)
        return _play(quality, ep)

    def localProxy(self, param):
        return None

    def destroy(self):
        try:
            destroy()
        except Exception:
            pass


# --------------------------------------------------------------------------
# 9. 自检
# --------------------------------------------------------------------------
if __name__ == "__main__":
    if "--version" in sys.argv:
        print("SOURCE_VERSION=%s  file_md5=%s" % (SOURCE_VERSION, _file_md5()))
        sys.exit(0)
    _log("App       : %s (%s) v%s(%s)" % (APP_NAME, APP_PACKAGE, APP_VERSION, APP_VERSION_CODE))
    _log("代码命名空间: %s.*  播放器 SDK: com.zhuque.player.*" % APP_NS)
    _log("op 表     : %d 条" % len(OPS))
    _log("源版本    : %s (file md5=%s)" % (SOURCE_VERSION, _file_md5()[:8]))
    _log("客户端能力: 音效/音量/AI超分 属播放器内核, 本源不支持 (已移除无效透传)")

    if "--4ktest" in sys.argv:
        # 4K 自检: 会员任务表 -> 会员状态 -> 福利领会员 -> 画质 -> 4K 直链
        _do_init(extend=os.environ.get("MYUKO_EXT", ""))
        _log("base      : %s" % (BASE_URL or "(未配置)"))
        _log("账号      : %s" % (AUTH_USER or "(未配置, 需要 ext user/pass)"))
        _VID = "318186727322021989"
        _EP = 1
        try:
            lst = _call("vip.taskList", "POST", body={})
            for _t in (lst.get("tasks") or []):
                _log("任务      : %-22s %-12s id=%s 每天 %s 次"
                      % (_t.get("taskCode"), _t.get("name"), _t.get("id"),
                         _t.get("dailyLimit")))
        except Exception as e:
            _log("任务表拉取失败: %s" % str(e)[:120])
        if AUTH_USER or ACCESS_TOKEN:
            _auth_login()
        _log("会员状态  : %s" % _vip_state())
        _ok, _exp = _welfare_unlock_vip()
        _log("福利领会员: ok=%s 到期=%s" % (_ok, _exp or "(空)"))
        try:
            _q = _call("resolve.qualities", "POST",
                        body={"videoId": _VID, "code": "cn", "episodeNum": _EP})
            for _x in (_q.get("qualities") or []):
                _log("画质      : %-8s %-10s vipOnly=%s"
                      % (_x.get("quality"), _x.get("label"), _x.get("isVipOnly")))
        except Exception as e:
            _log("画质拉取失败: %s" % str(e)[:120])
        _got = _resolve_play_url(_VID, "cn", _EP, "4k")
        _log("4K 直链  : %s" % (_got[:160] if _got else "(没拿到, 服务端 4032=仍是会员闸)"))
        sys.exit(0)
    # ---- 登录中心命令行 (桌面自测用) ----
    if "--acc" in sys.argv:
        _do_init(extend=os.environ.get("MYUKO_EXT", ""))
        _args = sys.argv[sys.argv.index("--acc") + 1:]
        _cmd = _args[0] if _args else "state"
        _rest = _args[1:]
        if _cmd == "center":
            _port = _dm_start_server()
            print("登录中心: http://127.0.0.1:%d/myuko/center" % _port)
            print("按 Ctrl+C 退出")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                pass
            sys.exit(0)
        if _cmd == "login" and len(_rest) >= 2:
            _r = _api_login(_rest[0], _rest[1])
        elif _cmd == "register" and len(_rest) >= 3:
            _r = _api_register(_rest[0], _rest[1], _rest[2])
        elif _cmd == "sendcode" and _rest:
            _r = _api_sendcode(_rest[0], _rest[1] if len(_rest) > 1 else "")
        elif _cmd == "reset" and len(_rest) >= 3:
            _r = _api_reset(_rest[0], _rest[1], _rest[2])
        elif _cmd == "changepw" and len(_rest) >= 2:
            _r = _api_change_password(_rest[0], _rest[1])
        elif _cmd == "coins":
            _r = _api_claim()
        elif _cmd == "redeem":
            _r = _api_redeem(_rest[0] if _rest else "")
        elif _cmd == "history":
            _r = _history_list()
        elif _cmd == "fav" and _rest:
            _r = _favorite_add(_rest[0])
        elif _cmd == "favlist":
            _r = _favorite_list()
        elif _cmd == "favstatus" and _rest:
            _r = _favorite_status(_rest)
        elif _cmd == "tasks":
            _r = _api_tasks()
        elif _cmd == "plans":
            _r = _api_plans()
        else:
            _r = _api_state()
        print(json.dumps(_r, ensure_ascii=False, indent=1))
        sys.exit(0)

    if "--selftest" in sys.argv:
        _do_init(extend=os.environ.get("MYUKO_EXT", ""))
        _log("base      : %s" % (BASE_URL or "(未配置)"))
        _log("app_id    : %s" % (APP_ID or "(未配置)"))
        _log("签名密钥  : %s" % ("已配置" if (SIGN_SECRET or HMAC_SECRET) else "(未配置)"))
        try:
            cats, filters = _categories()
            _log("分类      : %d 个 -> %s" % (len(cats), [c["type_name"] for c in cats][:8]))
            _dims = []
            for _f in filters.values():
                for _d in _f:
                    if _d not in _dims:
                        _dims.append(_d)
            _log("筛选      : %d 个分类有筛选, 维度=%s" % (len(filters), _dims or "(无)"))
        except Exception as e:
            _log("分类自检失败 (预期内, 未配 base 时会失败): %s" % e)
