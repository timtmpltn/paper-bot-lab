# Paper Bot Lab — Lab Journal

**What this is:** A paper-trading research lab for Kalshi prediction markets,
built and directed by Tim Templeton with AI assistance (Twinkle/Muse).
No real money is traded. Every strategy runs on a fake $100 bankroll,
$5 maximum per trade, with every trade and decision logged.

**Public dashboard:** https://paper-bot-lab-timmy-75a6.vercel.app

## The question
Can a simple probability model find mispriced contracts on Kalshi —
15-minute crypto up/down markets and sports game-winner markets —
often enough to beat fees and the spread?

## Method (the part that matters)
- **Parallel lanes, never tweaked mid-run.** Each strategy variant races
  the others on the same live data. When we learn something, we spawn a
  *new* lane with the change and keep the original as the control group.
  Changing a running lane would make its results meaningless.
- **Calibration over luck.** Every 15-minute window, the bot logs its
  model's probability vs. the market price for all five coins, trade or
  not (~20 samples/hour). Trades tell us about luck; calibration tells
  us whether the math is honest.
- **Paper proof before real money.** Hundreds of trades, across
  different days, with win rate × average win beating loss rate ×
  average loss after fees — consistently — before any real stake is
  even discussed. Scaling, if ever, comes from profits, never deposits.

## Timeline

### Dec 29, 2026 — first bot
General Kalshi paper bot: arbitrage scan (Yes + No + fees < $1) and a
value scan against supplied fair probabilities. $100 fake, $5 max,
5-point edge required after fees. First scan of 3,097 markets: no trades.
Passing is free.

### Dec 30, 2026 — crypto lanes
- Built a 15-minute BTC bot. Fair probability from a digital-option
  model: Phi(ln(spot/strike) / (sigma × sqrt(time left))), spot and
  realized volatility from Coinbase, adjusted for Kalshi's 60-second
  settlement averaging.
- **First version lost $8.73** repeatedly buying cheap sub-50% longshots
  in the same window. Tim's correction, verbatim: *"follow the
  probability. Betting in less than 50 percent likely stuff is not good
  generally unless you have math to back it up!!!"*
- Rebuilt as parallel lanes, $100 fake each:
  - **Follow** — 55%+ only, 7pt edge, +20% take-profit / -40% cut
  - **Longshot** — under 50%, 7pt edge (the suspect, kept as control)
  - **Longshot Strict** — 35–49%, 12pt edge
  - **Follow + Hold** — same entries as Follow, rides to settlement
  - **Momentum Exit** — sells when the bid overruns model probability
    by 3+ points (harvesting overreaction instead of betting on it)
- Expanded from BTC to BTC/ETH/SOL/XRP/DOGE at Tim's direction
  (*"Add em all!!"*), with a warning logged: coins are correlated, so
  five coins = more trades, not five independent samples.
- Added calibration snapshots (model vs. market every window).

### Dec 30, 2026 — sports lanes
- Fair probability = DraftKings moneylines via ESPN, vig removed.
- NFL/NBA/NHL/NCAAF game-winner markets, matched by both teams,
  league, and date. (Two matching bugs — Celtics/Bruins city collision,
  wrong-date game — were caught and fixed before any trades counted.)
- Four lanes mirroring crypto at a 5pt edge bar: **zero trades** in the
  first scans. Kalshi prices matched the book. That is a finding, not a
  failure: pregame sports prices are efficient at that bar.
- Tim approved two 3pt-edge lanes to test whether the bar was too strict.

### Dec 30, 2026 — research
Deep research on how Vegas/sharp bettors react to inputs (injuries,
weather, steam moves, reverse line movement, momentum). Headline:
most effects are real but already priced in; what survives is price
discipline — stale prices vs. sharp consensus, maker over taker,
avoiding cheap longshots, judging by closing-line value.

