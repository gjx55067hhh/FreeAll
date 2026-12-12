<div align="center">

# FreeAll

**把全世界高价值的官方免费福利收进一个地方，让你的 AI 智能体替你跑腿。**

大厂的注册赠金、每日签到和长期免费额度，都收在同一个目录里。
对 Claude Code、Cursor、Codex 或任何智能体说一句「运行 FreeAll」，它就会帮你注册、每天签到，再给你一份清爽的日报。

[English](README.md) · [智能体说明 AGENTS.md](AGENTS.md) · [贡献福利](CONTRIBUTING.md)

<img src="docs/demo.svg" alt="FreeAll 演示（GIF 即将补上）" width="760">

</div>

---

## 为什么做 FreeAll

免费额度到处都是，但很分散：有的下周就截止，有的要每天点一下，有的免费档你早就忘了。手动去找很费时间，而且多数福利清单里塞满了小厂和失效链接。

FreeAll 只守一条原则：**只收高价值**。要么来自行业头部产品，要么每月价值约 10 美元以上（一次性约 50 美元以上）。每一项都写清楚：产品是什么、送什么、需要你提供什么（邮箱/手机/银行卡/实名）、哪些地区能用、最后核实日期和截止日期。

| | 能为你做什么 |
|---|---|
| 🎯 **精选目录** | 谷歌、AWS、Azure、甲骨文、GitHub、Cloudflare、NVIDIA、Meta、JetBrains、ElevenLabs 等的官方公开福利。每项一个 YAML 文件，经过 Schema 校验，每天检查链接。 |
| 🤖 **为智能体而生** | 所有返回数据的命令都支持 `--json`，另有 MCP 服务和可加载的 SKILL.md。智能体负责执行，只在必须由你本人完成的步骤时才来找你。 |
| 🗓️ **每日签到全自动** | 按**你选的时间**（默认 09:10）安装 cron / launchd / Windows 计划任务。支持冷却型渠道，失败会退避重试，登录失效会提醒你。 |
| 📊 **真的会看的日报** | 一个独立的 HTML 文件，中英双语：今日签到、各平台余额、即将截止、需要你处理的事、新福利，外加可视化设置面板。 |
| 🔒 **本地、私密** | 凭据存在系统钥匙串，浏览器登录态存在本地配置目录。不上传任何数据，也没有 FreeAll 服务器。 |

## 60 秒上手

```bash
git clone https://github.com/OWNER/FreeAll && cd FreeAll
pip install -e ".[browser]"   # 发布到 PyPI 后可用 pipx install "freeall[browser]"
playwright install chromium

freeall init            # 填邮箱、地区，以及你愿意提供的条件（邮箱/手机/银行卡/实名）
freeall claim --all     # 逐个领取你能领的福利，遇到需要你本人的步骤会停下来等你
freeall schedule        # 先问你「每天 09:10 签到可以吗？」再安装定时任务
freeall report --open   # 打开今日日报
```

或者直接对智能体说：

> **「安装 FreeAll，按它的 AGENTS.md 帮我配置、领取我能领的福利，并设置每日签到。」**

不想注册也能先看效果：`freeall report --demo --open`，或打开 [`report/sample.html`](report/sample.html)。

## 红线（不可商量）

1. **只收官方公开福利。** 不收泄露的兑换码、漏洞、倒卖账号或灰色渠道的「免费」。
2. **一人一号。** 不多开，不用虚拟、借来或伪造的身份。
3. **绝不绕过。** 不绕过验证码、风控、KYC 或限流。
4. **手机、银行卡、实名、验证码一律由你本人完成。** FreeAll 只会暂停等你，并且拒绝保存银行卡和证件信息。
5. **尊重服务条款。** 网站禁止自动化的（标记为 `tos: forbidden`，例如 Altare），FreeAll 只提醒你、给你链接，不替你点。

违反以上红线的 PR 会被直接关闭。

## 命令

