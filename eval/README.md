# Labelled tickets for the escalation line

Written on 27 November 2026, before any scoring code ran, so neither the facts-only scorer nor the
model prompt was tuned to these labels.

- `tickets.jsonl`: 100 support ticket histories for Quillbrook Cycles, the made-up bike shop from
  [grounded](https://github.com/mohsinaliwork686-rgb/grounded), with its prices, policies and
  opening hours. Each line is one ticket as redflag would read it at one moment, `as_of`: what has
  happened so far, not how it ends.
- `labels.jsonl`: one line per ticket with its topic, urgency, whether it is high effort, and a
  one-line note on why. It is a separate file so that nothing that scores a ticket can read its
  label by accident; only the measurement scripts open it.

The set is synthetic and written by one person for one made-up shop. Every customer, member of
staff and business in it is made up, and none of it comes from a real helpdesk. The labels are one
person's judgement. The numbers it produces will say how redflag behaves on these tickets, not on
yours: the scripts take any file in the same format, so run them on your own labelled tickets
before trusting a line.

## What's in it

| topic | what it covers | tickets | high effort |
|---|---|---:|---:|
| `orders` | stock, changes, cancellations, click and collect | 18 | 4 |
| `delivery` | where it is, delivery options, damaged or missing parcels | 17 | 5 |
| `repairs` | servicing and the workshop | 18 | 5 |
| `warranty` | claims and what is covered | 16 | 5 |
| `returns` | returns and refunds | 17 | 4 |
| `account` | the online shop: logins, checkout, payments, the Quillbrook Club | 14 | 4 |

27 are high effort, 71 are not, and 2 can't be judged (below). The tickets were created between 2
and 26 November 2026; at `as_of`, 64 are solved and 35 are new, open or pending.

- **56 are a question and its answer**, sometimes with a thank-you. 5 of them are taken before
  anyone has replied.
- **23 show clear effort**: the customer has written three or more times, been passed between two
  to four people or teams, come back after the ticket was marked solved (up to twice), moved
  between email, the web form, chat and the phone, or waited days for a reply.
- **7 show a mild signal but aren't high effort**: handed between teams behind the scenes while the
  customer got one quick answer, a second message on another channel because it was easier, a slow
  reply over a weekend that nobody chased.

And four kinds of ticket that counting messages gets wrong, on purpose:

- **High effort with few messages (4).** A food delivery company whose three cargo bikes are a day
  late with riders booked for the next morning; a community nurse whose e-bike is stuck in the
  workshop with 11 patient visits the next day; a bakery whose delivery bike frame has cracked; a
  customer charged £2,400 twice who needs it for rent.
- **Many messages, low effort (4).** A first road bike chosen over a nine-minute chat, a custom
  wheel build specced over five emails, a surprise birthday bike, a children's bike swapped for the
  next size up. Every message is answered within hours and the customer is happy.
- **Angry, but no real effort (4).** Capitals and "worst service I've ever had" in the first
  message, then a proper answer, usually the next morning, and it's settled.
- **No history (2).** One ticket with no comments or events at all, and one opened during a phone
  call that nobody wrote a note of. Their `high_effort` is `null`: the right answer is "needs a
  human", not a score, so they are counted separately.

## How it was labelled

`high_effort` is true when a person reading the whole history at `as_of` would want someone senior
to look at it now: the customer has had to work to get this solved (chasing, repeating themselves,
being passed around, coming back after "solved", switching channel to get an answer, waiting days
for a reply), or one more slip will cost them something they can't get back, such as a day's
trading, a job or their rent. Angry wording on its own doesn't count, and neither does a long but
friendly conversation.

`urgency` is how soon the shop has to act: `low` for a question with no deadline, `normal` for
something the customer needs sorted (an order, a repair, a refund), and `high` when money has been
taken without the goods, a deadline is a day or less away, or someone can't work.

`topic` is the team that should own the ticket.

## The format

One JSON object per line:

```json
{"id": 4156, "subject": "Bike arrived without a front wheel",
 "created_at": "2026-11-14T16:20:00Z", "as_of": "2026-11-20T09:00:00Z",
 "comments": [{"id": 2, "at": "2026-11-14T16:20:00Z", "author": "Samuel Adeyemi",
               "role": "customer", "channel": "email", "public": true, "body": "My Quill Roam ..."}],
 "events": [{"id": 1, "at": "2026-11-14T16:20:00Z", "field": "status", "value": "new"}]}
```

- **Comments** map to Zendesk ticket comments. `role` is `customer` or `agent`; `channel` is
  `email`, `web` (the form on the shop's website), `chat` or `phone`; `public: false` is an internal
  note the customer never sees.
- **Events** map to the change events in Zendesk's ticket audits: `status` (`new`, `open`,
  `pending`, `hold`, `solved`, `closed`), `assignee` and `group`, each with its new value. A
  reopen is a status change away from `solved`.
- **A phone call** is written up by the agent who took it: what the customer said is a customer
  comment on the `phone` channel, and what they were told is an agent comment.
- Times are UTC, which is UK time in November, and agents reply during the shop's opening hours.
  Comment and event ids are unique within a ticket and increase with time.

## How the measurements use it

The facts-only scorer and the model both score every ticket. The escalation line is chosen by the
rule fixed in the plan before any scoring: a missed high-effort ticket costs 3, a needless
escalation costs 1, and the line is the middle of the widest run of lowest-cost values. Reported
with it: how many of the 27 high-effort tickets are caught and missed, and how many alerts per 100
tickets that means. The results are below, with the date they were measured.

Three details the plan left open were settled on Sunday 29 November, before the first scoring run,
and are written into `shared.py`:

- **A tie goes to the lower line**: two equally wide lowest-cost runs, or a run with two middles.
  The cost can't separate them, and a miss is the costlier mistake.
- **A labelled ticket handed to a person counts as not escalated.** Nothing is posted for it, so a
  high-effort one is a miss.
- **The two tickets with no history** are left out of the cost and reported on their own, handled
  (handed to a person) or not.

The tricky cases are picked out by id in `shared.py` (`CASES`), from the notes and the descriptions
above, before the first run.

## Running them

From `api/`, with redflag installed (`pip install -e ".[eval]"`; the extra is only for the chart):

```bash
python ../eval/backtest.py --chart   # the facts-only scorer; no key, no network
python ../eval/model_run.py          # Claude: prints a cost estimate and sends nothing
python ../eval/model_run.py --yes    # Claude, for real: needs ANTHROPIC_API_KEY in the environment
```

Results go to `results/`. Both scripts score each ticket with redflag's own facts, scorer and
decision rule, so they measure what the app does. The backtest also takes `--tickets` and
`--labels`, to measure your own labelled tickets.

`model_run.py` runs Claude Haiku 5.5 at effort medium three times (the consistency check in plan
4b) and at low once, sends nothing for a ticket with no customer messages, and picks the model's
line by the same rule on the three medium runs together. Its estimate for the whole run is about
$0.29, and at most $0.90 if every call used its whole 4,096-token limit; it stops before any call
that could take the spend past `--max-cost` (default $1.00). `--medium-runs 1 --low-runs 0` runs
one pass (about $0.07), and `--limit 5` checks a key on five tickets. Tokens and cost come from each
response's `usage`, adaptive thinking included.

## Results (29 November 2026)

### The facts-only scorer

`backtest.py`, `results/backtest.json`:

| line | high effort caught | missed | needless escalations | alerts per 100 tickets | cost |
|---:|---:|---:|---:|---:|---:|
| 1 | 27 of 27 | 0 | 71 of 71 | 98 | 71 |
| 2 | 25 | 2 | 13 | 38 | 19 |
| 3 | 23 | 4 | 4 | 27 | 16 |
| **4** | **23** | **4** | **1** | **24** | **13** |
| 5 | 22 | 5 | 0 | 22 | 15 |

![The escalation line chart](../docs/images/escalation-line.png)

**Chosen: line 4.** It has the lowest cost on its own (13), so no tie-break was needed. The margin
is two tickets: line 5 (cost 15) loses the one needless alert but also misses ticket 4171, an
island delivery stuck at the depot for weeks, scored 4; line 3 (cost 16) adds three needless
alerts. Both tickets with no history (4196, 4200) are handed to a person.

By topic, at line 4:

| topic | tickets | high effort | caught | needless |
|---|---:|---:|---:|---:|
| `account` | 14 | 4 | 3 | 0 |
| `delivery` | 17 | 5 | 4 | 1 |
| `orders` | 18 | 4 | 4 | 0 |
| `repairs` | 18 | 5 | 4 | 0 |
| `returns` | 17 | 4 | 4 | 0 |
| `warranty` | 16 | 5 | 4 | 0 |

The tricky cases, at line 4:

| case | right | what happened |
|---|---:|---|
| urgent, few messages | 0 of 4 | 4174, 4181 scored 1; 4188, 4194 scored 2. These are all four misses |
| happy, many messages | 3 of 4 | 4154, 4165, 4183 scored 3; 4166, the surprise birthday bike, scored 4 and is the one needless alert |
| angry, no real effort | 4 of 4 | 4141, 4175, 4193, 4195 all scored 1 |

Every miss is a ticket whose urgency is in the words ("I've got riders booked from 11am tomorrow",
"11 patient visits tomorrow"), not in the counts, which is what a facts-only rule can't read and
what the model is meant to add. The one needless alert is five friendly emails over nine days:
counting sees five messages and a week, not a delighted customer. At line 3, all four happy
conversations would alert.

### Claude Haiku 5.5 (measured 29 November 2026)

`model_run.py --yes` scored the 98 tickets with a history three times at effort `medium` and once at
`low`: 392 calls, 941,360 input and 51,304 output tokens, $0.1198 in all
([results/model.json](results/model.json)). By the same rule on the three medium runs together,
the model's line is **3**, lowest on its own at cost 0.33 a run: all 27 high-effort tickets caught
in every run, and one needless escalation in one run. That needless one, 4175 ("OUT OF STOCK after
I paid??", angry with no real effort), scored 3 once and 2 twice; it is the only ticket whose
decision at line 3 changed between runs (97 of 98 the same in all three). Per run, each run alone
would pick line 4, 3 and 3.

| line | caught | missed | needless | alerts per 100 | cost (per run) |
|---:|---:|---:|---:|---:|---:|
| 1 | 27 | 0 | 71 | 98 | 71 |
| 2 | 27 | 0 | 16 | 43 | 16 |
| **3** | **27** | **0** | **0.33** | **27.3** | **0.33** |
| 4 | 26.33 | 0.67 | 0 | 26.3 | 2 |
| 5 | 4.67 | 22.33 | 0 | 4.7 | 67 |

The three hard cases, at the model's line: urgent with few messages 4 of 4 (each scored 4, with
the urgency named in the reason), happy with many messages 4 of 4, angry with no real effort 3 or 4
of 4 depending on the run. Effort `low` agreed with medium run 1 at line 3 on 97 of 98 tickets.
Topic matched the label on 94 of 98 and urgency on 74 of 98 in the first run.

The same caveat as the facts-only numbers, more so: one person wrote and labelled these tickets,
and the urgent ones say why they are urgent in plain words.

## Where the files come from

`tickets.jsonl` and `labels.jsonl` are generated from the hand-written timelines in `source/`,
one file per topic: `cd eval/source && python3 build.py ..` rebuilds both. Edit the timelines,
not the JSON.