### Dec 30, 2026 — infrastructure lessons
- **Rate limits are a real cost.** Polling five coins separately got
  the bot throttled (HTTP 429), delaying exits and settlements.
  Fix: batch all five coins into one API request (tickers are
  predictable; stamps are Eastern Time), slower checks, backoff.
  Splitting across machines to dodge the limit was considered and
  rejected — evading a provider's limit risks the account and doesn't
  fix the underlying polling design. The proper long-term fix is a
  WebSocket feed (prices pushed, not polled).
- **Stop-loss slippage is real in cheap contracts.** A DOGE position
  gapped from a 23¢ entry through the -40% stop to a 4.4¢ bid between
  checks: -$4.03 instead of the planned -$2.
- **Winning often ≠ winning money.** Follow won 10 of 15 trades and was
  still down: +20% caps wins, -40% lets losses run, fees/spread take a
  bite every trade. Exits matter as much as entries; Follow+Hold and
  Momentum Exit outperformed fixed take-profit early.

## Guardrails
- Paper only. No API key, no account orders, no real money.
- $5 maximum paper stake per trade, hard-coded.
- Nothing deleted: losing lanes and logs are evidence.
- Dashboard is public and read-only; controls stay in chat with the
  supervisor (Twinkle) rather than a public login page.

## How to explain this to an employer
"I built a research lab that tests trading strategies against live
market data with fake money. I designed parallel experiments with
control groups, logged calibration data to check whether the model's
probabilities were honest, caught execution problems like rate limits
and stop-loss slippage, and documented every failure. The strategies
may or may not make money — the point is the method: hypothesize,
test, measure, don't lie to yourself about results. I directed an AI
to build it, and I caught its mistakes — including the first version's
longshot bleed — by reading the data."

### Dec 30 evening — exit-rule evolution
Tim watched wins dip back into losses and asked for sooner cash-outs.
Spawned Quick Exit (+10%) and Momentum Quick (spike or +10%); both went
4-for-4 early ($103.13) — Tim himself flagged "not enough data."
Next advancement designed together: **Momentum Smart** — sell at fair
value (model −2pts), spike rule, trailing lock (up +10% → never give
back below +5%), −40% floor. "Buy the mispricing, sell when it's
corrected, never give back a win."
Dashboard: expandable lane cards with layman's rules, sparklines beside
equity, settled/pending labels instead of misleading $0, 2-minute
republish + 30s tab reload after Tim demanded realtime numbers/money.

### Dec 30 evening — sports dumb lanes
Tim: "Can we make a sports dumb and bet 5 on any 80% favored" +
"Cashout if value goes below 2.50." Spawned Dumb 80 (any 80%+ fav,
$2.50 value floor) — first scan overpaid 2-3pts on all 4 buys
(49ers 93c vs 91% fair, Bills 92c, Bengals 84c, Celtics 85c),
visible favorite shade. Counter-lanes: Dumb Smart (75-88%, within
2pts of fair), Tim's Dumb 72-83, Dumb Dumb Combo (parlay of 80%+
favs, one/day; first ticket 49ers+Bills+Bengals+Celtics at 60.4c,
true ~56%), and Dumb 72-83 3pt after Tim noticed Kalshi sits ~2.x
points over fair. Disciplined sports lanes still zero trades —
pregame prices are efficient; flat line is the finding.

### Downtime log (started Dec 30)
Rule: every runtime restart/downtime gets logged here with time and
any position whose exit rule was delayed by it. Contaminated trades
stay in results (real systems have downtime) but are flagged so
analysis can exclude them.
- Dec 30 ~5:20pm CT: restart interrupted crypto+sports; no dup trades.
- Dec 30 ~6:16pm CT: restart; relaunched, state intact.
- Dec 30 ~7:21pm CT: restart killed crypto, sports, dashboard loop
  (~15-35 min down). Open positions at the time rode through;
  exits may have been delayed. Watchdog cron added (15-min checks,
  silent auto-restart) after Tim asked for a failsafe.
