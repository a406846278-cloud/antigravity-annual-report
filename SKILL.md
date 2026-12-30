---
name: antigravity-annual-report
description: >-
  Generate a personalized Antigravity (反重力) annual or periodic usage report from local
  conversation transcripts, metadata, and customizations, outputting both an interactive
  HTML report artifact and a 1080px mobile-shareable vertical PNG poster (适合朋友圈、微信、小红书分享).
  Activate whenever the user asks for an Antigravity annual report, wrapped summary,
  usage review, monthly/yearly stats, or a mobile share card of their AI usage.
---

# Antigravity Annual Report Skill (反重力年度使用报告)

Generates a data-backed, visually polished Antigravity usage report (similar to Spotify Wrapped) directly from the user's local Antigravity history — **100% local, zero external dependencies, zero data upload**.

Outputs:
1. **Mobile-Shareable Vertical PNG Poster** (`1080px` wide @2x Retina, dark obsidian-aurora editorial style, ready for WeChat Moments / Xiaohongshu / phone sharing).
2. **Interactive HTML Report Artifact** (optional standalone side-pane dashboard with chapter tabs and interactive charts).

## Bundled Scripts

Both scripts use Python 3 standard library only (plus local Edge/Chrome headless for PNG rendering):

- `scripts/mine_stats.py` — Scans `~/.gemini/antigravity/brain/*/transcript.jsonl`, `conversation_summaries.db`, `ConversationService` API (when available), and `~/.gemini/config/` (plugins, skills, rules).
- `scripts/render_mobile_poster.py` — Renders a 1080px-wide mobile-shareable PNG poster (and its source HTML) from `annual_stats.json` + a curated `poster_config.json`.

Locate `<skill_dir>` as the directory containing this `SKILL.md` (typically `~/.gemini/config/skills/antigravity-annual-report` or `.agents/skills/antigravity-annual-report`).

## Workflow

### Step 1: Mine Local Usage Telemetry

Run `mine_stats.py` to collect verified metrics into the conversation's scratch directory:

**Windows (PowerShell):**
```powershell
python "<skill_dir>\scripts\mine_stats.py" `
  --year 2026 `
  --tz 8 `
  --exclude-id "$env:ANTIGRAVITY_CONVERSATION_ID" `
  --out "<scratch>\annual_stats.json"
```

**macOS / Linux (bash/zsh):**
```bash
python3 "<skill_dir>/scripts/mine_stats.py" \
  --year 2026 \
  --tz 8 \
  --exclude-id "$ANTIGRAVITY_CONVERSATION_ID" \
  --out "<scratch>/annual_stats.json"
```

Options:
- `--year YYYY`: Filter activity to a specific year (omit or pass `--year all` for all-time stats).
- `--tz N`: UTC offset in hours (default `8` for Beijing Time / CST).
- `--exclude-id <id>`: Exclude the current report-generation conversation so it does not skew metrics.

### Step 2: Curate Persona, Domains & Privacy Filter

Read `<scratch>/annual_stats.json` and craft `<scratch>/poster_config.json`:
1. **Cluster top-level conversations** into 4–5 meaningful domains based on actual titles (never fabricate numbers; sum exact `convs`, `msgs`, and `tokens` from `all_titles`).
2. **Privacy & Taste Check**: Never place sensitive personal health, private relationship, or credential-related conversation titles in the hero/epic spotlights; group personal reflections gently under a neutral category such as `"生活美学与个人思考"`.
3. **Persona & Highlights**: Synthesize a memorable persona title, 4–5 hashtags, 5 radar dimensions (`0.0`–`1.0`), top 4–6 epic conversations, and a warm outlook message for the next year.

Example `poster_config.json` schema:

```json
{
  "year_label": "2026",
  "persona_title": "深夜架构师 · 全栈反重力指挥官",
  "persona_subtitle": "这一年里，你用高密度指令与多 Agent 协作，把反重力打造成了全天候数字作战室。",
  "hashtags": ["#全勤打卡王", "#深夜灵感爆棚", "#全栈开发", "#Agent编排大师"],
  "fun_equivalent": "输出 320 万 Token ≈ 与 AI 合写 2 部《三体》全集",
  "midnight_highlights": [
    "03-14 01:40 深夜攻克分布式缓存并发 Bug",
    "11-11 03:20 年度最晚战绩：完成自动化部署流水线"
  ],
  "domains": [
    {"name": "💻 全栈工程与代码开发", "convs": 24, "msgs": 310, "tokens_m": 42.5, "desc": "后端重构、前端组件库、单元测试与性能调优"},
    {"name": "📊 数据分析与自动化", "convs": 12, "msgs": 140, "tokens_m": 18.2, "desc": "日志挖掘、可视化看板、定时任务编排"},
    {"name": "🎨 内容创作与设计", "convs": 9, "msgs": 85, "tokens_m": 9.6, "desc": "技术博客、海报排版、PPT 方案编制"},
    {"name": "🛠️ 系统运维与效率折腾", "convs": 11, "msgs": 64, "tokens_m": 5.4, "desc": "环境诊断、Skill 封装、本地备份脚本"}
  ],
  "epics": [
    {"rank": "01", "title": "微服务网关重构与压测", "meta": "96轮 · 312步 · 420工具", "tok": "1,850 万", "tag": "年度攻坚"},
    {"rank": "02", "title": "自动化数据看板搭建", "meta": "42轮 · 188步 · 260工具", "tok": "920 万", "tag": "效率利器"}
  ],
  "radar": [
    {"label": "全勤毅力", "val": 0.96},
    {"label": "深夜战力", "val": 0.88},
    {"label": "跨界广度", "val": 0.90},
    {"label": "工具编排", "val": 0.94},
    {"label": "生态定制", "val": 0.85}
  ],
  "outlook": "新的一年：愿代码零报错、灵感不停歇，也记得把深夜任务交给自动化，早点睡个好觉。"
}
```

### Step 3: Render Mobile-Shareable PNG Poster

Run `render_mobile_poster.py` to generate the 1080px-wide Retina PNG poster:

```bash
python "<skill_dir>/scripts/render_mobile_poster.py" \
  --stats "<scratch>/annual_stats.json" \
  --config "<scratch>/poster_config.json" \
  --out-png "<artifact_dir>/antigravity-annual-mobile-share.png" \
  --out-html "<scratch>/mobile-poster.html"
```

### Step 4: Visual Verification

ALWAYS inspect the rendered PNG using `read_file` to verify:
- No text clipping, overlap, or truncated charts
- No excessive blank space at the bottom (adjust `--height` if needed; default is `2170`)
- Crisp readability on mobile screens

Optionally also create a standalone interactive HTML artifact in the artifact directory if the user wants desktop interactive exploration alongside the mobile PNG.
