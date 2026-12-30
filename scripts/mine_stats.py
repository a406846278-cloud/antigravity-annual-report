#!/usr/bin/env python3
"""
Mine local Antigravity usage telemetry into a structured JSON summary.
Zero external dependencies (Python 3 standard library only).
"""
import argparse
import glob
import json
import os
import re
import sqlite3
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone


def parse_ts(ts_str, tz):
    if not ts_str:
        return None
    try:
        s = ts_str.replace("Z", "+00:00")
        m = re.match(r"^(.*\.\d{6})\d+([+-]\d{2}:\d{2})$", s)
        if m:
            s = m.group(1) + m.group(2)
        return datetime.fromisoformat(s).astimezone(tz)
    except Exception:
        return None


def map_model_family(model_id):
    ml = (model_id or "").lower()
    if "neon" in ml:
        return "Gemini 4 Neon"
    if "hydrogen" in ml:
        return "Gemini 4 Hydrogen"
    if "carbon" in ml:
        return "Gemini 4 Carbon"
    if "helium" in ml:
        return "Gemini Helium"
    if "3.8-flash" in ml or "flash" in ml:
        return "Gemini Flash"
    if "claude" in ml:
        return "Claude 5.5"
    return "其他模型"


def fetch_api_conversations():
    ls_addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS")
    csrf = os.environ.get("ANTIGRAVITY_CSRF_TOKEN")
    api_convs = {}
    if not (ls_addr and csrf):
        return api_convs
    page_token = None
    for _ in range(50):
        body = {"pageSize": 100, "includeArchived": True}
        if page_token:
            body["pageToken"] = page_token
        req = urllib.request.Request(
            f"http://{ls_addr}/product.v1.ConversationService/ListConversations",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": csrf,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for c in data.get("conversations", []):
                    api_convs[c["id"]] = c
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        except Exception:
            break
    return api_convs


def read_db_summaries(db_path):
    db_convs = {}
    if not os.path.exists(db_path):
        return db_convs
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        cur = con.cursor()
        for row in cur.execute(
            "SELECT conversation_id, title, preview, step_count, last_modified_time, "
            "workspace_uris, project_id, parent_conversation_id, nesting_depth "
            "FROM conversation_summaries"
        ):
            db_convs[row[0]] = {
                "id": row[0],
                "title": row[1],
                "preview": row[2],
                "step_count": row[3],
                "last_modified_time": row[4],
                "workspace_uris": row[5],
                "project_id": row[6],
                "parent_conversation_id": row[7],
                "nesting_depth": row[8],
            }
        con.close()
    except Exception:
        pass
    return db_convs


def main():
    parser = argparse.ArgumentParser(description="Mine local Antigravity usage statistics.")
    parser.add_argument("--year", default="all", help="Filter year (e.g. 2026) or 'all'")
    parser.add_argument("--tz", type=int, default=8, help="Timezone UTC offset in hours (default: 8)")
    parser.add_argument("--exclude-id", default="", help="Conversation ID to exclude")
    home = os.path.expanduser("~")
    parser.add_argument("--base-dir", default=os.path.join(home, ".gemini", "antigravity"), help="Antigravity data dir")
    parser.add_argument("--config-dir", default=os.path.join(home, ".gemini", "config"), help="Gemini config dir")
    parser.add_argument("--out", required=True, help="Output JSON path")
    args = parser.parse_args()

    tz = timezone(timedelta(hours=args.tz))
    target_year = None if args.year.lower() == "all" else int(args.year)
    exclude_id = args.exclude_id.strip()

    api_convs = fetch_api_conversations()
    db_convs = read_db_summaries(os.path.join(args.base_dir, "conversation_summaries.db"))

    brain_dir = os.path.join(args.base_dir, "brain")
    conv_dirs = [d for d in os.listdir(brain_dir) if os.path.isdir(os.path.join(brain_dir, d))] if os.path.exists(brain_dir) else []

    total_input_tokens = 0
    total_cache_read_tokens = 0
    total_output_tokens = 0

    model_counts = Counter()
    model_tokens = defaultdict(int)
    model_family_counts = Counter()
    model_family_tokens = defaultdict(int)
    tool_counts = Counter()
    subagent_types = Counter()

    hourly_user_msgs = Counter()
    weekday_user_msgs = Counter()
    daily_user_msgs = Counter()
    daily_convs = defaultdict(set)
    daily_tokens = defaultdict(int)

    user_msg_count = 0
    user_char_count = 0
    planner_resp_count = 0
    thinking_steps = 0
    total_tool_calls = 0

    conv_stats = []
    late_night_events = []
    artifact_counts = Counter()
    artifact_total_bytes = 0

    for cid in conv_dirs:
        if exclude_id and cid == exclude_id:
            continue
        cpath = os.path.join(brain_dir, cid)
        tpath = os.path.join(cpath, ".system_generated", "logs", "transcript.jsonl")
        if not os.path.exists(tpath):
            continue

        c_user_msgs = 0
        c_planner = 0
        c_tools = 0
        c_in = 0
        c_cache = 0
        c_out = 0
        c_first_ts = None
        c_last_ts = None
        c_models = Counter()
        c_first_user_text = ""
        has_matching_year = False

        with open(tpath, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                ts = parse_ts(obj.get("created_at"), tz)
                if target_year and ts and ts.year != target_year:
                    continue
                if ts:
                    has_matching_year = True
                    if c_first_ts is None or ts < c_first_ts:
                        c_first_ts = ts
                    if c_last_ts is None or ts > c_last_ts:
                        c_last_ts = ts
                    daily_convs[ts.strftime("%Y-%m-%d")].add(cid)

                stype = obj.get("type", "UNKNOWN")
                if stype == "USER_INPUT":
                    c_user_msgs += 1
                    user_msg_count += 1
                    content = obj.get("content", "")
                    if isinstance(content, list):
                        content = " ".join(str(x) for x in content)
                    elif not isinstance(content, str):
                        content = str(content)
                    user_char_count += len(content)
                    if not c_first_user_text and content.strip():
                        c_first_user_text = content.strip()[:120]
                    if ts:
                        hourly_user_msgs[ts.hour] += 1
                        weekday_user_msgs[ts.weekday()] += 1
                        daily_user_msgs[ts.strftime("%Y-%m-%d")] += 1
                        if 0 <= ts.hour < 5:
                            late_night_events.append((ts, cid, content.strip()[:80]))

                elif stype == "PLANNER_RESPONSE":
                    c_planner += 1
                    planner_resp_count += 1
                    m = obj.get("model") or "unknown"
                    fam = map_model_family(m)
                    model_counts[m] += 1
                    model_family_counts[fam] += 1
                    c_models[m] += 1
                    in_t = obj.get("input_tokens") or 0
                    cache_t = obj.get("cache_read_tokens") or 0
                    out_t = obj.get("output_tokens") or 0
                    total_input_tokens += in_t
                    total_cache_read_tokens += cache_t
                    total_output_tokens += out_t
                    c_in += in_t
                    c_cache += cache_t
                    c_out += out_t
                    model_tokens[m] += in_t + out_t
                    model_family_tokens[fam] += in_t + out_t
                    if ts:
                        daily_tokens[ts.strftime("%Y-%m-%d")] += in_t + out_t
                    if obj.get("thinking"):
                        thinking_steps += 1
                    for tc in obj.get("tool_calls") or []:
                        c_tools += 1
                        total_tool_calls += 1
                        tname = tc.get("name") or tc.get("tool_name") or "unknown"
                        tool_counts[tname] += 1
                        if tname == "invoke_subagent":
                            tc_args = tc.get("arguments") or tc.get("args") or {}
                            if isinstance(tc_args, str):
                                try:
                                    tc_args = json.loads(tc_args)
                                except Exception:
                                    tc_args = {}
                            if isinstance(tc_args, dict):
                                st = str(tc_args.get("TypeName") or tc_args.get("type_name") or "unknown").strip('"')
                                subagent_types[st] += 1

        if target_year and not has_matching_year:
            continue

        # Count artifacts in this conversation
        for root, _, files in os.walk(cpath):
            if ".system_generated" in root or "scratch" in root or "browser_sandbox" in root:
                continue
            for fn in files:
                if fn.endswith(".metadata.json") or fn.endswith(".resolved") or ".resolved." in fn:
                    continue
                ext = os.path.splitext(fn)[1].lower() or "(none)"
                artifact_counts[ext] += 1
                try:
                    artifact_total_bytes += os.path.getsize(os.path.join(root, fn))
                except Exception:
                    pass

        api_info = api_convs.get(cid, {})
        db_info = db_convs.get(cid, {})
        title = (
            api_info.get("annotations", {}).get("title")
            or db_info.get("title")
            or api_info.get("state", {}).get("summary")
            or c_first_user_text
            or "(无标题)"
        )
        parent_id = (
            api_info.get("metadata", {}).get("parentConversationId")
            or db_info.get("parent_conversation_id")
            or ""
        )

        conv_stats.append({
            "id": cid,
            "title": title,
            "is_subagent": bool(parent_id),
            "user_msgs": c_user_msgs,
            "planner_steps": c_planner,
            "tool_calls": c_tools,
            "input_tokens": c_in,
            "cache_tokens": c_cache,
            "output_tokens": c_out,
            "total_tokens": c_in + c_out,
            "first_ts": c_first_ts.isoformat() if c_first_ts else None,
            "last_ts": c_last_ts.isoformat() if c_last_ts else None,
        })

    # Active days & longest streak
    active_dates = sorted(daily_convs.keys())
    longest_streak = 0
    cur_streak = 0
    prev_d = None
    streak_range = [None, None]
    cur_start = None
    for ds in active_dates:
        d = datetime.strptime(ds, "%Y-%m-%d").date()
        if prev_d and (d - prev_d).days == 1:
            cur_streak += 1
        else:
            cur_streak = 1
            cur_start = ds
        if cur_streak > longest_streak:
            longest_streak = cur_streak
            streak_range = [cur_start, ds]
        prev_d = d

    span_days = 0
    if active_dates:
        d0 = datetime.strptime(active_dates[0], "%Y-%m-%d").date()
        d1 = datetime.strptime(active_dates[-1], "%Y-%m-%d").date()
        span_days = (d1 - d0).days + 1

    # Customizations
    def list_dirs(p):
        return sorted([d for d in os.listdir(p) if os.path.isdir(os.path.join(p, d))]) if os.path.exists(p) else []

    def list_files(p):
        return sorted([f for f in os.listdir(p) if os.path.isfile(os.path.join(p, f))]) if os.path.exists(p) else []

    installed_plugins = list_dirs(os.path.join(args.config_dir, "plugins"))
    custom_skills = list_dirs(os.path.join(args.config_dir, "skills"))
    agents_skills = list_dirs(os.path.join(home, ".agents", "skills"))
    custom_rules = list_files(os.path.join(args.config_dir, "rules"))

    total_all_tokens = total_input_tokens + total_cache_read_tokens + total_output_tokens
    cache_hit_rate = round(
        (total_cache_read_tokens / (total_input_tokens + total_cache_read_tokens) * 100), 1
    ) if (total_input_tokens + total_cache_read_tokens) > 0 else 0.0

    night_msgs = sum(hourly_user_msgs[h] for h in [21, 22, 23, 0, 1, 2, 3, 4])
    after_midnight_msgs = sum(hourly_user_msgs[h] for h in [0, 1, 2, 3, 4])
    peak_hour = max(range(24), key=lambda h: hourly_user_msgs[h]) if user_msg_count > 0 else 0

    model_families_ranked = [
        {
            "name": k,
            "steps": v,
            "pct": round(v / planner_resp_count * 100, 1) if planner_resp_count else 0.0,
            "tokens": model_family_tokens[k],
        }
        for k, v in model_family_counts.most_common()
    ]

    summary = {
        "generated_at": datetime.now(tz).strftime("%Y-%m-%d %H:%M"),
        "year_filter": args.year,
        "first_active_date": active_dates[0] if active_dates else None,
        "last_active_date": active_dates[-1] if active_dates else None,
        "active_days_count": len(active_dates),
        "span_days": span_days,
        "longest_streak": longest_streak,
        "streak_range": streak_range,
        "total_workspaces": len(conv_stats),
        "top_level_convs": sum(1 for c in conv_stats if not c["is_subagent"]),
        "subagent_convs": sum(1 for c in conv_stats if c["is_subagent"]),
        "user_msg_count": user_msg_count,
        "user_char_count": user_char_count,
        "planner_resp_count": planner_resp_count,
        "thinking_steps": thinking_steps,
        "total_tool_calls": total_tool_calls,
        "total_input_tokens": total_input_tokens,
        "total_cache_read_tokens": total_cache_read_tokens,
        "total_output_tokens": total_output_tokens,
        "total_all_tokens": total_all_tokens,
        "cache_hit_rate": cache_hit_rate,
        "peak_hour": peak_hour,
        "peak_hour_msgs": hourly_user_msgs[peak_hour],
        "night_msgs": night_msgs,
        "night_pct": round(night_msgs / user_msg_count * 100, 1) if user_msg_count else 0.0,
        "after_midnight_msgs": after_midnight_msgs,
        "after_midnight_pct": round(after_midnight_msgs / user_msg_count * 100, 1) if user_msg_count else 0.0,
        "hourly_user_msgs": [hourly_user_msgs[h] for h in range(24)],
        "weekday_user_msgs": [weekday_user_msgs[w] for w in range(7)],
        "daily_activity": [
            [d[5:], len(daily_convs[d]), daily_user_msgs[d], round(daily_tokens[d] / 1e6, 2)]
            for d in active_dates
        ],
        "model_families": model_families_ranked,
        "top_tools": tool_counts.most_common(15),
        "subagent_types": dict(subagent_types),
        "artifact_counts": dict(artifact_counts.most_common(15)),
        "artifact_total_count": sum(artifact_counts.values()),
        "artifact_total_mb": round(artifact_total_bytes / (1024 * 1024), 1),
        "installed_plugins": installed_plugins,
        "custom_skills": sorted(list(set(custom_skills + agents_skills))),
        "custom_rules": custom_rules,
        "latest_night_events": [
            {"date": t.strftime("%m-%d"), "time": t.strftime("%H:%M"), "text": txt}
            for t, _, txt in sorted(late_night_events, key=lambda x: (x[0].hour, x[0].minute), reverse=True)[:8]
        ],
        "top_convs_by_tokens": sorted(conv_stats, key=lambda x: x["total_tokens"], reverse=True)[:12],
        "all_titles": [
            {
                "id": c["id"],
                "title": c["title"],
                "date": (c["first_ts"] or "")[:10],
                "msgs": c["user_msgs"],
                "steps": c["planner_steps"],
                "tools": c["tool_calls"],
                "tokens": c["total_tokens"],
                "is_sub": c["is_subagent"],
            }
            for c in sorted(conv_stats, key=lambda x: x["first_ts"] or "")
        ],
    }

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print(
        f"OK: mined {summary['total_workspaces']} workspaces ({summary['top_level_convs']} main + "
        f"{summary['subagent_convs']} subagents), {summary['active_days_count']} active days, "
        f"{summary['total_all_tokens']:,} total tokens -> {args.out}"
    )


if __name__ == "__main__":
    main()
