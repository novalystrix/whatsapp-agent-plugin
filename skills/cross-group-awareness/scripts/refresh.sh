#!/usr/bin/env bash
# Cross-Group Awareness - Refresh Script
set -euo pipefail

OUTPUT="$HOME/.openclaw/workspace/groups-context.md"
LOG_DIR="/tmp/openclaw"
SESSION_STORE="$HOME/.openclaw/agents/main/sessions/sessions.json"
TODAY=$(date +%Y-%m-%d)
YESTERDAY=$(date -v-1d +%Y-%m-%d 2>/dev/null || date -d "yesterday" +%Y-%m-%d 2>/dev/null || echo "")

# Collect log files
LOG_FILES=""
[ -n "$YESTERDAY" ] && [ -f "$LOG_DIR/openclaw-$YESTERDAY.log" ] && LOG_FILES="$LOG_DIR/openclaw-$YESTERDAY.log"
[ -f "$LOG_DIR/openclaw-$TODAY.log" ] && LOG_FILES="$LOG_FILES $LOG_DIR/openclaw-$TODAY.log"
LOG_FILES=$(echo "$LOG_FILES" | xargs)

if [ -z "$LOG_FILES" ]; then
  echo "# Groups Context" > "$OUTPUT"
  echo "_No gateway logs found._" >> "$OUTPUT"
  echo "No logs found"
  exit 0
fi

export LOG_FILES SESSION_STORE OUTPUT

python3 ~/.openclaw/skills/cross-group-awareness/scripts/build_context.py
