#!/bin/bash
# PreToolUse (Bash): blocks destructive commands (rm -rf, DROP/TRUNCATE/DELETE
# without WHERE sent to a SQL client, dbt against the prod target).
INPUT=$(cat)
CMD=$(echo "$INPUT" | jq -r '.tool_input.command // empty')
UPPER=$(echo "$CMD" | tr '[:lower:]' '[:upper:]')

deny() { echo "Blocked by project policy: $1" >&2; exit 2; }

[[ "$CMD" =~ rm[[:space:]]+-[a-zA-Z]*r[a-zA-Z]*f ]] && deny "recursive delete (rm -rf)."
[[ "$UPPER" =~ (DROP|TRUNCATE)[[:space:]]+(TABLE|SCHEMA|DATABASE) ]] && deny "DROP/TRUNCATE forbidden: go through a human review."
if [[ "$UPPER" =~ DELETE[[:space:]]+FROM ]] && ! [[ "$UPPER" =~ WHERE ]]; then
  deny "DELETE without WHERE."
fi
[[ "$CMD" =~ --target[[:space:]=]+prod ]] && deny "running dbt against the prod target is reserved for CI."
exit 0
