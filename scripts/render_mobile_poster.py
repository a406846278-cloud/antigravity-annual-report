#!/usr/bin/env python3
"""
Render a 1080px-wide (@2x Retina) mobile-shareable vertical PNG poster
from Antigravity usage stats JSON + curated persona/domain config JSON.
Uses local Microsoft Edge or Google Chrome headless — zero pip dependencies.
"""
import argparse
import html
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        shutil.which("msedge"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ]
    for p in candidates:
        if p and os.path.exists(p):
            return p
    return None


def fmt_cn_num(n):
    if n >= 1e8:
        return f"{n / 1e8:.2f}", "亿"
    if n >= 1e4:
        return f"{n / 1e4:.1f}", "万"
    return f"{n:,}", ""


def build_hourly_svg(hourly_msgs):
    w, h = 476, 132
    max_v = max(hourly_msgs) if hourly_msgs else 1
    max_v = max(max_v, 1)
    bar_w = 13.5
    gap = 6.3
    x0 = 4
    top_pad = 18
    bot_pad = 22
    chart_h = h - top_pad - bot_pad

    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" xmlns="http://www.w3.org/2000/svg">']
    parts.append("""
      <defs>
        <linearGradient id="gNight" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#818CF8"/>
          <stop offset="100%" stop-color="#4F46E5" stop-opacity="0.55"/>
        </linearGradient>
        <linearGradient id="gDay" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#38BDF8"/>
          <stop offset="100%" stop-color="#0284C7" stop-opacity="0.45"/>
        </linearGradient>
        <linearGradient id="gPeak" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="#FBBF24"/>
          <stop offset="100%" stop-color="#F97316"/>
        </linearGradient>
      </defs>
    """)
    # Baseline
    parts.append(f'<line x1="0" y1="{top_pad + chart_h}" x2="{w}" y2="{top_pad + chart_h}" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>')

    for hr in range(24):
        v = hourly_msgs[hr] if hr < len(hourly_msgs) else 0
        bh = max((v / max_v) * chart_h, 2) if v > 0 else 2
        x = x0 + hr * (bar_w + gap)
        y = top_pad + chart_h - bh
        is_peak = (v == max_v and v > 0)
        is_night = (hr >= 21 or hr <= 4)
        fill = "url(#gPeak)" if is_peak else ("url(#gNight)" if is_night else "url(#gDay)")
        op = "0.2" if v == 0 else "1"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="3.5" fill="{fill}" opacity="{op}"/>')
        if is_peak:
            parts.append(f'<text x="{x + bar_w/2:.1f}" y="{y - 5:.1f}" text-anchor="middle" fill="#FBBF24" font-size="10" font-weight="700" font-family="Consolas,monospace">{v}</text>')
        if hr % 3 == 0:
            parts.append(f'<text x="{x + bar_w/2:.1f}" y="{h - 5}" text-anchor="middle" fill="#94A3B8" font-size="10" font-family="Consolas,monospace">{hr:02d}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def build_radar_svg(radar_items):
    cx, cy, r = 130, 108, 56
    n = len(radar_items)
    if n < 3:
        return ""

    def pt(i, ratio):
        ang = -math.pi / 2 + (2 * math.pi * i) / n
        return cx + r * ratio * math.cos(ang), cy + r * ratio * math.sin(ang)

    parts = ['<svg viewBox="0 0 260 216" width="215" height="180" xmlns="http://www.w3.org/2000/svg">']
    for lvl in (0.33, 0.66, 1.0):
        pts = " ".join(f"{pt(i, lvl)[0]:.1f},{pt(i, lvl)[1]:.1f}" for i in range(n))
        parts.append(f'<polygon points="{pts}" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>')
    for i in range(n):
        x, y = pt(i, 1.0)
        parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x:.1f}" y2="{y:.1f}" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>')

    dpts = " ".join(f"{pt(i, item['val'])[0]:.1f},{pt(i, item['val'])[1]:.1f}" for i, item in enumerate(radar_items))
    parts.append(f'<polygon points="{dpts}" fill="rgba(129,140,248,0.28)" stroke="#818CF8" stroke-width="2"/>')
    for i, item in enumerate(radar_items):
        x, y = pt(i, item["val"])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#38BDF8"/>')
        lx, ly = pt(i, 1.27)
        anchor = "middle" if abs(lx - cx) < 10 else ("start" if lx > cx else "end")
        parts.append(f'<text x="{lx:.1f}" y="{ly + 4:.1f}" text-anchor="{anchor}" fill="#E2E8F0" font-size="11.5" font-weight="600">{html.escape(item["label"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def build_html(stats, cfg):
    year_label = html.escape(str(cfg.get("year_label", "2026")))
    persona_title = html.escape(cfg.get("persona_title", "反重力高能玩家"))
    persona_sub = html.escape(cfg.get("persona_subtitle", ""))
    date_span = f"{stats.get('first_active_date', '')} — {stats.get('last_active_date', '')}".replace("-", ".")

    tok_val, tok_unit = fmt_cn_num(stats.get("total_all_tokens", 0))
    out_val, out_unit = fmt_cn_num(stats.get("total_output_tokens", 0))
    active_days = stats.get("active_days_count", 0)
    span_days = stats.get("span_days", active_days)
    streak = stats.get("longest_streak", active_days)
    tool_calls = stats.get("total_tool_calls", 0)
    top_convs = stats.get("top_level_convs", 0)
    sub_convs = stats.get("subagent_convs", 0)
    art_cnt = stats.get("artifact_total_count", 0)
    art_mb = stats.get("artifact_total_mb", 0)
    cache_rate = stats.get("cache_hit_rate", 0)

    hourly_svg = build_hourly_svg(stats.get("hourly_user_msgs", [0] * 24))
    radar_svg = build_radar_svg(cfg.get("radar", [
        {"label": "全勤毅力", "val": 1.0},
        {"label": "深夜战力", "val": 0.9},
        {"label": "跨界广度", "val": 0.9},
        {"label": "工具编排", "val": 0.95},
        {"label": "生态定制", "val": 0.85},
    ]))

    # Domain bars
    domains = cfg.get("domains", [])
    max_dom_tok = max((d.get("tokens_m", 0) for d in domains), default=1) or 1
    dom_colors = [
        "linear-gradient(90deg,#818CF8,#38BDF8)",
        "linear-gradient(90deg,#F472B6,#FB7185)",
        "linear-gradient(90deg,#34D399,#2DD4BF)",
        "linear-gradient(90deg,#FBBF24,#F59E0B)",
        "linear-gradient(90deg,#A78BFA,#C084FC)",
    ]
    dom_html = []
    for i, d in enumerate(domains[:5]):
        pct = max((d.get("tokens_m", 0) / max_dom_tok) * 100, 5)
        col = dom_colors[i % len(dom_colors)]
        dom_html.append(f"""
        <div class="dom-item">
          <div class="dom-top">
            <span class="dom-name">{html.escape(d['name'])}</span>
            <span class="dom-val">{d['convs']}场 · {d['tokens_m']:.1f}M</span>
          </div>
          <div class="bar-bg"><div class="bar-in" style="width:{pct:.1f}%;background:{col}"></div></div>
          <div class="dom-desc">{html.escape(d.get('desc', ''))}</div>
        </div>""")

    # Epics
    epics_html = []
    for e in cfg.get("epics", [])[:6]:
        epics_html.append(f"""
        <div class="epic-card">
          <div class="epic-head">
            <span class="epic-rank">#{html.escape(str(e['rank']))}</span>
            <span class="epic-title">{html.escape(e['title'])}</span>
          </div>
          <div class="epic-meta">{html.escape(e['meta'])}</div>
          <div class="epic-foot">
            <span class="epic-tag">{html.escape(e.get('tag', ''))}</span>
            <span class="epic-tok">🔥 {html.escape(e['tok'])}</span>
          </div>
        </div>""")

    # Models stacked bar + legend
    models = stats.get("model_families", [])[:5]
    m_colors = ["#818CF8", "#38BDF8", "#34D399", "#FBBF24", "#F472B6"]
    m_segs = []
    m_legs = []
    for i, m in enumerate(models):
        c = m_colors[i % len(m_colors)]
        m_segs.append(f'<div style="width:{max(m["pct"], 2)}%;background:{c};height:100%"></div>')
        m_legs.append(f'<span class="m-leg"><i style="background:{c}"></i>{html.escape(m["name"])} <b>{m["pct"]}%</b></span>')

    # Plugins & skills pills
    plugins = stats.get("installed_plugins", [])
    skills = stats.get("custom_skills", [])
    pills_html = "".join(f'<span class="pill pill-p">🧩 {html.escape(p)}</span>' for p in plugins[:6])
    pills_html += "".join(f'<span class="pill pill-s">🛠️ {html.escape(s)}</span>' for s in skills[:4])

    # Midnight highlights
    night_hl = "".join(f'<li>{html.escape(x)}</li>' for x in cfg.get("midnight_highlights", [])[:3])
    hashtags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in cfg.get("hashtags", [])[:5])

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 540px;
    background: #080C17;
    color: #F8FAFC;
    font-family: "PingFang SC", "Microsoft YaHei UI", "Segoe UI", -apple-system, sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .poster {{
    width: 540px;
    padding: 26px 22px 24px;
    background:
      radial-gradient(circle at 12% 4%, rgba(99,102,241,0.34) 0%, transparent 38%),
      radial-gradient(circle at 92% 18%, rgba(6,182,212,0.22) 0%, transparent 35%),
      radial-gradient(circle at 50% 62%, rgba(139,92,246,0.14) 0%, transparent 45%),
      radial-gradient(circle at 85% 94%, rgba(245,158,11,0.18) 0%, transparent 36%),
      #080C17;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }}
  .hero {{
    padding: 22px 20px 18px;
    border-radius: 20px;
    background: linear-gradient(145deg, rgba(255,255,255,0.075), rgba(255,255,255,0.025));
    border: 1px solid rgba(255,255,255,0.13);
  }}
  .badge-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;
  }}
  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.6px;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(129,140,248,0.18);
    border: 1px solid rgba(129,140,248,0.38);
    color: #C7D2FE;
  }}
  .dot {{ width: 6px; height: 6px; border-radius: 50%; background: #34D399; }}
  .date-txt {{ font-size: 11px; font-family: Consolas, monospace; color: #94A3B8; }}
  .hero-title {{
    font-size: 25px;
    font-weight: 800;
    line-height: 1.25;
    background: linear-gradient(90deg, #FFFFFF 0%, #C7D2FE 55%, #7DD3FC 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 8px;
  }}
  .hero-sub {{
    font-size: 12.5px;
    line-height: 1.55;
    color: #CBD5E1;
  }}

  .kpi-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
  }}
  .kpi {{
    padding: 14px 15px;
    border-radius: 16px;
    background: rgba(255,255,255,0.045);
    border: 1px solid rgba(255,255,255,0.09);
  }}
  .kpi-lbl {{ font-size: 11px; color: #94A3B8; margin-bottom: 4px; }}
  .kpi-num {{ font-size: 24px; font-weight: 800; font-family: Consolas, monospace; line-height: 1.15; }}
  .kpi-num span {{ font-size: 12px; font-weight: 500; color: #94A3B8; margin-left: 3px; }}
  .kpi-sub {{ font-size: 11px; color: #94A3B8; margin-top: 4px; }}
  .c1 {{ color: #818CF8; }} .c2 {{ color: #38BDF8; }} .c3 {{ color: #34D399; }} .c4 {{ color: #FBBF24; }}

  .fun-strip {{
    padding: 10px 14px;
    border-radius: 12px;
    background: linear-gradient(90deg, rgba(99,102,241,0.16), rgba(6,182,212,0.12));
    border: 1px solid rgba(129,140,248,0.28);
    font-size: 12px;
    color: #E2E8F0;
    text-align: center;
    font-weight: 500;
  }}

  .card {{
    padding: 16px 16px 15px;
    border-radius: 18px;
    background: rgba(255,255,255,0.042);
    border: 1px solid rgba(255,255,255,0.09);
  }}
  .sec-head {{
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    margin-bottom: 10px;
  }}
  .sec-title {{ font-size: 14.5px; font-weight: 700; color: #F8FAFC; }}
  .sec-note {{ font-size: 11px; color: #94A3B8; font-family: Consolas, monospace; }}

  .night-stats {{
    display: flex;
    gap: 8px;
    margin-top: 8px;
  }}
  .ns-box {{
    flex: 1;
    padding: 8px 10px;
    border-radius: 11px;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.07);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11.5px;
    color: #CBD5E1;
  }}
  .ns-box b {{ font-family: Consolas, monospace; font-size: 14px; color: #FBBF24; }}
  .night-ul {{
    list-style: none;
    margin-top: 9px;
    display: flex;
    flex-direction: column;
    gap: 4px;
    font-size: 11.5px;
    color: #94A3B8;
  }}
  .night-ul li::before {{ content: "✦ "; color: #818CF8; }}

  .dom-list {{ display: flex; flex-direction: column; gap: 10px; }}
  .dom-top {{ display: flex; justify-content: space-between; font-size: 12.5px; margin-bottom: 4px; }}
  .dom-name {{ font-weight: 600; color: #F1F5F9; }}
  .dom-val {{ font-family: Consolas, monospace; font-size: 11.5px; color: #CBD5E1; }}
  .bar-bg {{ height: 7px; border-radius: 99px; background: rgba(255,255,255,0.08); overflow: hidden; }}
  .bar-in {{ height: 100%; border-radius: 99px; }}
  .dom-desc {{ font-size: 11px; color: #94A3B8; margin-top: 3px; }}

  .epic-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 9px;
  }}
  .epic-card {{
    padding: 11px 12px;
    border-radius: 13px;
    background: rgba(255,255,255,0.038);
    border: 1px solid rgba(255,255,255,0.08);
    display: flex;
    flex-direction: column;
    gap: 5px;
  }}
  .epic-head {{ display: flex; align-items: center; gap: 6px; }}
  .epic-rank {{
    font-family: Consolas, monospace;
    font-size: 10.5px;
    font-weight: 700;
    color: #818CF8;
    background: rgba(129,140,248,0.16);
    padding: 1px 5px;
    border-radius: 5px;
    flex-shrink: 0;
  }}
  .epic-title {{
    font-size: 12px;
    font-weight: 600;
    color: #F8FAFC;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }}
  .epic-meta {{ font-size: 10.5px; color: #94A3B8; font-family: Consolas, monospace; }}
  .epic-foot {{ display: flex; justify-content: space-between; align-items: center; margin-top: 2px; }}
  .epic-tag {{ font-size: 10px; color: #94A3B8; background: rgba(255,255,255,0.06); padding: 2px 6px; border-radius: 5px; }}
  .epic-tok {{ font-size: 11.5px; font-weight: 700; font-family: Consolas, monospace; color: #FBBF24; }}

  .m-bar {{
    height: 10px;
    border-radius: 99px;
    overflow: hidden;
    display: flex;
    gap: 2px;
    margin-bottom: 9px;
  }}
  .m-legs {{ display: flex; flex-wrap: wrap; gap: 8px 12px; margin-bottom: 12px; }}
  .m-leg {{ display: inline-flex; align-items: center; gap: 5px; font-size: 11px; color: #CBD5E1; }}
  .m-leg i {{ width: 8px; height: 8px; border-radius: 3px; display: inline-block; }}
  .m-leg b {{ font-family: Consolas, monospace; color: #F8FAFC; }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .pill {{
    font-size: 10.5px;
    font-family: Consolas, monospace;
    padding: 3px 8px;
    border-radius: 7px;
  }}
  .pill-p {{ background: rgba(56,189,248,0.12); border: 1px solid rgba(56,189,248,0.28); color: #BAE6FD; }}
  .pill-s {{ background: rgba(52,211,153,0.12); border: 1px solid rgba(52,211,153,0.28); color: #A7F3D0; }}

  .persona-row {{
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  .persona-left {{ flex: 1; display: flex; flex-direction: column; gap: 8px; }}
  .tags {{ display: flex; flex-wrap: wrap; gap: 6px; }}
  .tag {{
    font-size: 11px;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(129,140,248,0.16);
    border: 1px solid rgba(129,140,248,0.34);
    color: #E0E7FF;
  }}
  .outlook {{
    font-size: 11.5px;
    line-height: 1.55;
    color: #CBD5E1;
  }}
  .footer {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 4px 4px 0;
    font-size: 10.5px;
    color: #64748B;
    font-family: Consolas, monospace;
  }}
</style>
</head>
<body>
<div class="poster">
  <section class="hero">
    <div class="badge-row">
      <span class="badge"><span class="dot"></span>ANTIGRAVITY · {year_label} 年度报告</span>
      <span class="date-txt">{date_span}</span>
    </div>
    <h1 class="hero-title">{persona_title}</h1>
    <p class="hero-sub">{persona_sub}</p>
  </section>

  <section class="kpi-grid">
    <div class="kpi">
      <div class="kpi-lbl">连续全勤打卡</div>
      <div class="kpi-num c1">{active_days} / {span_days}<span>天</span></div>
      <div class="kpi-sub">最长连击 {streak} 天 · 满勤无断档</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">总处理 Token</div>
      <div class="kpi-num c2">{tok_val}<span>{tok_unit}</span></div>
      <div class="kpi-sub">缓存命中 {cache_rate}% · 输出 {out_val}{out_unit}</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">Agent 工具调用</div>
      <div class="kpi-num c3">{tool_calls:,}<span>次</span></div>
      <div class="kpi-sub">{top_convs} 主对话 + {sub_convs} 子代理</div>
    </div>
    <div class="kpi">
      <div class="kpi-lbl">沉淀文档与视觉资产</div>
      <div class="kpi-num c4">{art_cnt:,}<span>件</span></div>
      <div class="kpi-sub">累计产出 {art_mb} MB 知识与图像</div>
    </div>
  </section>

  <div class="fun-strip">✨ {html.escape(cfg.get('fun_equivalent', ''))}</div>

  <section class="card">
    <div class="sec-head">
      <span class="sec-title">🌙 24 小时昼夜节律</span>
      <span class="sec-note">峰值 {stats.get('peak_hour', 0):02d}:00 ({stats.get('peak_hour_msgs', 0)}条)</span>
    </div>
    {hourly_svg}
    <div class="night-stats">
      <div class="ns-box"><span>21:00–05:00 夜间</span><b>{stats.get('night_pct', 0)}%</b></div>
      <div class="ns-box"><span>00:00–05:00 零点后</span><b>{stats.get('after_midnight_pct', 0)}%</b></div>
    </div>
    <ul class="night-ul">{night_hl}</ul>
  </section>

  <section class="card">
    <div class="sec-head">
      <span class="sec-title">🎯 五大高能战场</span>
      <span class="sec-note">{top_convs} 场主对话聚类</span>
    </div>
    <div class="dom-list">{"".join(dom_html)}</div>
  </section>

  <section class="card">
    <div class="sec-head">
      <span class="sec-title">🏆 年度殿堂级 TOP 6 史诗对话</span>
      <span class="sec-note">按深度算力排序</span>
    </div>
    <div class="epic-grid">{"".join(epics_html)}</div>
  </section>

  <section class="card">
    <div class="sec-head">
      <span class="sec-title">⚡ 模型阵营与专属军火库</span>
      <span class="sec-note">{stats.get('planner_resp_count', 0):,} 次规划</span>
    </div>
    <div class="m-bar">{"".join(m_segs)}</div>
    <div class="m-legs">{"".join(m_legs)}</div>
    <div class="pills">{pills_html}</div>
  </section>

  <section class="card">
    <div class="sec-head">
      <span class="sec-title">🪪 {year_label} 年度人设认证</span>
      <span class="sec-note">POWER USER</span>
    </div>
    <div class="persona-row">
      <div class="persona-left">
        <div class="tags">{hashtags_html}</div>
        <p class="outlook">{html.escape(cfg.get('outlook', ''))}</p>
      </div>
      <div>{radar_svg}</div>
    </div>
  </section>

  <footer class="footer">
    <span>ANTIGRAVITY ANNUAL WRAPPED</span>
    <span>GENERATED {html.escape(stats.get('generated_at', '')[:10])}</span>
  </footer>
</div>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(description="Render 1080px mobile-shareable Antigravity annual poster PNG.")
    parser.add_argument("--stats", required=True, help="Path to annual_stats.json")
    parser.add_argument("--config", required=True, help="Path to poster_config.json")
    parser.add_argument("--out-png", required=True, help="Output PNG path")
    parser.add_argument("--out-html", default="", help="Optional output HTML path")
    parser.add_argument("--height", type=int, default=2170, help="Logical viewport height at 540px width (default 2170 -> 4340px @2x)")
    args = parser.parse_args()

    with open(args.stats, "r", encoding="utf-8") as f:
        stats = json.load(f)
    with open(args.config, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    html_str = build_html(stats, cfg)
    out_png = os.path.abspath(args.out_png)
    out_html = os.path.abspath(args.out_html) if args.out_html else os.path.splitext(out_png)[0] + ".html"
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    os.makedirs(os.path.dirname(out_html), exist_ok=True)

    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html_str)

    browser = find_browser()
    if not browser:
        print(f"WARN: No headless Edge/Chrome found. HTML saved to {out_html}", file=sys.stderr)
        sys.exit(2)

    file_url = Path(out_html).resolve().as_uri()
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        "--force-device-scale-factor=2",
        f"--window-size=540,{args.height}",
        f"--screenshot={out_png}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not os.path.exists(out_png):
        # Fallback for older Edge without =new
        cmd[1] = "--headless"
        res = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(out_png):
        size_kb = round(os.path.getsize(out_png) / 1024, 1)
        print(f"OK: rendered {out_png} ({size_kb} KB) using {os.path.basename(browser)}")
    else:
        print("ERROR:", res.stderr, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
