#!/usr/bin/env python3
"""Cross-Group Awareness: Build context file from gateway logs."""
import json, os, re, sys
from datetime import datetime, timezone, timedelta
from collections import defaultdict

# Try to load group names from Postgres audit log
def load_group_names():
    names = {}
    try:
        import subprocess
        psql = "/opt/homebrew/Cellar/postgresql@18/18.2/bin/psql"
        result = subprocess.run(
            [psql, "postgresql://postgres@localhost:15432/openclaw_audit",
             "-t", "-c",
             "SELECT chat_id, chat_name FROM messages WHERE chat_type='group' AND chat_name IS NOT NULL GROUP BY chat_id, chat_name;"],
            capture_output=True, text=True, timeout=5
        )
        for line in result.stdout.strip().splitlines():
            parts = line.strip().split("|")
            if len(parts) == 2:
                jid = parts[0].strip()
                name = parts[1].strip()
                if jid and name and name != "unknown":
                    names[jid] = name
    except Exception:
        pass
    return names

output_path = os.environ.get("OUTPUT", os.path.expanduser("~/.openclaw/workspace/groups-context.md"))
session_store_path = os.environ.get("SESSION_STORE", os.path.expanduser("~/.openclaw/agents/main/sessions/sessions.json"))
log_files_str = os.environ.get("LOG_FILES", "")
log_files = log_files_str.strip().split() if log_files_str.strip() else []

israel_tz = timezone(timedelta(hours=2))

# Load group names from DB
group_names = load_group_names()

# Load session store
session_keys = {}
try:
    with open(session_store_path) as f:
        store = json.load(f)
    for key, val in store.items():
        if ":group:" in key:
            jid = key.split(":group:")[-1]
            session_keys[jid] = {
                "key": key,
                "sessionId": val.get("sessionId", ""),
                "updatedAt": val.get("updatedAt", 0),
            }
except Exception:
    pass

# Parse messages from gateway logs
groups = defaultdict(list)

for log_file in log_files:
    if not os.path.exists(log_file):
        continue
    try:
        with open(log_file) as f:
            for line in f:
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                meta = entry.get("1", {})
                label = entry.get("2", "")
                ts_str = entry.get("time", "")

                # Inbound group messages
                if label == "inbound web message":
                    from_id = meta.get("from", "")
                    if "@g.us" not in from_id:
                        continue
                    body = meta.get("body", "")
                    if not body:
                        continue
                    groups[from_id].append({"ts": ts_str, "body": body, "is_self": False})

                # Outbound replies to groups
                elif label == "auto-reply sent (text)":
                    to_id = meta.get("to", "")
                    if "@g.us" not in to_id:
                        continue
                    text = meta.get("text", "")
                    if not text:
                        continue
                    groups[to_id].append({"ts": ts_str, "body": f"[Nova]: {text}", "is_self": True})

    except Exception as e:
        print(f"Error reading {log_file}: {e}", file=sys.stderr)

# Build context file
now = datetime.now(israel_tz)

with open(output_path, "w") as out:
    out.write(f"# Groups Context\n")
    out.write(f"_Auto-generated: {now.strftime('%Y-%m-%d %H:%M')} IST_\n\n")

    if not groups:
        out.write("_No group activity found in recent logs._\n")
    else:
        sorted_groups = sorted(
            groups.items(),
            key=lambda x: x[1][-1]["ts"] if x[1] else "",
            reverse=True
        )

        for jid, messages in sorted_groups:
            # Dedupe
            seen = set()
            unique_msgs = []
            for m in messages:
                key = m["body"][:120]
                if key not in seen:
                    seen.add(key)
                    unique_msgs.append(m)

            if not unique_msgs:
                continue

            sess = session_keys.get(jid, {})
            session_key = sess.get("key", f"agent:main:whatsapp:group:{jid}")
            group_name = group_names.get(jid, jid)

            out.write(f"## {group_name}\n")
            out.write(f"JID: `{jid}` | Session: `{session_key}`\n")
            out.write(f"Total messages: {len(unique_msgs)}\n\n")

            recent = unique_msgs[-10:]
            older = unique_msgs[:-10] if len(unique_msgs) > 10 else []

            # Older messages: compressed summary
            if older:
                out.write("### Summary (older messages)\n")
                senders = set()
                topics = []
                for m in older:
                    body = m["body"]
                    match = re.search(r'\] ([^(]+) \(', body)
                    if match:
                        senders.add(match.group(1).strip())
                    elif body.startswith("[Nova]"):
                        senders.add("Nova")

                out.write(f"- Participants: {', '.join(sorted(senders)) if senders else 'unknown'}\n")
                out.write(f"- Count: {len(older)} messages\n")

                # Show first and last as anchors
                first_clean = re.sub(r'^\[WhatsApp \S+ [^]]*\] ', '', older[0]['body'])
                last_clean = re.sub(r'^\[WhatsApp \S+ [^]]*\] ', '', older[-1]['body'])
                out.write(f"- First: {first_clean[:200]}{'...' if len(first_clean) > 200 else ''}\n")
                out.write(f"- Last: {last_clean[:200]}{'...' if len(last_clean) > 200 else ''}\n\n")

            # Recent 10: verbatim
            out.write("### Recent Messages (last 10)\n")
            out.write("```\n")
            for m in recent:
                body = m["body"]
                cleaned = re.sub(r'^\[WhatsApp \S+ [^]]*\] ', '', body)
                if len(cleaned) > 500:
                    cleaned = cleaned[:500] + "..."

                try:
                    ts = datetime.fromisoformat(m["ts"].replace("Z", "+00:00"))
                    ts_local = ts.astimezone(israel_tz)
                    delta = now - ts_local
                    if delta.total_seconds() < 3600:
                        time_str = f"{int(delta.total_seconds() // 60)}m ago"
                    elif ts_local.date() == now.date():
                        time_str = f"today {ts_local.strftime('%H:%M')}"
                    elif ts_local.date() == (now - timedelta(days=1)).date():
                        time_str = f"yesterday {ts_local.strftime('%H:%M')}"
                    else:
                        time_str = ts_local.strftime("%b %d %H:%M")
                except Exception:
                    time_str = "?"

                out.write(f"[{time_str}] {cleaned}\n".encode('utf-8', errors='replace').decode('utf-8'))
            out.write("```\n\n")

    out.write("---\n")
    out.write("_Pull full conversation: `sessions_history sessionKey:\"<key>\" limit:50`_\n")

total_msgs = sum(len(v) for v in groups.values())
print(f"Updated {output_path}: {len(groups)} groups, {total_msgs} messages")