- Dec 30 9:01pm CT: watchdog found dashboard deploy loop down (crypto+sports running, state files valid); restarted loop. No exit rules delayed — open crypto (XRP/BTC/SOL 9:15pm windows) and sports positions remained under their running bots.
- Dec 30 9:47pm CT: dashboard loop was killed again (SIGTERM) after the 9:01pm restart; relaunched detached (setsid/nohup). Crypto+sports stayed up throughout, state files valid, no exit rules delayed.
- Dec 31 2:16pm CT: watchdog found queued restarts completing — crypto up 2:16pm, sports up 2:17pm, state files valid and updating. Cancelled a second queued crypto restart (2:08pm wrapper, would have duplicated crypto ~2:18pm). Sports' 13 open positions rode through the gap; exit checks may have been delayed until 2:17pm.
- Dec 31 2:47pm CT: watchdog found crypto (up 2:41pm) and sports running, but TWO sports instances (2:17pm old-code + 2:42pm new-code) racing the same state file. Removed the older 2:17pm instance before its next scan; single crypto + single sports remain, both state files valid JSON, no downtime gap, so no exit rules delayed.
- Dec 31 9:46pm CT: watchdog found crypto_multi.py and sports_multi.py both down; single instances restored (crypto up 9:46pm, sports up ~9:47pm after its 30s delay; a duplicate pair from a concurrent restart was cancelled). State files valid JSON; crypto had 0 open positions, sports' 16 open positions rode through — exit checks may have been delayed until ~9:47pm.
- Jan 1 1:01pm CT: watchdog found crypto_multi.py and sports_multi.py both down; restarted single instances (crypto up ~1:01pm, sports up ~1:02pm after its 30s delay). State files valid JSON; crypto open positions (XRP/ETH/DOGE 14:00-window NOs in follow_hold/hold_92/coin lanes) and sports' 19 open positions rode through — exit checks may have been delayed until restart.

### Dec 30 night — Trend Rider (regime filter)
Tim asked why everything is winning (trending market? predictable?)
and proposed a bot that avoids repeated whipsaw hurt and sticks to
trends. Spawned Trend Rider: identical to Follow (control) plus a
regime filter — only trades when the last hour's efficiency ratio
(|net move| / total path) >= 0.35. One variable changed vs Follow.
Standings at spawn: Follow+Hold $133, Momentum Exit $118, Follow
$116, Momentum Quick $110, Quick Exit $109, Momentum Smart $106;
longshots still red. ~70 calibration samples.
- Dec 30 ~8:36pm CT: restart killed crypto, sports, dashboard loop. Relaunched manually; watchdog had not yet caught it. Follow+Hold settled to $140.91 before the restart.

### Dec 30 ~9:10-9:52pm CT — Kalshi feed outage + retry change
Kalshi public feed refused connections (remote-end-closed) from ~9:10pm;
crypto lanes blind, nothing open, no positions harmed. Retry pause
raised 20s -> 60s at ~9:50pm to stop hammering. Tim's instruction:
log it, keep experiment clean, and this window can be excluded from
analysis if it distorts trends. Fix planned Dec 31: authenticated
API key (free) + WebSocket stream + dynamic dashboard.

### Dec 31, 2026 — GitHub live + Hold 92 lane
- Tim created GitHub account **timtmpltn** and public repo **paper-bot-lab**; lab code, journal and logs pushed as portfolio piece #1 (fine-grained token, Contents read/write on that repo only, stored in Muse secure vault; SSH deploy key added but VM proxy blocks SSH, so pushes go via HTTPS Contents API).
- Tim's insight, his words in substance: the conservative lanes lose because fees/spread on early exits bite. Spawned **Hold 92**: Follow entries, no stop-loss, sell only at 92c bid, races Follow+Hold as control. Starts $100 fake.

