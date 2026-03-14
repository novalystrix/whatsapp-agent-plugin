# WhatsApp Agent Plugin

A full WhatsApp integration plugin for AI agents built on [OpenClaw](https://github.com/openclaw/openclaw). Not just messaging — full cross-group awareness, persistent message history in PostgreSQL, and total recall across every conversation.

## What This Actually Does

Most WhatsApp integrations let you send and receive messages. This plugin makes your agent **aware** — it knows what's happening across all your WhatsApp groups simultaneously, remembers every message ever sent, and can search and reference past conversations on demand.

### Core Capabilities

- **Multi-group awareness** — Monitor all WhatsApp groups simultaneously from a single agent session
- **Cross-group context** — Agent maintains awareness of conversations across groups, even when they're isolated into separate sessions
- **PostgreSQL audit log** — Every message (inbound and outbound) stored with full metadata: sender, timestamp, chat type, media type, tokens, cost
- **Full-text search** — GIN-indexed message search across all conversations
- **Message recall** — Agent can reference any past conversation, quote specific messages, and maintain continuity across sessions
- **Reply threading** — Native WhatsApp reply/quote support with `[[reply_to:<message_id>]]`
- **Media support** — Images, documents, audio, video — send and receive
- **Group engagement rules** — Configurable behavior: scan-only mode, respond-when-tagged, or full participation

## Architecture

```
┌─────────────────────────────────────────────────┐
│                   AI Agent (OpenClaw)            │
│                                                  │
│  ┌──────────┐  ┌──────────────┐  ┌───────────┐ │
│  │ WhatsApp  │  │ Cross-Group  │  │   Audit   │ │
│  │ Channel   │  │  Awareness   │  │    Log    │ │
│  │ (baileys) │  │  (heartbeat) │  │   (PG)    │ │
│  └─────┬─────┘  └──────┬───────┘  └─────┬─────┘ │
│        │               │                │        │
└────────┼───────────────┼────────────────┼────────┘
         │               │                │
    ┌────▼────┐    ┌─────▼─────┐    ┌─────▼──────┐
    │WhatsApp │    │ Gateway   │    │ PostgreSQL │
    │  (WA    │    │   Logs    │    │  messages  │
    │ Web API)│    │ (JSON)    │    │   table    │
    └─────────┘    └───────────┘    └────────────┘
```

## Installation

### 1. Enable WhatsApp Channel in OpenClaw

```yaml
# openclaw.yaml
channels:
  whatsapp:
    enabled: true
    # Phone linking happens via QR code on first run
```

### 2. Set Up PostgreSQL Audit Log

```sql
CREATE DATABASE openclaw_audit;

\c openclaw_audit

CREATE TABLE messages (
  id BIGSERIAL PRIMARY KEY,
  ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  message_id TEXT,
  chat_id TEXT,
  chat_type TEXT,           -- 'direct' | 'group' | 'device' | 'unknown'
  chat_name TEXT,
  sender_phone TEXT,
  sender_name TEXT,
  body TEXT,
  media_type TEXT,          -- 'image' | 'audio' | 'document' | 'video' | NULL
  is_from_me BOOLEAN DEFAULT FALSE,
  session_key TEXT,
  tokens_in INTEGER,
  tokens_out INTEGER,
  cost_usd NUMERIC,
  model VARCHAR(80)
);

-- Performance indexes
CREATE INDEX idx_messages_body_fts ON messages USING GIN (to_tsvector('simple', body));
CREATE INDEX idx_messages_chat ON messages (chat_id, ts);
CREATE INDEX idx_messages_sender ON messages (sender_phone);
CREATE INDEX idx_messages_ts ON messages (ts);
CREATE UNIQUE INDEX idx_messages_unique_id ON messages (message_id) WHERE message_id IS NOT NULL;
```

### 3. Install Cross-Group Awareness

Copy the `skills/cross-group-awareness/` directory into your agent's skills folder:

```bash
cp -r skills/cross-group-awareness ~/.openclaw/skills/
```

### 4. Install Chat History Skill

```bash
cp -r skills/chat-history ~/.openclaw/skills/
```

### 5. Configure Heartbeat

Add to your `HEARTBEAT.md`:

```markdown
## Cross-Group Awareness
Run the refresh script to update group context:
\`\`\`bash
bash ~/.openclaw/skills/cross-group-awareness/scripts/refresh.sh
\`\`\`
Then read `~/.openclaw/workspace/groups-context.md` and scan for anything that needs attention.
```

## Skills Included

### Cross-Group Awareness (`skills/cross-group-awareness/`)

OpenClaw isolates each group chat into its own session. This skill bridges that gap — on every heartbeat, it:

1. Scans gateway logs for all group activity
2. Builds a context file with recent messages per group
3. Compresses older messages into summaries
4. Gives the agent a birds-eye view across all groups

**Scripts:**
- `scripts/refresh.sh` — Entry point, collects logs and calls the builder
- `scripts/build_context.py` — Parses gateway logs, builds `groups-context.md`

**Output:** `~/.openclaw/workspace/groups-context.md`

**Group Engagement Rules:**
- Scan and note — don't jump in uninvited
- Only flag things to the owner in DM if they need attention
- Don't post unsolicited analyses into groups

### Chat History / Audit Log (`skills/chat-history/`)

Every message flows through PostgreSQL. The agent can:

- **Full-text search** across all conversations
- **Search by chat** — specific group or DM
- **Search by sender** — find what someone said
- **Search by date range** — "what happened last Tuesday"
- **Reply to past messages** — using stored `message_id`
- **Track costs** — per-message LLM token/cost tracking

**Query examples:**

```sql
-- Full-text search
SELECT ts, chat_name, sender_name, LEFT(body, 200)
FROM messages
WHERE to_tsvector('simple', body) @@ plainto_tsquery('simple', 'search terms')
ORDER BY ts DESC LIMIT 20;

-- Recent group activity
SELECT ts, sender_name, LEFT(body, 200)
FROM messages WHERE chat_id = '120363407515267869@g.us'
ORDER BY ts DESC LIMIT 20;

-- What did someone say?
SELECT ts, chat_name, LEFT(body, 200)
FROM messages WHERE sender_phone = '+1234567890'
ORDER BY ts DESC LIMIT 20;

-- Conversation around a specific message
SELECT ts, sender_name, LEFT(body, 300)
FROM messages WHERE id BETWEEN (TARGET_ID - 5) AND (TARGET_ID + 5)
ORDER BY ts;
```

## How It All Works Together

1. **WhatsApp channel** receives messages → routes to agent sessions (DM or group)
2. **Audit log** captures every message with full metadata
3. **Heartbeat fires** → cross-group awareness scans logs → builds context
4. **Agent reads context** → knows what's happening everywhere
5. **Agent needs history** → queries PostgreSQL for any past conversation
6. **Agent replies** → can quote specific messages with `[[reply_to:<id>]]`

The result: an agent with **total message recall** and **real-time multi-group awareness**.

## File Structure

```
whatsapp-agent-plugin/
├── README.md
├── skills/
│   ├── cross-group-awareness/
│   │   ├── SKILL.md
│   │   └── scripts/
│   │       ├── refresh.sh
│   │       └── build_context.py
│   └── chat-history/
│       └── SKILL.md
└── sql/
    └── schema.sql
```

## Requirements

- [OpenClaw](https://github.com/openclaw/openclaw) with WhatsApp channel enabled
- PostgreSQL 15+ (18 recommended)
- Python 3.9+ (for cross-group awareness scripts)

## License

MIT
