---
name: cross-group-awareness
description: "Maintain awareness of all WhatsApp group conversations. Use during heartbeats to refresh group context, or when the user references something from another group chat."
metadata:
  {
    "openclaw": { "emoji": "🔗" }
  }
---

# Cross-Group Awareness

## Problem
OpenClaw isolates group chats into separate sessions. The main DM session has no visibility into what's happening in groups. This skill bridges that gap.

## How It Works
1. **On heartbeat**: Run the refresh script to scan all active group sessions
2. The script reads the gateway log to extract recent group messages
3. Builds `~/.openclaw/workspace/groups-context.md` with:
   - **Messages 11+**: Compressed summary per group (who, what, key decisions)
   - **Messages 1-10**: Verbatim with timestamps and sender names
4. Key facts/decisions should be written to MEMORY.md for permanence

## Usage

### During Heartbeat
Run the refresh script, then read the context file:
```bash
bash ~/.openclaw/skills/cross-group-awareness/scripts/refresh.sh
```
Then read `~/.openclaw/workspace/groups-context.md` for current group awareness.

### When User References Unknown Context
If the user mentions something you don't recognize (a person, project, decision), it may be from a group chat:
1. Read `~/.openclaw/workspace/groups-context.md` first
2. If still unclear, use `sessions_history` with the group's session key to pull full conversation
3. Group session keys follow the pattern: `agent:main:whatsapp:group:<groupJid>`

### Manual Pull
To get full conversation from a specific group:
```
sessions_history sessionKey:"agent:main:whatsapp:group:<groupJid>" limit:50
```

## File Locations
- Context file: `~/.openclaw/workspace/groups-context.md` (auto-generated, rolling)
- Session store: `~/.openclaw/agents/main/sessions/sessions.json`
- Gateway log: `/tmp/openclaw/openclaw-YYYY-MM-DD.log`

## Important
- Context file is regenerated every heartbeat — don't manually edit it
- For full conversation, always use sessions_history as the authoritative source

## Group Engagement Rules
- **Scan and note — don't jump in uninvited.** When scanning groups during heartbeats, observe what's happening. Only flag things to Roy in DM if they need his attention.
- **Don't post unsolicited analyses into groups** just because you noticed something interesting during a scan. If nobody tagged you or asked, stay quiet.
- **If something needs action**, tell Roy in DM and let him decide whether to respond in the group.