### Dec 31, 2026 — Hold 92 prediction, stated before results
Tim asked whether leaving at 92c would ever have saved a Follow+Hold loss. Checked the record: Follow+Hold 75 closed trades, 58 wins (+$124.45), 17 losses (-$79.16). Cross-checked the 17 losses against Momentum Exit cash-outs on the same tickers (a proxy for "price reached 92c before dying"): **zero** of the 17 showed that pattern. Losses went down and stayed down; late reversals after 92c have not happened yet in our data.

**Prediction, logged before Hold 92 trades:** the 92c insurance probably buys nothing, and Hold 92 likely finishes behind Follow+Hold by roughly the 8c per win it gives up (minus fees saved on reversals that may never come). If a choppy regime produces post-92 reversals, the lane wins and the prediction is wrong — either way the race decides. Theory, prediction, test, no ego.

### Dec 31, 2026 — Kalshi read-only API key live
Tim created a read-only Kalshi API key (Ed25519, "Read all data" scope only — cannot trade or transfer; a full-access key would be a separate future decision if real money ever clears the retest ladder). Muse's vault cannot store signed-request keys, so the private key lives at ~/.kalshi/private_key.pem (600 perms, gitignored, never in repo). Bots now sign market-data requests: authenticated rate budget instead of anonymous feed blocks. Plumbing change only — no strategy rules touched.

### Dec 31, 2026 — Dynamic dashboard backend live
Tim created Supabase project (free tier) and ran the standings table SQL himself. Pusher copies standings JSON to Supabase every 60s; live.html fetches every 10s and redraws in place. GitHub stays clean — only code/journal commits, no minute-by-minute data pushes (Tim: "all these ugly git pushes i dont want"; standard: "clean and sexy on all fronts"). Education log started (EDUCATION_LOG.md) tracking Tim's learning in bites.

### Dec 31, 2026 evening — Hold 92 lesson (Tim's words)
Tim considered retiring Hold 92 at 12 trades ($86.83, 7W), then realized it himself: "hold 92 is gonna take all the losses of follow hold and less of the wins... and theres extra cost in cutting out early especially with that small gap." Exactly the morning prediction, derived from watching it trade. Decision: lane stays racing to ~100 trades so the prediction is confirmed with a number (exact cost of 92c insurance), not just an opinion. Retirement bar holds even when the answer looks obvious — especially then.

## 2027-01-01 ~12:30 CT — Calibration check #1 (185 matched snapshots)
Model % vs actual YES rate, bucketed. Tails honest (0-10%→0%, 90%+→100%), middle overconfident: model 60-70% actually hit 39%, 50-60% hit 40%, while 40-50% hit 69% (too pessimistic there). Market ask tracked actual better than model mid-range. Buckets small (9-24), noisy, coins correlated. Read: edge is not "model smarter than market" everywhere — it's where model/market disagree 7+pts, mostly toward tails. Reinforces: 200 trades ≠ proven. Follow+Hold ~$180, 146/199 at check.

## 2027-01-01 ~12:34 CT — Coin Lab lanes spawned (Tim's idea)
Tim: "i wanna make some lanes that test on one coin? but dunno if it belongs with the rest of the lanes it will get too crowded" — solution: browser-style tabs on live dashboard, Main Lanes / Coin Lab. Five single-coin Follow+Hold clones (coin_btc/eth/sol/xrp/doge), identical rules (55%+, ask 50-85c, 7pt edge, hold to settlement), fresh $100 paper each, coin filter only. No existing lane touched.
Pre-registered prediction (thinness theory, from today's calibration check: DOGE +$41.82 of Follow+Hold profit, BTC -$4.75): DOGE-only profits, BTC-only flat/loses. Edge = stale price tags on thin coins, not model smarter than market. If BTC-only profits too, theory is wrong and the model itself has edge. Caveat logged: DOGE thin cuts both ways real-money (partial fills/slippage paper can't see).