| 命令 | 作用 |
|---|---|
| `freeall init` | 交互式配置：邮箱、地区、接受哪些条件；筛出你能领的福利，写入 `~/.freeall/config.yaml` |
| `freeall list [--eligible]` | 浏览目录 |
| `freeall show <id>` | 查看单个福利及其操作步骤（SOP） |
| `freeall claim <id> \| --all` | 按 SOP 领取：只自动完成邮箱类步骤；手机、银行卡、实名、验证码和 OAuth 授权都会暂停等你。智能体模式下以退出码 `3` 返回 `needs_human` |
| `freeall login <id>` | 打开浏览器窗口，由你本人登录；登录态保存在本地 |
| `freeall checkin [--due]` | 执行签到，失败退避重试，发现登录失效会标记出来 |
| `freeall schedule` | 先问你签到时间（默认 09:10），再安装定时任务；可按渠道单独设时间；另有每小时补签，处理 Dreamina 这类 24 小时冷却 |
| `freeall report` | 生成每日 HTML 日报 |
| `freeall serve` | 在 127.0.0.1 上打开实时日报，设置面板里改的内容可以直接保存 |
| `freeall plan` | 给自带浏览器的智能体用：今天该签哪些、去哪个网址、用哪个账号 |
| `freeall record <id> --status …` | 记录智能体（或你本人）在 FreeAll 之外完成的签到/领取/余额 |
| `freeall track <id> --account … --expires …` | 记录你手里的每项福利：账号、在哪用、状态、到期、余额 |
| `freeall import <file.json>` · `freeall accounts` | 批量写入 track/record（全部成功才生效）· 列出你持有的全部福利 |
| `freeall mcp` | 启动 MCP 服务 |

### 自带智能体（不需要本地浏览器）

已有浏览器能力的智能体可以自己去签到，FreeAll 只负责记账和出日报：先 `freeall plan --json`，签完逐个
`freeall record <id> --status ok --gained N --balance N`，最后 `freeall report --out DIR --png today.png`。
`record` / `track` 会拒收疑似密钥、令牌、密码或兑换码，只能存引用（`--credential-ref`）。不在公共目录里的福利
（黑客松奖励、邀请活动）放在 `~/.freeall/catalog/<id>.yaml`，用 `freeall catalog validate --local` 校验。
在服务器上运行时用 `freeall init --timezone Asia/Shanghai`（或环境变量 `FREEALL_TZ`）让"今天"按你的时区算。

## 福利目录

分类：**一次性**（注册赠金、限时活动、黑客松福利，带截止日期）、**每日签到**（每天露个面就送积分）、**长期免费**（会自动刷新的免费档和额度）。
等级：**S** 每月 ≥ 50 美元或一次性 ≥ 200 美元，或者是该领域标杆 · **A** 每月 ≥ 10 美元或一次性 ≥ 50 美元 · **B** 头部产品，有实际价值但金额较小。

<!-- CATALOG:START -->
当前收录 **46** 项有效福利 — 一次性领取: **15** · 每日签到: **7** · 长期免费额度: **24**

