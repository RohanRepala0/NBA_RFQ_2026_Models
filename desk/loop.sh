#!/usr/bin/env bash
# One desk run (.github/workflows/desk.yml): a pass every 10 minutes while a game is near, a save
# after every pass, then the next run, until the night's last window has closed (desk/clock.py).
#
# Each run first checks both venues once a day (lab.preflight), so a format change shows in the
# afternoon, not at the first tip. A pass: pull, record the books (lab.books), run the paper
# engine (desk.engine), commit and push. Pulling first means a KILL file Rohan adds to risk/
# stops the engine at the next pass. Nothing here places an order.
set -uo pipefail

BRANCH="${BRANCH:-${GITHUB_REF_NAME:-claude/beautiful-newton-8x7xet}}"
RUN_MIN="${DESK_RUN_MIN:-50}"
until=$(( $(date +%s) + RUN_MIN * 60 ))
last=""
status=0

git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

save() {
  for f in lab/data/exam lab/data/preflight reports/desk.csv reports/desk_settled.csv reports/desk_refused.csv desk/data; do
    if [ -e "$f" ]; then git add "$f"; fi
  done
  if git diff --cached --quiet; then
    return 0
  fi
  git commit -q -m "Desk: books and paper engine, $(TZ=America/New_York date '+%Y-%m-%d %H:%M') ET"
  for attempt in 1 2 3 4; do
    if git pull -q --rebase --autostash origin "$BRANCH" && git push -q origin "HEAD:$BRANCH"; then
      return 0
    fi
    sleep $(( attempt * 10 ))
  done
  echo "PROBLEM: couldn't push this pass. It stays committed here and goes out with the next pass's push."
  return 1
}

python -m lab.preflight --once-a-day || status=1
save || status=1

while :; do
  wait=$(python -m desk.clock --wait --last "$last" --until "$until") || wait=done
  if [ "$wait" = "done" ]; then
    break
  fi
  if [ "$wait" -gt 0 ]; then
    echo "Next pass in $(( wait / 60 )) min"
    sleep "$wait"
  fi
  last=$(date +%s)
  echo "Pass at $(date -u '+%H:%M') UTC"
  git pull -q --rebase --autostash origin "$BRANCH" || echo "PROBLEM: couldn't pull before this pass"
  python -m lab.preflight --once-a-day || status=1        # if the day changed during the run
  python -m lab.books --record || status=1
  python -m desk.engine || status=1
  save || status=1
done

if python -m desk.clock --chain; then
  rest=$(( until - $(date +%s) ))
  if [ "$rest" -gt 0 ]; then
    echo "The next window opens after this run's time: waiting $(( rest / 60 )) min, then starting the next run"
    sleep "$rest"
  fi
  if gh workflow run desk.yml --ref "$BRANCH"; then
    echo "Started the next run"
  else
    echo "PROBLEM: couldn't start the next run; the schedule or the daily job has to start one"
    status=1
  fi
else
  echo "No game window opens in the next $(python -c 'from desk import clock; print(clock.HORIZON_H)') hours: the chain stops here"
fi
exit "$status"