## 2027-01-01 ~12:50 CT — Runtime restart downtime, relaunched
Runtime restart killed lab processes; first relaunch attempt partially failed (cd applied only to first background job, so pusher/ws/sports started in wrong cwd and died). Cleaned stuck bash wrappers, relaunched with per-process cwd. Verified exactly one each: crypto_multi.py 480 (PID 1684), push_standings.py (PID 1784, log shows pushed 200), ws_feed.py (PID 1787, connected/subscribed), sports_multi.py 720 (PID 1790, after 30s delay). Crypto log fresh entries 18:50:34Z. Downtime gap flagged; trades/exits during gap may be delayed/missed — do not treat as clean continuous data.

## 2027-01-01 ~13:15 CT — Bottom lane bars restored + accuracy audit (Tim's request)
Tim asked for the old static-dashboard bottom bars back: click a lane → large equity graph + that lane's buys/sells, on both tabs, Coin Lab consistent with Main. Done in live.html: clickable lane bars at bottom of Main (crypto+sports) and Coin Lab, each with large graph ($100 line, hi/lo, start→now labels), open positions table, last-40 buys/sells. Coin Lab also gained Recent Coin Lab trades table. Pusher now sends per-lane trade history (lane_trades) and per-section series (series_crypto/series_sports); pusher restarted only, no bot/lane changes.
Accuracy audit (every displayed var vs state/log files): equity=cash+open cost, P/L=equity-100=state pnl, wins/trades, open count, positions, bought/sold/entry prices, trade P/L, settled-win=100c — all matched exactly. Mismatches found & fixed: (1) series name collision — sports Follow/Longshot/etc. cards were drawing CRYPTO sparklines; now separate series per section and explicit lane lists (sports grid no longer shows 4 duplicate base lanes). (2) Carried-over lanes (follow/longshot/long_strict/follow_hold) graph ended ≠ equity because log starts after BTC-race migration (Follow+Hold graph 181.68 vs equity 184.35); series now anchored to end at current equity, start label shows bankroll at log start. (3) Sports recent trades showed blank market/side; now show team label. (4) Equity bar saturated at $100; now full=$200. (5) Stamp now shows data age + STALE warning >60s. Note: runtime restarted ~13:01 CT killing all lab processes; pusher relaunched for this change, trading bots NOT restarted here — watchdog/parent to relaunch; standings stale from ~13:01 CT until bots return.

## 2027-01-01 ~13:01 CT — Runtime restart downtime
Runtime restart killed crypto/sports/ws (pusher relaunched separately, PID 2413). Relaunched ~13:15 CT: crypto_multi.py 480 (PID 2555), ws_feed.py (PID 2557), sports_multi.py 720 after 30s delay (PID 2601), all cwd kalshi-paper-bot, setsid/nohup, logs /tmp. Verified: exactly one each, pusher pushed 200 (19:16:05Z), ws connected+subscribed 14:30 ET tickers, crypto settling/entering on relaunch. Sports log shows one startup 'step error: invalid literal OFF' — process alive, watch next scan. Gap ~13:01-13:15 CT flagged not-clean data; delayed exits/missed entries possible.

## 2027-01-01 ~13:27 CT — Downtime + watchdog root-cause fix
Runtime restart killed all 4 lab processes again; Tim reported dashboard STALE 13:27 CT. Relaunched ~13:28 CT: crypto 2250, pusher 2254, ws 2258, sports 2262; Supabase updated_at fresh (15s). Gap since ~13:16 CT flagged not-clean data.
Watchdog diagnosis: cron WAS firing every 15m (last 13:16, next was 13:31) but (a) only checked crypto+sports, never pusher/ws — dashboard could stay STALE with bots up; (b) instructed plain `pgrep -af crypto_multi.py`, which self-matches the checker's own shell command line and falsely reports running (runs finished in ~8s). Fixed: new `relaunch_lab.sh` in lab dir uses bracket-pattern pgrep, per-process cd subshell, setsid nohup, all four processes, exactly-one each; watchdog cron now runs that script every 10m (5m = 288 runs/day exceeds 200/day cron quota; 10m = 144/day, total scheduled 148/day), journals relaunches, silent routine, reports repeated failure only.

