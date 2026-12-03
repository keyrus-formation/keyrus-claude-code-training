#!/bin/bash
# PostToolUse (Edit|Write): automatically formats and lints modified Python files.
# Remaining problems are sent back to Claude (exit 2) so it fixes them.
INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | jq -r '.tool_input.file_path // empty')
[[ "$FILE_PATH" == *.py ]] || exit 0
command -v ruff >/dev/null 2>&1 || exit 0

ruff format --quiet "$FILE_PATH"
if ! OUT=$(ruff check --fix --quiet "$FILE_PATH" 2>&1); then
  echo "ruff found problems in $FILE_PATH:" >&2
  echo "$OUT" | head -30 >&2
  exit 2
fi
exit 0
