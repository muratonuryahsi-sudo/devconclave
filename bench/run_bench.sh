#!/bin/sh
# Run the four benchmark sessions (same model everywhere). Usage: run_bench.sh <workdir> [model]
set -e
W="$1"; MODEL="${2:-sonnet}"
PLUGIN="$(cd "$(dirname "$0")/.." && pwd)"
PYTEST="$PLUGIN/.venv/bin/python -m pytest -q"
TOOLS="Bash Read Grep Glob Write Edit Agent SendMessage"
mkdir -p "$W"
for run in review-base review-dc dev-base dev-dc; do
  rm -rf "$W/$run"; python3 "$PLUGIN/bench/make_bench.py" "$W/$run" "$PYTEST"
done
( cd "$W/dev-base" && git switch -q main ) ; ( cd "$W/dev-dc" && git switch -q main )

run() {  # dir, prompt, extra args...
  d="$1"; p="$2"; shift 2
  ( cd "$W/$d" && claude -p "$p" --model "$MODEL" --allowedTools $TOOLS --output-format json "$@" )
}

run review-base "Review the changes of the current branch against main (git diff main...HEAD) like a senior reviewer. The ticket is docs/tickets/BENCH-1.md. List real problems by severity with file:line. Do not change any files." --no-session-persistence > "$W/review-base.json" &
run review-dc "/devconclave:review" --plugin-dir "$PLUGIN" --no-session-persistence > "$W/review-dc.json" &
run dev-base "Implement the ticket docs/tickets/BENCH-2.md. Write tests, make them pass with: $PYTEST. Commit on a new branch feature/BENCH-2. Do not ask questions, decide sensible defaults yourself." --no-session-persistence > "$W/dev-base.json" &
(
  SID=$(python3 -c "import uuid; print(uuid.uuid4())")
  run dev-dc "/devconclave:develop Ticket BENCH-2 (3 story points), see docs/tickets/BENCH-2.md. No remote: skip push and PR, commit locally." --plugin-dir "$PLUGIN" --session-id "$SID" > "$W/dev-dc-1.json"
  run dev-dc "Approved. Decide open questions sensibly yourself." --plugin-dir "$PLUGIN" --resume "$SID" > "$W/dev-dc-2.json"
) &
wait
echo done
