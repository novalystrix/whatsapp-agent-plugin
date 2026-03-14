-- WhatsApp Agent Plugin — PostgreSQL Schema
-- Creates the messages table and indexes for the audit log

CREATE TABLE IF NOT EXISTS messages (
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

-- Full-text search on message bodies
CREATE INDEX IF NOT EXISTS idx_messages_body_fts
  ON messages USING GIN (to_tsvector('simple', body));

-- Lookup by chat + time (most common query pattern)
CREATE INDEX IF NOT EXISTS idx_messages_chat
  ON messages (chat_id, ts);

-- Lookup by sender
CREATE INDEX IF NOT EXISTS idx_messages_sender
  ON messages (sender_phone);

-- Time-range queries
CREATE INDEX IF NOT EXISTS idx_messages_ts
  ON messages (ts);

-- Deduplication on message_id
CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_unique_id
  ON messages (message_id) WHERE message_id IS NOT NULL;
