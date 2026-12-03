#!/bin/bash
# PreToolUse (Edit|Write): forbids any change to secrets and raw data.
# Exit code 2 = the action is blocked and the stderr message is sent back to Claude.
INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')
FILE_PATH="${FILE_PATH//\\//}"

PROTECTED_PATTERNS=(".env" "data/raw/" ".git/" "profiles.yml")

for pattern in "${PROTECTED_PATTERNS[@]}"; do
  if [[ "$FILE_PATH" == *"$pattern"* ]]; then
    echo "Blocked by project policy: $FILE_PATH matches the protected pattern '$pattern'." >&2
    echo "Raw data and secrets are not modified from Claude Code." >&2
    exit 2
  fi
done
exit 0
