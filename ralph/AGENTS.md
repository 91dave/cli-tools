# Ralph — Agent Guidelines

## Testing

Ralph is tested by running it against a real temporary project with trivial tasks. This validates the full loop: prompt composition, harness invocation, step sequencing, and signal handling.

### Setup a test project

```bash
# Create temp repo
rm -rf /tmp/ralph-test && mkdir -p /tmp/ralph-test && cd /tmp/ralph-test
git.exe init && git.exe checkout -b test-branch
git.exe config user.name "Test" && git.exe config user.email "test@test.com"

# Create plan and tasks
cat > PLAN.md <<'EOF'
# Plan
- task-001: Create greeting module
- task-002: Create farewell module
- task-003: Create main script that uses both
EOF

cat > progress.md <<'EOF'
# Progress
(none yet)
EOF

cat > task-001.md <<'EOF'
# Task 001: Create greeting module
Create `greet.py` with a function `greet(name)` that returns "Hello, {name}!".
## Success Criteria
- `greet.py` exists with `greet(name)` function
- Function returns "Hello, {name}!" for any name input
EOF

cat > task-002.md <<'EOF'
# Task 002: Create farewell module
Create `farewell.py` with a function `farewell(name)` that returns "Goodbye, {name}!".
## Success Criteria
- `farewell.py` exists with `farewell(name)` function
- Function returns "Goodbye, {name}!" for any name input
EOF

cat > task-003.md <<'EOF'
# Task 003: Create main script
Create `main.py` that imports greet and farewell, and prints greet("World") then farewell("World").
## Success Criteria
- `main.py` exists and runs without error
- Output includes "Hello, World!" and "Goodbye, World!"
EOF

git.exe add -A && git.exe commit -m "chore: initial plan"
```

### Run ralph against it

```bash
# Multi-step, 3 iterations (one per task), using pi harness
/home/dave/cli/ralph/ralph.sh -s implement,review -n 3 --harness pi /tmp/ralph-test

# Single step, verbose
/home/dave/cli/ralph/ralph.sh -s implement -n 3 -v --harness pi /tmp/ralph-test

# Test interactive mode error (should fail with multi-step)
/home/dave/cli/ralph/ralph.sh -i -s implement,review /tmp/ralph-test
# Expected: ERROR about interactive + multi-step incompatibility

# Test interactive single-step (opens live session)
/home/dave/cli/ralph/ralph.sh -i -s implement /tmp/ralph-test
```

### What to verify

- **Step sequencing**: Both `implement` and `review` steps run each iteration (check log for `Step: implement [...]` then `Step: review [...]`).
- **Frontmatter overrides**: The logged harness/model matches what's in the agent `.md` frontmatter.
- **Completion detection**: Ralph exits with "Plan completed" when all tasks are done (review emits `<status>COMPLETE</status>`).
- **Error detection**: If a harness produces no output, ralph reports the error rather than silently continuing.
- **Signal files**: `ralph pause` and `ralph stop` from another terminal work between iterations.

### Testing frontmatter overrides

To test per-step harness/model, create user overrides:

```bash
mkdir -p ~/.ralph/agents

cat > ~/.ralph/agents/implement.md <<'EOF'
---
harness: claude
---
# Implement
(... agent prompt ...)
EOF

cat > ~/.ralph/agents/review.md <<'EOF'
---
harness: pi
model: github-copilot/gpt-5.2-codex
---
# Review
(... agent prompt ...)
EOF
```

Then run and confirm the log shows:
```
Step: implement [claude]
Step: review [pi, github-copilot/gpt-5.2-codex]
```

Clean up overrides when done:
```bash
rm ~/.ralph/agents/implement.md ~/.ralph/agents/review.md
```

## Architecture

- `ralph.sh` — Entry point, flag parsing, subcommands (pause/stop)
- `lib/core.sh` — Loop logic, prompt composition, frontmatter parsing, status detection
- `lib/harness-pi.sh` — pi-coding-agent adapter (JSON streaming)
- `lib/harness-claude.sh` — Claude Code adapter (stream-json)
- `prompts/agents/*.md` — Agent role prompts (may include YAML frontmatter)
- `prompts/modes/*.md` — Mode prompts (taskfile, azdo)
- `prompts/system/completion.md` — Appended to final step prompt

## Key design decisions

- Frontmatter (`harness`, `model`) is parsed per-step, allowing mixed harnesses in one pipeline.
- Prompt content sent to the agent has frontmatter stripped.
- `|| true` on harness pipelines prevents `set -e` from aborting on non-zero jq/filter exits.
- Empty harness output is detected and reported as a hard error.
- Interactive mode (`-i`) is incompatible with multi-step pipelines and errors immediately.