## 2027-01-01 ~14:04 CT — STALE again; watchdog innocent, interval gap
Tim reported dashboard STALE 14:04 CT, all processes dead. Diagnosis: VM boot time 14:02 CT (`who -b`, uptime 2m) — runtime restart killed all 4 processes ~2 min before Tim noticed. Watchdog cron had fired on schedule 13:37/13:47/13:57 CT (all succeeded, nothing to relaunch, no journal entries — correct) and next run was 14:07:59 CT, so it simply had not fired yet post-restart. Not a script/cron-context failure: exec bit set, bracket pgrep, per-process cwd all fine.
Relaunched manually via relaunch_lab.sh ~14:04 CT: crypto 1758, pusher 1762, ws 1766, sports 1770 (after 30s delay). Kill-test: killed pusher only, ran `timeout 25 relaunch_lab.sh` exactly as cron does — revived pusher (1831), others untouched, exit 0. Supabase standings updated_at 20:05:36Z vs now 20:05:40Z (4s fresh), pusher log pushed 200. Exactly one of each verified.
Note: sports count in script reads 1 during its 30s sleep wrapper (wrapper cmdline contains the pattern) — benign, acts as a lock against double-launch; python appears after exec.
Gap ~14:02-14:04 CT flagged not-clean data. Inherent limit: 10m watchdog interval = up to ~10m stale after a restart (5m exceeds cron quota). No lane/code changes.

## 2027-01-01 ~14:14 CT — Watchdog relaunch after runtime restart
Watchdog flagged all 4 lab processes missing (poll 14:13 CT); VM boot 14:08 CT, so runtime restart killed them ~14:08 CT. Ran relaunch_lab.sh ~14:14 CT: crypto_multi.py 480 (PID 1754), push_standings.py (PID 1759), ws_feed.py (PID 1762, connected/subscribed), sports_multi.py 720 (PID 1766, after 30s delay). Verified exactly one each; pusher log shows one transient "Remote end closed connection" then pushed 200 (twice by 14:14:39 CT). Gap ~14:08-14:14 CT flagged not-clean data; delayed exits/missed entries possible. No lane rule/code changes.

## 2027-01-01 ~14:16 CT — Watchdog relaunch (repeat, minutes after prior)
Watchdog flagged all 4 lab processes missing again (poll 14:15 CT), shortly after the ~14:14 CT relaunch above; VM boot unchanged (14:08 CT), so processes were killed again without a VM reboot. Ran relaunch_lab.sh ~14:16 CT: crypto_multi.py 480 (PID 1988), push_standings.py (PID 1992), ws_feed.py (PID 1996, connected/subscribed to 15:30 ET tickers), sports_multi.py 720 (PID 2000, after 30s delay, scan done). Verified exactly one each at 14:16:50 CT; pusher log shows pushed 200 repeatedly with intermittent "Remote end closed connection without response" errors between successes (latest pushed 200 by 14:17:18 CT). Gap from sometime after 14:14 CT to ~14:16 CT flagged not-clean data; delayed exits/missed entries possible. No lane rule/code changes.

## 2027-01-01 ~14:20 CT — Insights tab (Tim's request)
Third dashboard tab, deep teal/violet so it reads as analysis not lanes. Stats header (lane-trades closed, best lane, entries today, lab age, calibration n, open count, no-trade gaps), race chart (all 11 main crypto lanes time-based, toggle legend, gray bands = >30m no-trade gaps from log — downtime+passing, labeled honestly), calibration chart (model vs actual buckets, n-sized dots, market line, diagonal), per-coin Follow+Hold P/L heatmap, entry-price buckets, live open positions (crypto bid/value/unrealized from ws_prices.json; sports cost-only, no invented bid). Edge scatter NOT built: edge isn't logged per closed trade and snapshot-derived edge is invalid (model moves between calibration snapshot and entry; proxy ranged -64 to +48pts) — entry-price buckets chart real logged data instead, caption says so. Pusher payload gained insights block; race points epoch+downsampled after 205KB payload truncated proxy read-back (now ~166KB). Accuracy: race endpoints = equity exact all lanes, coin P/L sums to log P/L (+$88.18; equity +$90.85 incl. pre-log carryover, captioned), calibration 194 matched recomputed, Node render test no NaN. Pusher restarted only; bots untouched.

