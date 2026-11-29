# redflag

[![ci](https://github.com/mohsinaliwork686-rgb/redflag/actions/workflows/ci.yml/badge.svg)](https://github.com/mohsinaliwork686-rgb/redflag/actions/workflows/ci.yml)
[![MIT licence](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**Spot the support tickets that are about to go wrong, from their history, before the customer
gives up.** redflag reads each ticket with everything that has happened on it, counts the facts
that show effort instead of guessing them, lets a model read the words for what the numbers miss,
and escalates the high-effort ones to the right people. The line it escalates at was measured on
labelled tickets, by a rule fixed before any scoring.

**Result:** on 100 labelled tickets, Claude Haiku 5.5 caught all 27 high-effort ones in each of
3 runs, with 1 needless alert in one of them, for $0.0003 a ticket. The facts-only rule, which needs
no key, caught 23 and missed every urgent ticket with only one or two messages.
[How it was measured](#what-the-measurements-found)

FastAPI, SQLite, Claude Haiku 5.5 with structured output, a facts-only rule that needs no key, a
signed Zendesk webhook, Slack incoming webhooks, and a small server-rendered review page.

## The problem

Support tickets land in one queue and get worked roughly in order. The ones that cost a business
most come from customers who have already written three times, been passed between agents, or
reopened a ticket that was marked solved. In the queue they look ordinary, so nobody senior hears
about them until the customer is angry. Customer Effort Score surveys measure exactly this, but
they arrive after the damage is done.

Asking a language model "is this customer frustrated?" is the obvious fix and an unreliable one.
It reads the last message, not the history. It can give different answers on different runs. And
nobody measures how often it misses the tickets that matter.

## What it does

- **Counts the facts.** Customer messages, reopens after "solved", how many agents and groups the
  ticket went through, channel switches, messages that repeat an earlier one, hours waiting for a
  reply and hours since first contact. Each fact lists the comment and event ids it was counted
  from, so any number can be checked against the ticket by hand.
- **Scores effort from 1 to 5.** With an API key, Claude Haiku 5.5 reads the messages beside the
  counted facts and answers in a fixed schema: topic, urgency, effort and a one-line reason. Nothing
  is parsed out of free text. Without a key, a facts-only rule written before any ticket was scored
  does it, so the demo, the tests and the measurement baseline need no key.
- **Escalates at a measured line**, each scorer at its own. When it can't tell (no customer
  messages, a model error, a refusal, an answer cut off), the ticket is marked "needs a human" and
  nothing is written or posted.
- **Starts in shadow mode**: every decision is logged and nothing else happens, so you can read
  what it would have done for a few days before letting it act.
- **Live, it writes back and then posts.** Tags, the score and a private note go to the Zendesk
  ticket (never a public reply); then a message goes to the topic's Slack channel with the link,
  the score and the reason, and no contact details. If the write-back fails, nothing is posted.
- **Keeps a log that can't be rewritten.** Every decision is stored with the facts it saw, the
  model, the prompt version, the line and the tokens it used. A person's correction is a new row
  beside the original, and a database trigger refuses any edit to what was decided.
- **Has a review page** that lists recent decisions with their facts and reason, and takes a
  correction to the effort or topic. It's off unless you set a token.

![The review page: ticket 4200, "Warranty claim", needs a human because the history has no
customer messages, and a person's correction sets its topic to warranty, shown beside "redflag
said none". Below it, ticket 4199 is escalated at effort 5 of 5, topic account, urgency high,
because "early access ends tonight, the promised email never came, and the customer has switched
chat to email to phone with three owners on the ticket", with the nine counted facts under each
and the tokens the call used](docs/images/review-desktop.png)

*The review page scored by Claude Haiku 5.5 at its line of 3: its real answers from the
measurement run, replayed through the pipeline and log with no API call, and one correction made
through the page. It also works at [phone width](docs/images/review-phone.png) and in
[dark mode](docs/images/review-dark.png).*

Here is the Slack message for an escalation, as `slack.py` builds it from Claude's recorded answer.
This is the real Block Kit payload drawn as HTML in Slack's style, not a screenshot of Slack;
nothing has been posted to a real workspace:

![A Slack-style preview, labelled as not a Slack screenshot: "Effort 4 of 5 · warranty", a link to
ticket 4158, "Rust on a 6-month-old frame", with Claude's one-line summary, effort 4 of 5 at line 3,
urgency normal, scored by claude-haiku-5-5, why: the customer has written 3 times across 2
channels, sent photos twice and was passed from Warranty to Front desk, waiting 62.5 hours, and a
link to review or correct it](docs/images/slack-preview.png)

## Try it

Needs Docker.

```sh
git clone https://github.com/mohsinaliwork686-rgb/redflag
cd redflag
docker compose up --build
```

Before the server starts, demo mode scores the 100 labelled demo tickets in shadow mode into the
decision log. The logs then print the review page's address, http://localhost:8020/review, and a
token made up for that run. Sign in with it. Nothing is posted anywhere, and no key is needed: the
facts-only rule scores them.

With Claude scoring instead, pass your key from the shell so it isn't saved in a file or your
history. It makes 98 calls to Haiku 5.5, a few cents. A ticket history is decided once, so start
from an empty log:

```sh
read -s ANTHROPIC_API_KEY && export ANTHROPIC_API_KEY
docker compose down -v && docker compose up --build
```

Without Docker, from `api/` with Python 3.12 or later:

```sh
python3 -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
redflag score ../eval/tickets.jsonl                       # each ticket's facts and facts-only score
redflag run ../eval/tickets.jsonl --shadow --db demo.db   # the whole pipeline, logged, nothing posted
export REDFLAG_REVIEW_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(24))')
echo "$REDFLAG_REVIEW_TOKEN"; REDFLAG_DATABASE=demo.db uvicorn redflag.app:app --port 8020
```

For a real helpdesk, set the Zendesk and Slack settings below, point a Zendesk webhook (with a
signing secret) at `/zendesk/webhook`, and leave `REDFLAG_SHADOW` on until the log looks right.

## What the measurements found

The tickets were labelled before any scoring code ran: 100 histories for a made-up bike shop, 27
high effort, 71 not, and 2 with no history to judge. Each line from 1 to 5 is scored by the rule
fixed in the plan on Friday: **a missed high-effort ticket costs 3, a needless escalation costs 1,
and the line is the middle of the widest run of lowest-cost values**, a tie going to the lower line.
The method, the full tables and the caveats are in [eval/README.md](eval/README.md).

### The facts-only scorer: line 4 (measured 29 November 2026)

| line | high effort caught | missed | needless escalations | alerts per 100 tickets | cost |
|---:|---:|---:|---:|---:|---:|
| 1 | 27 of 27 | 0 | 71 of 71 | 98 | 71 |
| 2 | 25 | 2 | 13 | 38 | 19 |
| 3 | 23 | 4 | 4 | 27 | 16 |
| **4** | **23** | **4** | **1** | **24** | **13** |
| 5 | 22 | 5 | 0 | 22 | 15 |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/escalation-line-dark.png">
  <img alt="Caught, missed and needless escalations at each line from 1 to 5, and the cost, with line 4 marked: 23 caught, 4 missed, 1 needless, cost 13, the lowest" src="docs/images/escalation-line.png">
</picture>

Line 4 has the lowest cost on its own, so no tie had to be broken. It catches 23 of the 27
high-effort tickets with one needless alert, and the two tickets with no history are handed to a
person. The margin is two tickets: line 5 drops the needless alert but also misses an island
delivery stuck for weeks, and line 3 adds three needless alerts. Line 4 is the facts-only default.

What it gets wrong is what counting can't see:

- **Urgent, few messages: 0 of 4 caught.** A delivery business whose cargo bikes are a day late, a
  community nurse without her e-bike for 11 visits tomorrow, a bakery's cracked delivery bike, and
  £2,400 taken twice from someone who needs it for rent. One or two messages each, so effort 1 or
  2. These are all four misses.
- **Happy, many messages: 3 of 4 right.** The fourth, a surprise birthday bike planned over five
  friendly emails, is the one needless alert. At line 3 all four would alert.
- **Angry, no real effort: 4 of 4 right.** Capitals don't count as effort, and the rule never sees
  them.

That gap is what the model is for: reading "I've got riders booked from 11am tomorrow" in the
words.

### Claude Haiku 5.5: line 3 (measured 29 November 2026)

Every ticket was scored three times at effort `medium`, for the consistency check, and once at
`low`. The table is the three medium runs together, counts averaged per run:

| line | high effort caught | missed | needless escalations | alerts per 100 tickets | cost |
|---:|---:|---:|---:|---:|---:|
| 1 | 27 of 27 | 0 | 71 of 71 | 98 | 71 |
| 2 | 27 | 0 | 16 | 43 | 16 |
| **3** | **27** | **0** | **0.33** | **27.3** | **0.33** |
| 4 | 26.33 | 0.67 | 0 | 26.3 | 2 |
| 5 | 4.67 | 22.33 | 0 | 4.7 | 67 |

Line 3 has the lowest cost on its own, so it is the Claude default. It caught all 27 high-effort
tickets in every run, and raised one needless alert in one run of three. That ticket, "OUT OF
STOCK after I paid??", is an angry customer with no real effort, scored 3 once and 2 twice, and it
is the only ticket whose decision changed between runs: the same decision on 97 of 98 tickets in
all three. 85 of the 98 got exactly the same score every time; the other 13 moved by one point.

It caught the four urgent tickets the facts-only rule missed, from the words: "riders booked from
11am tomorrow", "That's my rent money for next week", "11 patient visits tomorrow", and a bakery
doing its delivery round by car. Effort `low` agreed with medium at line 3 on 97 of 98 tickets.

All 392 calls cost $0.12: about 2,400 input and 130 output tokens a ticket, $0.0003 each, and about
two seconds a call. The full results are in
[eval/results/model.json](eval/results/model.json).

Read this with the first caveat in [What it doesn't promise](#what-it-doesnt-promise): the tickets
were written and labelled by one person, and the words that make a ticket urgent are in them on
purpose. Real tickets are messier, so 27 of 27 here is a ceiling, not a promise.

## What broke

- **The facts-only scores bunch at the ends.** Of the 98 tickets it scored, 60 got effort 1 and
  22 got effort 5, and only 16 landed in between. So the line has little to choose from: moving it
  from 4 to 5 changes two tickets. The backtest still picks 4 by the rule, but the margin is thin,
  and the table above shows it rather than hiding it.
- **Counting can't see urgency.** It missed all four urgent tickets with one or two messages: cargo
  bikes a day late for a delivery business, and £2,400 taken twice from someone who needs it for
  rent. With one or two messages each, every count stayed low, so each scored 1 or 2. That is the
  gap the model scorer is there to close, and on these tickets it did: Claude caught all four.
- **The model wobbles on anger.** The one ticket whose decision changed between Claude's runs is
  "OUT OF STOCK after I paid??": capitals and anger, but no real effort. It scored 3 once and 2
  twice, so at line 3 it is one needless alert in three runs. Shadow mode and the review page are
  there for exactly this.
- **More messages isn't more effort.** The one needless alert is a surprise birthday bike planned
  over five friendly emails. The rule counts customer messages, so a happy, chatty customer looks
  like one who is chasing. At line 3, all four happy, many-message tickets would have alerted.

## How it works

```
  Zendesk webhook (signed)  or  a JSON file of tickets
        |
        v
  the history: comments, channels, status, assignee and group changes, times
        |
        v
  facts, counted, each with the ids it came from
        |
        v
  score: Claude Haiku 5.5 reads the messages beside the facts (structured output),
         or the facts-only rule without a key
        |
        v
  decide: escalate at or above the scorer's line; "needs a human" when there's no score
        |
        v
  log the decision first (the log's unique key stops a duplicate webhook acting twice)
        |                          live mode only
        +-----------------> write back: tags, score, a private note
                                   |  then, only if that worked
                                   v
                            Slack: the topic's channel, link, score, reason
```

`POST /zendesk/webhook` checks Zendesk's HMAC signature before reading anything, answers 202 at
once and does the work in a background task. A ticket history is decided once, keyed on its
comments and events, so a retried webhook, or the update caused by redflag's own write-back, finds
the decision already logged and does nothing. `GET /review` is the review page and `GET /health`
the health check.

## Configuration

All read from the environment:

| Variable | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | unset | With a key, Claude scores; without, the facts-only rule |
| `REDFLAG_MODEL` | `auto` | `auto`, `facts-only`, or a Claude model id |
| `REDFLAG_EFFORT` | `medium` | The model's effort level |
| `REDFLAG_LINE` | unset | Escalate at or above this score, whichever scorer runs. Unset: 4 for facts-only, 3 for Claude, both measured |
| `REDFLAG_SHADOW` | `true` | Log only: nothing written to tickets or posted |
| `REDFLAG_DATABASE` | `redflag.db` | The decision log's SQLite file |
| `REDFLAG_REVIEW_TOKEN` | unset | The review page's token, at least 16 characters. Unset, the page is a 404 |
| `REDFLAG_PUBLIC_URL` | unset | Where people reach redflag; with a review token, Slack messages link to the review page |
| `REDFLAG_ZENDESK_SUBDOMAIN`, `_EMAIL`, `_API_TOKEN` | unset | The Zendesk account and the agent redflag acts as |
| `REDFLAG_ZENDESK_WEBHOOK_SECRET` | unset | The webhook's signing secret. Unset, every webhook is refused |
| `REDFLAG_ZENDESK_SCORE_FIELD_ID` | unset | A numeric ticket field for the score |
| `REDFLAG_SLACK_WEBHOOK_URL` | unset | The default Slack incoming webhook |
| `REDFLAG_SLACK_WEBHOOK_URL_<TOPIC>` | unset | A topic's own channel, such as `..._DELIVERY` |
| `REDFLAG_DEMO`, `REDFLAG_PORT` (compose) | `true`, `8020` | Score the demo tickets at start; the host port |

## Development

```sh
cd api && pip install -e ".[dev,eval]"
ruff check . ../eval/*.py && ruff format --check . ../eval/*.py
mypy && mypy --strict ../eval/*.py
pytest                                    # 328 tests, no network and no key
python ../eval/backtest.py --chart        # reproduces the table and the chart above
python ../eval/model_run.py               # the model run's cost estimate; --yes to run it
```

The tests cover the facts against hand counts, both scorers (Claude through the real SDK over a
mock transport), the decision rule and shadow mode, the Zendesk source and write-back against
responses in the documented shapes, the signed webhook, the Slack message, the log and its
migration, the review page (sign-in, corrections, escaping), and both measurement scripts. A test
checks that the backtest reproduces `eval/results/backtest.json`, and the model run is tested with
a scripted fake client. No test calls a model.

CI runs lint and types (the eval scripts included) and the tests on Python 3.12, 3.13 and 3.14.

| Path | What it holds |
|---|---|
| `api/redflag` | Facts, scorers, decision, Zendesk, Slack, the log, the webhook and the review page |
| `api/redflag/prompts/score.md` | The system prompt; its hash is part of the prompt version in the log |
| `eval/` | The labelled tickets, the backtest and the model run, and their results |
| `docs/IMPLEMENTATION_PLAN.md` | The plan, written before the code, with notes on what changed |

Built from 27 to 29 November 2026.

## What it doesn't promise

- **The tickets are synthetic and labelled by one person.** 100 histories for one made-up shop,
  written and labelled before any scoring, but still one person's judgement. Run
  `eval/backtest.py` on your own labelled tickets before trusting a line.
- **Nothing has run against a real Zendesk or Slack.** The Zendesk client and the webhook are
  tested against responses written in the documented shapes, and the Slack message against its
  documented format, not against live accounts.
- **The facts-only scorer can't read urgency in the words.** It missed all four urgent tickets
  with few messages. Claude caught them, but on synthetic tickets where those words were written in
  on purpose; measure it on your own before trusting the line.
- **One shared token, no accounts.** The review page has no users or roles, and a failed sign-in
  only waits half a second. Put it behind HTTPS and use a long random token.
- **English.** The phrases that mark a repeated message ("as I said", "still waiting") are English.

## Licence

MIT
