# Education Log — Tim

What I'm learning, in bites, with quizzes. Slow on purpose: understanding
means I can say it back in my own words. Math level comes later, when ready.

## Dec 31, 2026 — GitHub
- **Repo** = one project's folder + its version history. **Commit** = a saved
  snapshot with a note. Old code isn't thrown away; history is a timeline.
- **Git** = the tool (runs on my computer). **GitHub** = one company's website
  hosting Git repos. GitLab/Bitbucket are alternatives. Git is not a file system.
- **Public/private key**: public key is a lock anyone can see; private key is
  the only key that opens it. Stealing the lock doesn't let you impersonate me.
  (Behavior level understood; the math underneath comes someday, slow.)
- **Deploy key** = one spare key to one repo, revocable. **Token** = spare key
  with rules (one repo, one permission, expires). **API key** = same family;
  Kalshi's version signs requests with a key pair.
- My analogy: GitHub Apps = handing Twinkle a keyring of spare keys in an envelope.
- Created: GitHub account `timtmpltn`, public repo `paper-bot-lab`, fine-grained
  token (Contents read/write, that repo only). SSH blocked by network proxy, so
  pushes go via HTTPS API.

## Dec 31, 2026 — Probability & markets
- **Vig** = bookmaker's cut baked into odds (both sides -110 = 104.8%).
  Kalshi has no vig; toll = spread (~1c, verified live) + fee. Cheaper market.
- **Edge** = price is wrong in my favor. Model says 72%, price 65c = 7 pts edge.
  Edge comes from someone else being wrong — in our lanes, Kalshi's quote
  lagging Coinbase spot.
- **Mispricing**: price tag disagrees with the odds. Milk mislabeled $2 when
  worth $4. Captured at buy time; holding just collects, selling early pays
  spread+fee again.
- **Worth = average payout**, not the payout. Worth 75c = pays 100c 75% of
  time, 0c 25% of time. Many small bets buy the average; one bet is luck.
- **Two percentages**: crowd % (the price, from people's bets) vs model %
  (math from spot + volatility + time left). Edge = they disagree. Calibration
  graph tests whose % is honest.
- **Volatility** pulls probabilities toward 50%. Scheduled events (Fed) make
  calm-hour volatility estimates overconfident.
- Math to study: probability → distributions (bell curve) → statistics
  (sample size, luck vs edge) → calculus later. StatQuest recommended.
- Follow+Hold too-good-to-be-true check: 58W/17L, ~3-4% by chance if truly
  break-even. Probably real edge + hot regime + luck. 200-trade bar stands.

## Dec 31, 2026 — Keys & architecture
- Kalshi read-only API key created (Ed25519, Read all data only). Full-access
  key = separate future decision if real money ever clears the retest ladder.
  Minimum access for the job, always.
- Muse vault can't store signed-request keys; private key lives locked-down
  on the lab computer, gitignored, never in repo.
- **Dynamic dashboard**: publish page once, numbers live in a database
  (Supabase), page fetches fresh JSON every 10s. No republishing, no commit
  spam. GitHub = my work (clean history); database = live numbers.
- Standard: clean and sexy on all fronts. Notes readable and traceable.
