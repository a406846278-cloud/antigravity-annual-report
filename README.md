# Antigravity Annual Report Skill (反重力年度使用报告)

一键挖掘本地 **Google Antigravity（反重力）** 对话记录与元数据，生成属于你的 **年度 / 周期使用报告**：

- 📱 **1080px 高清手机分享长图 PNG**（暗黑星云卡片风，适合微信、朋友圈、小红书直接分享）
- 📊 **交互式 HTML 年度看板**（支持分章翻页 / 全览模式切换、悬停图表）
- 🔒 **100% 本地运行，零数据上传**：仅读取你本机 `~/.gemini/antigravity/` 下的对话日志与元数据
- 🪶 **零第三方 Python 依赖**：仅使用 Python 3 标准库 + 系统自带 Edge / Chrome 无头模式渲染 PNG，支持 Windows / macOS / Linux

---

## 报告包含哪些维度？

- **全勤与算力总览**：活跃天数、最长连续打卡、总处理 Token（输入 / 缓存命中率 / 输出）、工具调用总数、主对话与子代理分布、产出文档与图像资产统计
- **24 小时昼夜节律**：按本地时区绘制 24h 活跃柱状图、夜间与凌晨占比、最晚深夜高光时刻
- **高能战场聚类**：自动归类你的核心工作流领域（按算力 / 对话数 / 消息数）与年度殿堂级 TOP 6 史诗对话
- **模型阵营与专属军火库**：模型调用占比、高频工具排行，以及你已安装的 Plugins、自定义 Skills 和 Rules
- **年度认证人设名片**：五维能力雷达图、专属年度人设标签与新年寄语

---

## 快速安装

将本仓库克隆到你的 Antigravity 全局 Skills 目录即可自动生效：

### Windows (PowerShell)

```powershell
git clone https://github.com/a406846278-cloud/antigravity-annual-report.git "$env:USERPROFILE\.gemini\config\skills\antigravity-annual-report"
```

### macOS / Linux

```bash
git clone https://github.com/a406846278-cloud/antigravity-annual-report.git ~/.gemini/config/skills/antigravity-annual-report
```

> 也可以放到任意项目的 `.agents/skills/antigravity-annual-report` 目录下作为项目级 Skill 使用。

---

## 使用方式

安装完成后，在 Antigravity 中新开一个对话，直接说：

- 「帮我生成 2026 反重力年度使用报告，并输出适合手机分享的长图」
- 「做一个我的 Antigravity 使用回顾海报」
- 「统计一下我今年在反重力上的 Token、工具调用和熬夜记录」

Agent 会自动触发 `antigravity-annual-report` Skill，调用本地脚本完成数据挖掘、隐私过滤与 1080px 海报渲染。

---

## 目录结构

```text
antigravity-annual-report/
├── SKILL.md                          # Antigravity Skill 定义与执行规范
├── scripts/
│   ├── mine_stats.py                 # 本地日志与元数据全量统计脚本（零依赖）
│   └── render_mobile_poster.py       # 1080px Retina 手机长图 PNG 渲染脚本
├── LICENSE                           # MIT License
└── README.md
```

---

## 环境要求

- Python 3.8+
- 本地安装有 Microsoft Edge、Google Chrome 或 Chromium（用于无头模式将海报 HTML 渲染为 2x 高清 PNG）

## License

[MIT](./LICENSE)
