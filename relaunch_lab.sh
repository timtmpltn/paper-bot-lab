#!/bin/bash
# Relaunch Paper Bot Lab if dead. Exactly one each.
# Supervisor loop (lab_supervisor.sh, 20s checks) does ongoing revival;
# this script just ensures supervisor + bots are up now.
# systemd route tested 2027-01-01 and rejected: egress proxy returns 407
# to systemd services (session-bound credential). Units kept in systemd/
# for reference only, disabled.
# NOTE: bracket patterns prevent pgrep matching this script's own cmdline.
LAB="$HOME/workspace/kalshi-paper-bot"
# Serialize concurrent relaunches (watchdog hook + cron + manual raced each
# other 2027-01-01 and spawned duplicate bots). Bots also hold their own
# single-instance flocks (single_instance.py) as the hard guard.
exec 8>/tmp/paper-bot-lab-relaunch.lock
flock -w 20 8 || { echo "another relaunch in progress, exiting"; exit 0; }
launch() {
  local pat="$1" log="$2"; shift 2
  if pgrep -f "$pat" >/dev/null; then
    echo "$pat already running"
  else
    ( cd "$LAB" && setsid nohup "$@" >>"/tmp/$log" 2>&1 < /dev/null & )
    echo "launched $pat"
  fi
}
launch 'bash [l]ab_supervisor.sh' lab_supervisor.log bash lab_supervisor.sh
launch 'python3 [c]rypto_multi.py' crypto_multi.log python3 crypto_multi.py 480
launch 'python3 [p]ush_standings.py' push_standings.log python3 push_standings.py
launch 'python3 [w]s_feed.py' ws_feed.log python3 ws_feed.py
launch 'python3 [s]ports_multi.py' sports_multi.log bash -c 'sleep 30; exec python3 sports_multi.py 720'
sleep 5
echo "--- python procs ---"
pgrep -a python3 || echo none
for n in crypto_multi push_standings ws_feed sports_multi; do
  first=${n:0:1}; rest=${n:1}
  echo "$n count=$(pgrep -fc "python3 [$first]$rest.py" || true)"
done
echo "--- pusher log ---"; tail -n 3 /tmp/push_standings.log 2>/dev/null
echo "--- crypto log ---"; tail -n 3 /tmp/crypto_multi.log 2>/dev/null
echo "--- ws log ---"; tail -n 3 /tmp/ws_feed.log 2>/dev/null
