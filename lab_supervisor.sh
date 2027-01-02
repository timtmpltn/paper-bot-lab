#!/bin/bash
# Paper Bot Lab supervisor: check every 20s, relaunch missing bots.
# Runs setsid/nohup inheriting egress proxy env (systemd services get
# 407 from proxy — credential is session-bound, verified 2027-01-01).
LAB="$HOME/workspace/kalshi-paper-bot"
cd "$LAB" || exit 1
# Single supervisor only (2027-01-01 duplicate audit): duplicate supervisors
# raced relaunches and spawned duplicate bots that double-logged trades.
exec 9>/tmp/paper-bot-lab-supervisor.lock
if ! flock -n 9; then
  echo "$(date -u +%FT%TZ) supervisor already running, exiting" >> /tmp/lab_supervisor.log
  exit 0
fi
launch() {
  local pat="$1" log="$2"; shift 2
  if ! pgrep -f "$pat" >/dev/null; then
    echo "$(date -u +%FT%TZ) relaunch $pat" >> /tmp/lab_supervisor.log
    setsid nohup "$@" >>"/tmp/$log" 2>&1 < /dev/null &
  fi
}
while true; do
  launch 'python3 [c]rypto_multi.py' crypto_multi.log python3 crypto_multi.py 480
  launch 'python3 [p]ush_standings.py' push_standings.log python3 push_standings.py
  launch 'python3 [w]s_feed.py' ws_feed.log python3 ws_feed.py
  launch 'python3 [s]ports_multi.py' sports_multi.log python3 sports_multi.py 720
  sleep 20
done