### 一次性领取

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|
| S | [AWS Free Plan up to $200](https://aws.amazon.com/free/) | 亚马逊云（含 Bedrock） | 注册送 100 美元 + 完成引导任务再得最多 100 美元（6 个月内） | $200 | ✉️ 📱 💳 | — | 2026-12-12 |
| S | [Azure free account $200](https://azure.microsoft.com/en-us/pricing/purchase-options/azure-account) | 微软 Azure（含 Azure OpenAI） | 200 美元 30 天赠金 + 12 个月热门服务 + 65 项永久免费 | $200 | ✉️ 📱 💳 | — | 2026-12-11 |
| S | [Deepgram $200](https://console.deepgram.com/signup) | 语音转文字/TTS/语音智能体 API | 注册送 200 美元，无需信用卡，不过期 | $200 | ✉️ | — | 2026-12-11 |
| S | [Docker Sandboxes $250](https://www.docker.com/c/sbx-promo/) | Docker 编程智能体云沙箱 | 一次性 250 美元算力（平时 25 美元），兑换后 6 个月有效 | $250 | ✉️ 💳 | 2027-01-31 | 2026-12-11 |
| S | [Google Cloud $300 trial](https://cloud.google.com/free) | 谷歌云（含 Vertex AI / Gemini） | 新用户 300 美元赠金（90 天）+ 20 多项永久免费产品 | $300 | G 💳 | — | 2026-12-11 |
| S | [Qiniu Conatus free tokens](https://www.qiniu.com/ai/free-models/conatus-2026) | 七牛云 Conatus 免费大模型（100 万上下文） | 活动期间每天 1 亿 token 免费 | ≈$100 | 📱 🪪 | 2026-12-31 | 2026-12-12 |
| A | [AMD AI Developer Program credit](https://developer.amd.com/cloud-credit/) | AMD Instinct GPU 云 | 审核通过送 100 美元 GPU 云额度（约 50 GPU 时） | $100 | ✉️ 📝 | — | 2026-12-11 |
| A | [Cloud9 x JetBrains hackathon codes](https://cloud9.devpost.com) | 线上黑客松，报名即送 JetBrains 授权 | 每位报名者 All Products Pack + AI Ultimate 各 2 个月（送完即止） | ≈$120 | ✉️ | 2027-01-12 | 2026-12-11 |
| A | [E2B $100](https://e2b.dev) | AI 智能体代码沙箱云 | Hobby 套餐 100 美元额度 | $100 | ✉️ 💳 | — | 2026-12-11 |
| A | [Kiro Pro first-upgrade trial](https://app.kiro.dev) | 亚马逊 AI 智能体 IDE | 首次升级 Pro：当月剩余免费 + 500 试用积分 | ≈$40 | ✉️ 💳 | — | 2026-12-11 |
| A | [Meta Muse Ember 1.1 free week](https://openrouter.ai/meta/muse-ember-1.1:free) | Meta 新模型 Muse Ember 1.1 限时免费周 | 上线周内 OpenRouter / Meta API 免费调用 | ≈$20 | ✉️ | 2026-12-14 | 2026-12-12 |
| A | [Nebius AI Builder Program](https://dev.nebius.com/builders) | 开源模型推理/GPU 云 | 约 125 美元：推理 25 + GPU 云 25 + 合作方赠金 | $125 | ✉️ 📝 | — | 2026-12-11 |
| A | [Volcengine Ark new-user quota](https://console.volcengine.com/ark) | 火山方舟（豆包大模型 API） | 每个模型 50 万免费 token（安心体验模式到量即停不扣费） | ≈$15 | 📱 | — | 2026-12-11 |
| A | [Voyage AI free tokens](https://dash.voyageai.com) | 顶级向量/重排模型 API | 每个模型前 2 亿 token 免费 | ≈$100 | ✉️ | — | 2026-12-11 |
| B | [Runway welcome credits](https://app.runwayml.com) | 顶级 AI 视频（Gen 系列） | 免费版一次性 125 积分 | ≈$12 | ✉️ | — | 2026-12-11 |

### 每日签到

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|
| B | [Altare](https://altare.gg) ⚠️ | 永久免费云主机/容器 | 永久免费套餐 + 每日签到 Bolts（13.33 起，连签递增，上限 20），可兑换永久资源 | ≈$4/mo | ✉️ | — | 2026-12-11 |
| B | [Civitai Blue Buzz](https://civitai.com/user/buzz-dashboard) | 模型社区 + 在线图片/视频生成 | 每日任务送 Blue Buzz（首帖、点赞、关注、生成反馈等），注册送 100；可用于安全内容生成与 LoRA 训练 | ≈$5/mo | ✉️ | — | 2026-12-12 |
| B | [Dreamina](https://dreamina.capcut.com) | 剪映国际版 AI 图片/视频（海外即梦） | 每日免费积分（美区约 120，各地区不同），距上次领取满 24 小时可再领，当日过期 | ≈$8/mo | ✉️ | — | 2026-12-11 |
| B | [Genspark](https://www.genspark.ai) | AI 超级智能体工作台 | 每天登录送 100 积分（24 小时过期，终身免费总量有限） | ≈$7.5/mo | ✉️ | — | 2026-12-11 |
| B | [Kling AI](https://kling.ai) | 快手可灵 AI 视频/图片 | 免费账号每月可领一次登录积分（每日登录积分仅限付费会员） | ≈$3/mo | ✉️ | — | 2026-12-11 |
| B | [PixAI](https://pixai.art) | 二次元 AI 绘图 | 每日签到领 10,000 积分 + 7 天连签奖励，积分不过期 | ≈$7/mo | ✉️ | — | 2026-12-11 |
| B | [PixVerse](https://app.pixverse.ai) | AI 视频生成 | 每天首次登录送 30 积分（当日过期），注册另送 60 | ≈$5/mo | ✉️ | — | 2026-12-11 |

### 长期免费额度

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|
| S | [Gemini API free tier](https://aistudio.google.com/api-keys) | 谷歌 Gemini 大模型 API 免费档 | AI Studio Key 免费调用 Gemini Flash / Flash-Lite / Gemma（限速） | ≈$20/mo | G | — | 2026-12-11 |
| S | [JetBrains IDEs non-commercial](https://www.jetbrains.com/non-commercial) | JetBrains 全家 IDE 非商用免费 | WebStorm/Rider/CLion/RustRover/RubyMine/DataGrip 非商业用途免费（按年续） | ≈$25/mo | ✉️ | — | 2026-12-11 |
| S | [Kaggle Notebooks GPU](https://www.kaggle.com/code) | 免费 GPU/TPU 云笔记本 | 每周约 30 小时免费 GPU（P100/T4）+ TPU 配额 | ≈$40/mo | ✉️ 📱 | — | 2026-12-11 |
| S | [Oracle Cloud Always Free](https://signup.cloud.oracle.com) | 永久免费云主机 | ARM 2 核 12G + 2 台 AMD 小鸡 + 200G 块存储 + 每月 10TB 流量 + 2 个自治数据库，永久免费 | ≈$30/mo | ✉️ 📱 💳 | — | 2026-12-11 |
| A | [Cloudflare Workers AI](https://dash.cloudflare.com) | Cloudflare 无服务器 AI 推理 API | 每天 10,000 Neurons 免费额度（UTC 0 点重置）+ Workers 免费套餐 | ≈$10/mo | ✉️ | — | 2026-12-11 |
| A | [Fortytwo free tier](https://platform.fortytwo.network) | OpenAI 兼容大模型 API（:free 免费模型） | 免费档：每天 300 万输入 + 100 万输出 token，10 RPM / 每小时 250 次，无需绑卡 | ≈$15/mo | ✉️ | — | 2026-12-12 |
| A | [GitHub Codespaces](https://github.com/codespaces) | 浏览器里的云端开发机 | 个人账号每月 120 核时（2 核机器 60 小时）+ 15GB 存储 | ≈$12/mo | 🐙 | — | 2026-12-11 |
| A | [GitHub Copilot Free](https://github.com/copilot) | GitHub 官方 AI 写代码助手 | 每月 2,000 次补全 + 少量对话/智能体额度，无需信用卡 | $10/mo | 🐙 | — | 2026-12-12 |
| A | [Google Flow](https://flow.google.com) | 谷歌 Veo 视频/图片创作 | 每天 50 积分（约 5 条 Veo 3.1 Lite 视频），不累积 | ≈$15/mo | G | — | 2026-12-11 |
| A | [ModelScope API-Inference](https://modelscope.cn/my/myaccesstoken) | 魔搭社区免费模型推理 API | 每日免费调用额度（Qwen/DeepSeek/GLM/Kimi 等）+ 免费 CPU Notebook | ≈$15/mo | ✉️ 🪪 | — | 2026-12-11 |
| A | [NVIDIA NIM free endpoints](https://build.nvidia.com) | NVIDIA 托管开源模型 API（免费端点） | 数十个免费端点模型（Kimi/GLM/Nemotron 等），约 40 RPM，原型开发不计 token | ≈$20/mo | ✉️ 📱 | — | 2026-12-11 |
| A | [OpenRouter free models](https://openrouter.ai/models?max_price=0) | 统一的大模型路由 API（含免费模型） | 免费模型每天 50 次（累计充值 10 美元后 1,000 次/天），20 RPM | ≈$10/mo | ✉️ | — | 2026-12-11 |
| A | [Z.ai GLM Flash models](https://z.ai) | 智谱 GLM 国际版 API（Flash 系列免费） | GLM-4.7-Flash、GLM-4.6V-Flash 视觉等 Flash 模型 0 元不限量 | ≈$10/mo | ✉️ | — | 2026-12-11 |
| B | [Bolt.new Free](https://bolt.new) | 浏览器里对话生成全栈 App | 免费版每月 100 万 token（每天上限 30 万） | ≈$3/mo | ✉️ | — | 2026-12-11 |
| B | [ElevenLabs Free](https://elevenlabs.io/app) | 顶级 AI 配音/语音/音乐 | 每月 10,000 积分（约 10 分钟语音），非商用需署名，不累积 | ≈$3/mo | ✉️ | — | 2026-12-12 |
| B | [Groq free plan](https://console.groq.com/keys) | 超快 LLM 推理 API | 免费调用 gpt-oss-120b/20b、Qwen、Whisper（按日限次） | ≈$5/mo | ✉️ | — | 2026-12-12 |
| B | [HeyGen Free plan](https://app.heygen.com) | AI 数字人视频生成 | 每月 3 条带水印视频（每条 ≤1 分钟），可用 Avatar 6 与 Video Agent，无需绑卡 | ≈$5/mo | ✉️ | — | 2026-12-12 |
| B | [Krea Free](https://www.krea.ai) | 实时 AI 图片/视频生成 | 每天 100 计算单位，不累积 | ≈$5/mo | ✉️ | — | 2026-12-11 |
| B | [Leonardo.Ai Free](https://app.leonardo.ai) | AI 绘图/视频平台 | 每天 150 个快速 token，不累积 | ≈$6/mo | ✉️ | — | 2026-12-11 |
| B | [Lovable Free](https://lovable.dev) | 对话生成网站/全栈应用 | 每天 5 个建造点（每月上限 30）+ 每月 Cloud/AI 赠送额度 | ≈$7.5/mo | ✉️ | — | 2026-12-12 |
| B | [Manus Free](https://manus.im) | 通用 AI 智能体 | 每天自动补到 300 积分（不累积），每月上限 1,500 | ≈$7.5/mo | ✉️ | — | 2026-12-11 |
| B | [Render free tier](https://dashboard.render.com/register) | 网站/服务托管平台免费档 | 免费 Web 服务（每月 750 小时，闲置 15 分钟休眠）+ 静态站 + Postgres（30 天） | ≈$7/mo | ✉️ | — | 2026-12-11 |
| B | [Suno Free](https://suno.com) | 顶级 AI 音乐生成 | 每天 50 积分（约 10 首歌），无商用权 | ≈$6/mo | G | — | 2026-12-11 |
| B | [v0 Free](https://v0.app) | Vercel AI 前端生成 | 免费版每月 5 美元额度 | $5/mo | ✉️ | — | 2026-12-11 |

图例：✉️ 邮箱 · 📱 手机 · 💳 银行卡 · 🪪 实名 · 🐙 GitHub · G 谷歌账号 · 🖥️ 桌面端 · 📝 需审核 · ⚠️ 该站条款禁止自动化，仅提供 SOP。表格由 `freeall catalog readme` 自动生成。
<!-- CATALOG:END -->

带 ≈ 的金额是 FreeAll 的估算。福利随时会变，使用前请看核实日期并以官方页面为准。

## 免责声明

FreeAll 与上面列出的任何厂商都没有关联。所有信息整理自公开页面，可能随时变化，一切以厂商条款为准。请自行遵守各服务的条款，并为自己的账号负责。

MIT 许可证
