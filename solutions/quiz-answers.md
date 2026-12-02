# Quiz answers — one quiz per half-day

The questions are at the end of each exercise sheet (`exercises/HD1…HD4`). They are adapted to RetailCo from the CCAR-F question bank ([`questionnaire/CCAR-F_question_bank.xlsx`](../questionnaire/CCAR-F_question_bank.xlsx)); the **Bank ID** points to the original question, its explanation and its trainer note. The bank's "Use in training" column says which half-day each of its 103 questions belongs to (`Bonus` = building agents with the Claude API, outside this training).

## Half-day 1

| # | Answer | Why | Bank ID |
| --- | --- | --- | --- |
| 1 | D | `CLAUDE.md` guides, it does not guarantee. A `deny` rule or a hook is enforced by Claude Code itself: this repo already denies `.env` in `.claude/settings.json`. | D3-041 |
| 2 | A | `~/.claude/CLAUDE.md` applies only to its owner. Team conventions belong in the project's `CLAUDE.md`, shared through Git. | D3-042 |
| 3 | A | `/memory` lists the memory files in use and opens them. | D3-043 |
| 4 | C | A rule file without `paths:` loads in every session. `paths:` scopes it, as `.claude/rules/dbt.md` does. | D3-055 |
| 5 | D | A cross-cutting change needs one agreed strategy first, or the models drift apart. | D3-056 |
| 6 | A | Plan Mode for a safe, read-only investigation; once the cause is clear, a one-line fix is fastest done directly. | D3-057 |
| 7 | A | When requirements are unclear, having Claude ask questions surfaces what you didn't know to specify. | D3-059 |
| 8 | D | "Thorough" leaves the threshold to the model. Explicit categories with examples define it; self-reported confidence is poorly calibrated. | D4-068 |

## Half-day 2

| # | Answer | Why | Bank ID |
| --- | --- | --- | --- |
| 1 | D | `Grep` searches file contents and gives exact locations; `Glob` only matches file names. | D2-040 |
| 2 | B | `replace_all` renames every occurrence in one file in one call; a repository-wide `sed` goes beyond the scope. | D2-039 |
| 3 | A | `Edit` needs a unique anchor: more surrounding context makes it unique and changes only the intended line. | D2-038 |
| 4 | B | Subagents absorb the verbose exploration in their own context and return only what matters. | D5-096 |
| 5 | D | A file outside the context survives compaction; "remember this" does not. | D5-095 |
| 6 | A | In an open investigation, the right sub-tasks only appear from the first findings. | D1-020 |
| 7 | A | In the same conversation the reviewer is anchored to its own reasoning; a separate instance gives an independent check. | D4-087 |
| 8 | C | Showing both figures with their source lets the client judge; an average is a figure nobody measured. In RetailCo such a gap can really happen: the legacy report keeps the first version of a duplicated order, `stg_orders` keeps the latest. | D5-102 |

## Half-day 3

| # | Answer | Why | Bank ID |
| --- | --- | --- | --- |
| 1 | A | Match the control to the consequence: irreversible actions need a deterministic hook (this repo has `block-destructive-sql.sh`); style is guidance. | D1-015 |
| 2 | A | Only `PreToolUse` runs **before** the action and can prevent it; the others react after the damage. | D1-018 |
| 3 | D | Linting needs the file to exist, so `PostToolUse`; its output goes back to Claude. That is exactly `.claude/hooks/format-python.sh`. | D3-044 |
| 4 | C | `context: fork` runs the skill in its own context, so the verbose output never fills the main session. | D3-050 |
| 5 | C | Project skills are shared through the repository and reviewed like code, as in `.claude/skills/` here. | D3-052 |
| 6 | B | Two identical-looking tools can't be chosen reliably; clear names and descriptions fix it without losing either. | D2-035 |
| 7 | D | A subagent has a cost (fresh context, briefing, merge); it pays off only for large or specialised work. | D1-005 |
| 8 | A | An overall figure can hide a weak segment. In RetailCo, `parse_amount('1 234,50')` returns `None`, and about 30% of the order rows use that format. | D5-097 |

## Half-day 4

| # | Answer | Why | Bank ID |
| --- | --- | --- | --- |
| 1 | B | Without `-p`, Claude Code starts an interactive session and waits for input. | D3-064 |
| 2 | A | JSON output is parseable by the dashboard; separate calls keep each task focused. | D3-063 |
| 3 | C | With a plain-text prompt, the action gives Claude no tools by default: allow the ones the task needs. | D3-062 |
| 4 | B | In the same session, the reviewer shares the generator's blind spots; a separate session judges the code on its own. | D3-065 |
| 5 | A | Worktrees give each branch its own folder from the same repository, so sessions don't overwrite each other. | D3-067 |
| 6 | C | When two branches must touch the same file, ordering the work avoids the conflict. | D3-066 |
| 7 | C | Forking keeps the shared investigation and isolates each attempt. | D1-021 |
| 8 | A | Stale file contents keep influencing the model; a fresh session plus a summary keeps what was learned. | D1-023 |