## 2027-01-01 ~14:17 CT — Watchdog relaunch (third in ~4 minutes)
Watchdog flagged all 4 lab processes missing again (poll 14:17:50 CT), minutes after the ~14:14 and ~14:16 CT relaunches above; VM boot unchanged (14:08 CT). Ran relaunch_lab.sh ~14:17:54 CT: crypto_multi.py 480 (PID 2258), ws_feed.py (PID 2266, connected/subscribed to 15:30 ET tickers), sports_multi.py 720 (PID 2271, after 30s delay). Pusher did not show in the script's 5s check (count=0) but was running by ~14:18 CT and PID changed again to 2423 by 14:18:30 CT — possible concurrent watchdog runs or pusher restarts. Verified exactly one each at 14:18:51 and 14:19:07 CT; pusher log shows pushed 200 repeatedly (fresh 14:19:03 CT) with an intermittent "Remote end closed connection without response" error. Crypto log fresh entries 14:17:55 CT. Gap from sometime after the ~14:16 CT relaunch to ~14:17:54 CT flagged not-clean data; delayed exits/missed entries possible. Repeated process deaths within minutes flagged — not a routine one-off. No lane rule/code changes.
Downtime note: bots found dead again ~14:20 CT during Insights deploy verification (pusher survived); relaunched via relaunch_lab.sh, exactly one each. Gap flagged not-clean.

## 2027-01-01 ~14:27 CT — Watchdog relaunch
Watchdog flagged all 4 lab processes missing (poll 14:27 CT); last pre-relaunch crypto state update ~14:22 CT. Ran relaunch_lab.sh: crypto_multi.py 480 (PID 1723), push_standings.py (PID 1727), ws_feed.py (PID 1732, connected/subscribed to 15:30 ET tickers), sports_multi.py 720 (PID 1736, after 30s delay). Verified exactly one each at 14:28:45 CT; pusher log shows pushed 200 repeatedly. Gap ~14:22-14:27 CT flagged not-clean data; delayed exits/missed entries possible. No lane rule/code changes.

## 2027-01-01 ~14:29 CT — Watchdog relaunch (repeat)
Watchdog flagged all 4 lab processes missing again (poll 14:29:41 CT), minutes after the ~14:27 CT relaunch above. Ran relaunch_lab.sh: crypto_multi.py 480 (PID 2010), push_standings.py (PID 2014), ws_feed.py (PID 2019, connected/subscribed to 15:30 ET tickers), sports_multi.py 720 (PID 2022, after 30s delay). Verified exactly one each at ~14:30 CT; pusher log shows pushed 200 repeatedly with intermittent "Remote end closed connection without response" errors between successes. Gap from sometime after 14:28:45 CT verification to ~14:29 CT relaunch flagged not-clean data; delayed exits/missed entries possible. Repeated process deaths within minutes continue — not a routine one-off. No lane rule/code changes.

## 2027-01-01 ~14:31 CT — Insights scope labels (Tim's catch)
Tim: highlight that much of Insights data is across all 5 crypto coins. Added scope banner atop Insights (lanes trade BTC/ETH/SOL/XRP/DOGE together; coins correlated, not 5 independent bets; per-coin truth in heatmap + Coin Lab) and badges per panel, verified against push_standings.py aggregation: race/calibration/entry-price = all 5 coins pooled; heatmap = per-coin split (the exception); open positions = all 5 coins + sports; stats header labels scoped honestly (totals all lanes/crypto+sports, calibration all 5 coins). Display only, no bot/rule changes.
