<div align="center">

<img src="docs/banner.zh.png" alt="FreeAll：每月白拿约 $330 的 AI 与云免费额度，Agent 替你领；另有约 $2,200 一次性额度（按目录估算）" width="880">

**为智能体而生的福利目录与每日执行器：把 AI 和开发者大厂的高价值官方免费福利收进一个系统。**

[![CI](https://github.com/gjx55067hhh/FreeAll/actions/workflows/ci.yml/badge.svg)](https://github.com/gjx55067hhh/FreeAll/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/freeall)](https://pypi.org/project/freeall/)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Agent-first](https://img.shields.io/badge/agent--first-MCP%20%7C%20CLI%20%7C%20SKILL-8A2BE2)

[English](README.md) · [示例日报](report/sample.html) · [智能体说明 AGENTS.md](AGENTS.md) · [贡献福利](CONTRIBUTING.md)

</div>

<div align="center">

⭐ **如果 FreeAll 帮你省了时间或钱，请点个 Star，让更多人看到它。**

</div>


## 为什么做 FreeAll

**痛点。** AI 和开发者大厂其实送了很多东西，只是散落在世界各地：新品发布帖、黑客松奖励、创业扶持计划、长期免费档、
还有必须每天签到才给的积分。没有人追得过来。注册流程繁琐，每日签到总会忘，额度悄悄过期，过一个月你自己都说不清手里还有什么。

**FreeAll 做什么。** 它维护一份精选的高价值官方福利目录，每一项都附带分步 SOP。你的智能体（Claude Code、Codex、Cursor
或任意 MCP 客户端）照着 SOP 帮你逐个注册、每天签到，全部挂在每天一次的定时任务上。每天早上生成一份本地 HTML 日报：
领到了什么、什么快过期、哪些事必须你本人来做，一目了然。

**值多少。** 整份目录合计 **约 2,200 美元一次性额度 + 每月约 330 美元免费额度**。这是 FreeAll 依据官方定价的估算；不少福利需要
银行卡、手机号或特定地区，你实际能拿到多少取决于你的条件。另一半价值是时间：不用再自己翻发布帖，也不会再有额度放着放着就过期。

**原则。** 一人一号，不多开、不用假身份；不绕过验证码、风控和实名认证；条款禁止自动化的网站只提醒、不代点；所有数据都留在你自己的电脑上。

<div align="center">

| 约 $2,200 | 每月约 $330 | 51 项 | 9 类 |
|:---:|:---:|:---:|:---:|
| 一次性额度 | 长期免费额度 | 精选福利 | 产品类别 |

<sub>目录中 <code>value_usd</code> 估值的合计，四舍五入。一次性领取 18 项 · 每日签到 7 项 · 长期免费 26 项。</sub>

</div>

## 三步跑起来

1. **配置一次。** 对智能体说：「安装 FreeAll，按它的 AGENTS.md 来。」它会运行 `freeall doctor`，问清你能提供什么（邮箱、手机、
   银行卡、地区），列出你够条件的福利。
2. **逐个注册。** 智能体按队列一项项注册；遇到必须你本人完成的步骤（手机、银行卡、实名、验证码）就停下来等你。
3. **每天一次。** 一个定时任务（默认你当地时间 09:10）把所有每日福利签一遍，顺手生成日报。你喝咖啡时看一眼就行。

## 每日日报

一个独立 HTML 文件：离线可用、中英一键切换、深色设计，手机上同样好看。下面的截图用的是 FreeAll 自带的演示数据；
想亲手点点看，打开[示例日报](report/sample.html)或运行 `freeall report --demo --open`。

<table>
<tr>
<td><img src="docs/screenshots/report-hero.zh.png" alt="日报首屏：今日签到完成情况、估算价值、资产价值、连签天数和需要你处理的事"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-checkins.zh.png" alt="今日签到：每个渠道一张卡片，显示状态、到手、余额和连签"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-holdings.zh.png" alt="我的资产：按产品类型分组，显示每月价值、余额和到期时间"></td>
</tr>
<tr>
<td><img src="docs/screenshots/report-timeline.zh.png" alt="近 14 天：每个渠道每天一个点，外加到手数量和完成率"></td>
</tr>
</table>

<p align="center"><img src="docs/screenshots/report-mobile.zh.png" alt="同一份日报在 390 px 手机上的样子" width="300"><br><sub>手机上（390 px）</sub></p>

日报里有：今日签到成败和到手多少、资产总价值、连签天数、需要你处理的事、快到期要用掉的额度、按产品类型分组的资产
（余额、趋势小图、到期倒计时）、注册进度、近 14 天记录、还能领的福利，以及定时设置。

## 快速上手

```bash
git clone https://github.com/gjx55067hhh/FreeAll.git && cd FreeAll
pip install -e ".[browser]"            # 发布到 PyPI 后可用 pipx install "freeall[browser]"
python -m playwright install chromium  # 只有让 FreeAll 自己的浏览器签到时才需要

freeall doctor                         # 检查环境，给出下一步的确切命令
freeall init                           # 选智能体和浏览器方式，填邮箱、地区、时区、你愿意提供的条件
freeall onboard next                   # 下一个该注册的福利：送什么、需要什么、操作步骤
freeall schedule --propose             # 「每天 09:10 签到可以吗？」确认后：freeall schedule --time 09:10 --yes
freeall report --open                  # 打开今日日报
```

或者直接对智能体说：

> **「安装 FreeAll，按它的 AGENTS.md：先运行 `freeall doctor`，帮我配置、注册我能领的福利，并设置每日签到。」**

### 从你的角度看整个流程

| 步骤 | 你要做的 | 智能体执行 | 会看到的状态 |
|---|---|---|---|
| 0. 准备 | 说明用哪个智能体、它是否自带浏览器 | `freeall doctor --json`、`freeall init --yes …` | 检查通过/需修复，按顺序列出的 `steps` |
| 1. 注册 | 遇到手机、银行卡、实名、验证码时自己完成 | `freeall onboard next --json` → 注册 → `freeall onboard mark …` | `pending` 待注册 · `signed_up` 已注册 · `failed` 失败（1 天/3 天后重试，最多 3 次）· `needs_human` 需要你 · `skipped` 跳过 |
| 2. 定时 | 选时间（默认本地 09:10） | `freeall schedule --propose --json` → `freeall schedule --time HH:MM` | 主任务 + 每小时补签（或交给智能体排程），每天最多重试 3 次 |
| 3. 每天 | 看一眼日报 | `freeall checkin --due` 或 `plan` → 签到 → `record` → `report` | `ok` · `already` · `failed` · `needs_user` · `login_expired` · `reminder` |

注册失败会一直带到后面：注册成功之前，它的每日签到不会排进当天任务，日报里会写明原因。

## 红线（不可商量）

1. **只收官方公开福利。** 不收泄露的兑换码、漏洞、倒卖账号或灰色渠道的「免费」。
2. **一人一号。** 不多开，不用虚拟、借来或伪造的身份。
3. **绝不绕过。** 不绕过验证码、风控、KYC 或限流。
4. **手机、银行卡、实名、验证码一律由你本人完成。** FreeAll 只会暂停等你，并且拒绝保存银行卡和证件信息。
5. **尊重服务条款。** 网站禁止自动化的标记为 `tos: forbidden`（例如 Altare），FreeAll 只提醒你、给你链接，不替你点。

违反以上红线的 PR 会被直接关闭。

## 命令

| 命令 | 作用 |
|---|---|
| `freeall doctor [--agent …] [--browser playwright\|agent]` | 检查 Python、配置、时区、Playwright、系统定时器和 MCP；按顺序给出下一步。从这里开始 |
| `freeall init` | 智能体与浏览器方式、邮箱、地区、时区、接受哪些条件 → `~/.freeall/config.yaml` |
| `freeall list [--eligible] [--group …] [--category …]` · `freeall show <id>` | 浏览目录 · 查看单个福利及其 SOP |
| `freeall onboard list \| next \| mark <id> --status …` | 注册队列：`signed_up`、`failed --reason`、`needs_human --steps`、`skipped`、`pending` |
| `freeall claim <id> \| --all` · `freeall login <id>` | FreeAll 自己的浏览器按 SOP 领取，遇到必须本人的步骤就**暂停**（退出码 `3`）· 你本人登录，登录态存在本地 |
| `freeall checkin [--due]` | 执行签到，失败退避重试，标记登录失效，并刷新日报 |
| `freeall schedule --propose` · `--time HH:MM [--channel id=HH:MM]` · `--agent-managed` | 给出建议并安装 cron / launchd / Windows 计划任务，或交给智能体自己的定时器 |
| `freeall report [--date …] [--lang zh] [--png FILE] [--open] [--demo]` · `freeall serve` | 生成 HTML 日报 · 在 127.0.0.1 上打开实时日报，设置面板可直接保存 |
| `freeall plan` · `freeall record <id> --status …` | 给自带浏览器的智能体：今天该签哪些 · 记录它做了什么 |
| `freeall track <id> …` · `freeall import <file.json>` · `freeall accounts` | 记录你手里的每项福利：账号、在哪用、余额、到期 |
| `freeall balance` · `freeall secret set` · `freeall mcp` | 通过官方 API 查余额 · 密钥存进系统钥匙串 · 启动 MCP 服务（stdio） |

所有返回数据的命令都支持 `--json`（`login`、`serve`、`secret`、`mcp` 为交互式）。退出码：`0` 成功 · `1` 出错 ·
`2` 需要你回答问题 · `3` 需要你本人操作。加 `--json` 时出错也输出 JSON（`status`、`message`、`hint`）。

## 自带智能体（不需要本地浏览器）

已有浏览器能力的智能体（托管浏览器智能体、computer-use 模型，或者你自己用手机）可以自己去点，FreeAll 只负责记账和出日报：

```bash
freeall plan --json                                    # 今天该签哪些、去哪个网址、用哪个账号
freeall record pixai --status ok --gained 10000 --balance 53000 --unit credits --streak 2
freeall record altare --status ok --via human --note "手动领取"
freeall track deepgram-200 --account you@example.com --balance 200 --unit USD --where https://console.deepgram.com
freeall report --out ./reports --png ./reports/today.png --json
```

`record` / `track` 会拒收疑似密钥、令牌、密码或兑换码，只能存引用（`--credential-ref`）。不在公共目录里的福利（黑客松奖励、
邀请活动）放在 `~/.freeall/catalog/<id>.yaml`，用 `freeall catalog validate --local` 校验。在服务器上运行时用
`freeall init --timezone Asia/Shanghai`（或环境变量 `FREEALL_TZ`），让「今天」按你的时区算。

## MCP

```json
{ "mcpServers": { "freeall": { "command": "freeall-mcp" } } }
```

工具：`doctor`、`onboard`、`onboard_mark`、`schedule_propose`、`list_offers`、`claim`、`checkin`、`plan`、`record`、`track`、
`report`。必须本人完成的步骤会以 `needs_human` 返回。`freeall doctor --agent claude-code|codex|cursor|gemini-cli`
会打印对应智能体的注册命令。

## 福利目录

收录门槛只有一条：**只收高价值**。每月价值 ≥ 10 美元或一次性 ≥ 50 美元，或者是该领域头部产品、有持续的实际价值。
等级：**S** 每月 ≥ 50 美元或一次性 ≥ 200 美元，或该领域标杆 · **A** 每月 ≥ 10 美元或一次性 ≥ 50 美元 ·
**B** 该领域头部产品、有持续实际价值。每一行写清送什么、价值、需要什么、地区、频率、截止日期和最后核实日期。
每项一个 YAML 文件，经过 Schema 校验，每天检查链接。

<!-- CATALOG:START -->
当前收录 **51** 项有效福利 — 一次性领取: **18** · 每日签到: **7** · 长期免费额度: **26**

### 大模型 API

_在自己的代码里调用前沿与开源大模型：对话、推理、长上下文。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| S | [Gemini API free tier](https://aistudio.google.com/api-keys) | 谷歌 Gemini 大模型 API 免费档 | AI Studio Key 免费调用 Gemini Flash / Flash-Lite / Gemma（限速） | ≈$20/月 | G | 长期免费 | 全球（不含 CN） | — | 2026-12-11 |
| A | [Cloudflare Workers AI](https://dash.cloudflare.com) | Cloudflare 无服务器 AI 推理 API | 每天 10,000 Neurons 免费额度（UTC 0 点重置）+ Workers 免费套餐 | ≈$10/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| A | [Fortytwo free tier](https://platform.fortytwo.network) | OpenAI 兼容大模型 API（:free 免费模型） | 免费档：每天 300 万输入 + 100 万输出 token，10 RPM / 每小时 250 次，无需绑卡 | ≈$15/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-12 |
| A | [ModelScope API-Inference](https://modelscope.cn/my/myaccesstoken) | 魔搭社区免费模型推理 API | 每日免费调用额度（Qwen/DeepSeek/GLM/Kimi 等）+ 免费 CPU Notebook | ≈$15/月 | ✉️ 🪪 | 长期免费 | CN | — | 2026-12-11 |
| A | [Nebius AI Builder Program](https://dev.nebius.com/builders) | 开源模型推理/GPU 云 | 约 125 美元：推理 25 + GPU 云 25 + 合作方赠金 | $125 | ✉️ 📝 | 一次性 | 全球 | — | 2026-12-11 |
| A | [NVIDIA NIM free endpoints](https://build.nvidia.com) | NVIDIA 托管开源模型 API（免费端点） | 数十个免费端点模型（Kimi/GLM/Nemotron 等），约 40 RPM，原型开发不计 token | ≈$20/月 | ✉️ 📱 | 长期免费 | 全球 | — | 2026-12-11 |
| A | [OpenMinds $300 balance](https://openminds.one) | API 余额赠送 | 每账号 $300 余额，API 暂停期间余额保留 | $300 | ✉️ | 一次性 | 全球 | — | 2026-12-23 |
| A | [OpenRouter free models](https://openrouter.ai/models?max_price=0) | 统一的大模型路由 API（含免费模型） | 免费模型每天 50 次（累计充值 10 美元后 1,000 次/天），20 RPM | ≈$10/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| A | [Qiniu Conatus free tokens](https://www.qiniu.com/ai/free-models/conatus-2026) | 七牛云 Conatus 免费大模型（100 万上下文） | 活动期间每天 1 亿 token 免费 | ≈$100 | 📱 🪪 | 一次性 | CN | 2026-12-31 | 2026-12-12 |
| A | [Z.ai GLM Flash models](https://z.ai) | 智谱 GLM 国际版 API（Flash 系列免费） | GLM-4.7-Flash、GLM-4.6V-Flash 视觉等 Flash 模型 0 元不限量 | ≈$10/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| B | [China Mobile MoMA 25M tokens](https://ecloud.10086.cn/op-help-center/doc/article/92837) | 移动云 MoMA 模型 Token | 2500 万 Token，资格以官方页面为准 | ≈$10 | 📱 | 一次性 | CN | 2026-12-31 | 2026-12-23 |
| B | [Groq free plan](https://console.groq.com/keys) | 超快 LLM 推理 API | 免费调用 gpt-oss-120b/20b、Qwen、Whisper（按日限次） | ≈$5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-12 |
| B | [Sakana Code $10 credits](https://console.sakana.ai/login) | Sakana API 控制台额度 | 一次性 $10 额度，前 5000 个账号，发放后一个月有效 | $10 | ✉️ | 一次性 | 全球 | 2027-01-31 | 2026-12-23 |
| B | [Volcengine Ark new-user quota](https://console.volcengine.com/ark) | 火山方舟（豆包大模型 API） | 每个模型 50 万免费 token（安心体验模式到量即停不扣费） | ≈$15 | 📱 | 一次性 | CN | — | 2026-12-11 |

### AI 图片与视频

_用文字或参考图生成图片和视频。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| A | [Google Flow](https://flow.google.com) | 谷歌 Veo 视频/图片创作 | 每天 50 积分（约 5 条 Veo 3.1 Lite 视频），不累积 | ≈$15/月 | G | 长期免费 | 全球（不含 CN） | — | 2026-12-11 |
| B | [Civitai Blue Buzz](https://civitai.com/user/buzz-dashboard) | 模型社区 + 在线图片/视频生成 | 每日任务送 Blue Buzz（首帖、点赞、关注、生成反馈等），注册送 100；可用于安全内容生成与 LoRA 训练 | ≈$5/月 | ✉️ | 每日 | 全球 | — | 2026-12-12 |
| B | [Dreamina](https://dreamina.capcut.com) | 剪映国际版 AI 图片/视频（海外即梦） | 每日免费积分（美区约 120，各地区不同），距上次领取满 24 小时可再领，当日过期 | ≈$8/月 | ✉️ | 每 24 小时 | 全球 | — | 2026-12-11 |
| B | [HeyGen Free plan](https://app.heygen.com) | AI 数字人视频生成 | 每月 3 条带水印视频（每条 ≤1 分钟），可用 Avatar 6 与 Video Agent，无需绑卡 | ≈$5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-12 |
| B | [Kling AI](https://kling.ai) | 快手可灵 AI 视频/图片 | 免费账号每月可领一次登录积分（每日登录积分仅限付费会员） | ≈$3/月 | ✉️ | 每月 | 全球 | — | 2026-12-11 |
| B | [Krea Free](https://www.krea.ai) | 实时 AI 图片/视频生成 | 每天 100 计算单位，不累积 | ≈$5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| B | [Leonardo.Ai Free](https://app.leonardo.ai) | AI 绘图/视频平台 | 每天 150 个快速 token，不累积 | ≈$6/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| B | [PixAI](https://pixai.art) | 二次元 AI 绘图 | 每日签到领 10,000 积分 + 7 天连签奖励，积分不过期 | ≈$7/月 | ✉️ | 每日 | 全球 | — | 2026-12-11 |
| B | [PixVerse](https://app.pixverse.ai) | AI 视频生成 | 每天首次登录送 30 积分（当日过期），注册另送 60 | ≈$5/月 | ✉️ | 每日 | 全球 | — | 2026-12-11 |
| B | [Runway welcome credits](https://app.runwayml.com) | 顶级 AI 视频（Gen 系列） | 免费版一次性 125 积分 | ≈$12 | ✉️ | 一次性 | 全球 | — | 2026-12-11 |

### 语音与音频

_语音转文字、逼真配音、配音翻译与音乐生成。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| S | [Deepgram $200](https://console.deepgram.com/signup) | 语音转文字/TTS/语音智能体 API | 注册送 200 美元，无需信用卡，不过期 | $200 | ✉️ | 一次性 | 全球 | — | 2026-12-11 |
| B | [ElevenLabs Free](https://elevenlabs.io/app) | 顶级 AI 配音/语音/音乐 | 每月 10,000 积分（约 10 分钟语音），非商用需署名，不累积 | ≈$3/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-12 |
| B | [Suno Free](https://suno.com) | 顶级 AI 音乐生成 | 每天 50 积分（约 10 首歌），无商用权 | ≈$6/月 | G | 长期免费 | 全球（不含 CN） | — | 2026-12-11 |

### 编程智能体与应用生成

_帮你写代码、直接生成并上线应用的 AI 编程工具。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| A | [GitHub Copilot Free](https://github.com/copilot) | GitHub 官方 AI 写代码助手 | 每月 2,000 次补全 + 少量对话/智能体额度，无需信用卡 | $10/月 | 🐙 | 长期免费 | 全球 | — | 2026-12-12 |
| B | [Bolt.new Free](https://bolt.new) | 浏览器里对话生成全栈 App | 免费版每月 100 万 token（每天上限 30 万） | ≈$3/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| B | [Kiro Pro first-upgrade trial](https://app.kiro.dev) | 亚马逊 AI 智能体 IDE | 首次升级 Pro：当月剩余免费 + 500 试用积分 | ≈$40 | ✉️ 💳 | 一次性 | 全球 | — | 2026-12-11 |
| B | [Lovable Free](https://lovable.dev) | 对话生成网站/全栈应用 | 每天 5 个建造点（每月上限 30）+ 每月 Cloud/AI 赠送额度 | ≈$7.5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-12 |
| B | [v0 Free](https://v0.app) | Vercel AI 前端生成 | 免费版每月 5 美元额度 | $5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |

### AI 智能体与助手

_能调研、浏览网页、做幻灯片、回答问题的通用智能体。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| B | [Genspark](https://www.genspark.ai) | AI 超级智能体工作台 | 每天登录送 100 积分（24 小时过期，终身免费总量有限） | ≈$7.5/月 | ✉️ | 每日 | 全球 | — | 2026-12-11 |
| B | [Manus Free](https://manus.im) | 通用 AI 智能体 | 每天自动补到 300 积分（不累积），每月上限 1,500 | ≈$7.5/月 | ✉️ | 长期免费 | 全球（不含 CN） | — | 2026-12-11 |

### 云计算、算力与托管

_云平台赠金、GPU、沙箱与永久免费服务器，用来跑你的项目。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| S | [AWS Free Plan up to $200](https://aws.amazon.com/free/) | 亚马逊云（含 Bedrock） | 注册送 100 美元 + 完成引导任务再得最多 100 美元（6 个月内） | $200 | ✉️ 📱 💳 | 一次性 | 全球 | — | 2026-12-12 |
| S | [Azure free account $200](https://azure.microsoft.com/en-us/pricing/purchase-options/azure-account) | 微软 Azure（含 Azure OpenAI） | 200 美元 30 天赠金 + 12 个月热门服务 + 65 项永久免费 | $200 | ✉️ 📱 💳 | 一次性 | 全球 | — | 2026-12-11 |
| S | [Docker Sandboxes $250](https://www.docker.com/c/sbx-promo/) | Docker 编程智能体云沙箱 | 一次性 250 美元算力（平时 25 美元），兑换后 6 个月有效 | $250 | ✉️ 💳 | 一次性 | 全球 | 2027-01-31 | 2026-12-11 |
| S | [Google Cloud $300 trial](https://cloud.google.com/free) | 谷歌云（含 Vertex AI / Gemini） | 新用户 300 美元赠金（90 天）+ 20 多项永久免费产品 | $300 | G 💳 | 一次性 | 全球（不含 CN） | — | 2026-12-11 |
| S | [Kaggle Notebooks GPU](https://www.kaggle.com/code) | 免费 GPU/TPU 云笔记本 | 每周约 30 小时免费 GPU（P100/T4）+ TPU 配额 | ≈$40/月 | ✉️ 📱 | 长期免费 | 全球 | — | 2026-12-11 |
| S | [Oracle Cloud Always Free](https://signup.cloud.oracle.com) | 永久免费云主机 | ARM 2 核 12G + 2 台 AMD 小鸡 + 200G 块存储 + 每月 10TB 流量 + 2 个自治数据库，永久免费 | ≈$30/月 | ✉️ 📱 💳 | 长期免费 | 全球 | — | 2026-12-11 |
| A | [AMD AI Developer Program credit](https://developer.amd.com/cloud-credit/) | AMD Instinct GPU 云 | 审核通过送 100 美元 GPU 云额度（约 50 GPU 时） | $100 | ✉️ 📝 | 一次性 | 全球 | — | 2026-12-11 |
| A | [E2B $100](https://e2b.dev) | AI 智能体代码沙箱云 | Hobby 套餐 100 美元额度 | $100 | ✉️ 💳 | 一次性 | 全球 | — | 2026-12-11 |
| B | [Altare](https://altare.gg) ⚠️ | 永久免费云主机/容器 | 永久免费套餐 + 每日签到 Bolts（13.33 起，连签递增，上限 20），可兑换永久资源 | ≈$4/月 | ✉️ | 每日 | 全球 | — | 2026-12-11 |
| B | [Render free tier](https://dashboard.render.com/register) | 网站/服务托管平台免费档 | 免费 Web 服务（每月 750 小时，闲置 15 分钟休眠）+ 静态站 + Postgres（30 天） | ≈$7/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |

### 开发者工具

_IDE、云端开发环境和各类专业开发平台。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| S | [JetBrains IDEs non-commercial](https://www.jetbrains.com/non-commercial) | JetBrains 全家 IDE 非商用免费 | WebStorm/Rider/CLion/RustRover/RubyMine/DataGrip 非商业用途免费（按年续） | ≈$25/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-11 |
| A | [GitHub Codespaces](https://github.com/codespaces) | 浏览器里的云端开发机 | 个人账号每月 120 核时（2 核机器 60 小时）+ 15GB 存储 | ≈$12/月 | 🐙 | 长期免费 | 全球 | — | 2026-12-11 |
| B | [Gainflow Free credits](https://gainflow.ai/monitors) | 网站与 API 监控 | 每月 1000 免费 credits，无需绑卡 | ≈$5/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-23 |
| B | [Replit Pro 2 months free](https://replit.com/holiday-promo-2026) | Replit Pro 订阅 | Pro 免费 2 个月，无需绑卡，需公司域名邮箱验证 | ≈$40 | ✉️ | 一次性 | 全球 | 2026-12-31 | 2026-12-23 |

### 黑客松与活动福利

_参加线上黑客松和活动拿到的福利：授权码、API 额度等。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| A | [Cloud9 x JetBrains hackathon codes](https://cloud9.devpost.com) | 线上黑客松，报名即送 JetBrains 授权 | 每位报名者 All Products Pack + AI Ultimate 各 2 个月（送完即止） | ≈$120 | ✉️ | 一次性 | 全球 | 2027-01-12 | 2026-12-11 |

### 搜索与数据

_向量嵌入、重排序、网页搜索与抓取 API，用于检索和数据处理。_

| 级 | 产品 | 是什么 | 送什么 | 价值 | 需要 | 频率 | 地区 | 截止 | 核实 |
|---|---|---|---|---|---|---|---|---|---|
| A | [Keenable Search API Free](https://app.keenable.ai/signup) | 网页搜索 API | 每月 10 万次免费请求，无需绑卡 | ≈$20/月 | ✉️ | 长期免费 | 全球 | — | 2026-12-23 |
| A | [Voyage AI free tokens](https://dash.voyageai.com) | 顶级向量/重排模型 API | 每个模型前 2 亿 token 免费 | ≈$100 | ✉️ | 一次性 | 全球 | — | 2026-12-11 |

图例：✉️ 邮箱 · 📱 手机 · 💳 银行卡 · 🪪 实名 · 🐙 GitHub · G 谷歌账号 · 🖥️ 桌面端 · 📝 需审核 · ⚠️ 该站条款禁止自动化，仅提供 SOP。≈ 为 FreeAll 估值。表格由 `freeall catalog readme` 自动生成。
<!-- CATALOG:END -->

带 ≈ 的金额是 FreeAll 的估算。福利随时会变，使用前请看核实日期并以官方页面为准。

## 隐私

凭据存在系统钥匙串，浏览器登录态存在本地配置目录。日报是本地文件，不发任何外部请求。没有 FreeAll 服务器，也不上传任何数据。

## 架构

```
catalog/*.yaml ─┐            ┌─ adapters/<channel>.py  claim() · checkin() · balance()
sop/*.md ───────┼─ freeall ──┼─ core/  scheduler · retry · state · human gate · keyring store
                │   CLI/MCP  └─ report/ Jinja2 → single-file HTML
                └─ CI: schema validation, daily link-check, README table regeneration
```

适配器刻意写得很小。浏览器适配器用 Playwright，每个渠道一个持久化配置目录，选择器尽力而为；每个适配器都声明
`selectors_verified`，在维护者对照线上网站确认之前，结果会带 `unverified_selectors` 标记。API 适配器用 `httpx` 调用厂商官方接口。
README 里的图片都由演示数据生成：`python tools/readme_assets.py`。

## 参与贡献

欢迎提交新福利，只要过得了门槛：**高价值、官方、公开**。请先读 [CONTRIBUTING.md](CONTRIBUTING.md)，用 *New offer*
issue 模板，或直接提交一个 YAML 文件加对应 SOP 的 PR。`freeall catalog validate` 必须通过。

## Star 趋势

[![Star History Chart](https://api.star-history.com/svg?repos=gjx55067hhh/FreeAll&type=Date&theme=dark)](https://star-history.com/#gjx55067hhh/FreeAll&Date)

## 免责声明

FreeAll 与上面列出的任何厂商都没有关联。所有信息整理自公开页面，可能随时变化，一切以厂商条款为准。请自行遵守各服务的条款，并为自己的账号负责。

MIT © FreeAll contributors
