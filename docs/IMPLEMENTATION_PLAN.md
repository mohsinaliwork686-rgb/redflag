# redflag: implementation plan

Written on Friday 27 November 2026, before any code. Built from 27 to 29 November.

> Spot the support tickets that are about to go wrong, from their history, before the customer
> gives up.

## 1. Problem

Support tickets land in one queue and get worked roughly in order. The ones that cost a business
most come from customers who have already written three times, been passed between agents, or
reopened a ticket that was marked solved. In the queue they look ordinary, so nobody senior hears
about them until the customer is angry. Customer Effort Score surveys measure exactly this, but they
arrive after the damage is done.

Asking a language model "is this customer frustrated?" is the obvious fix and an unreliable one: it
reads the last message, not the history, it gives different answers on different runs, and nobody
measures how often it misses the tickets that matter.

redflag reads each ticket with its history, counts the facts that show effort instead of guessing
them, lets a model read the text for what the numbers miss, and escalates the high-effort ones to
the right people. Its escalation line is measured on labelled tickets before it is trusted.

## 2. What version one does not have

- **No reply drafting and no help-center changes.** It scores, tags and escalates; people reply.
- **One helpdesk, Zendesk, plus a JSON file source** for the demo and tests. Other helpdesks and
  email inboxes fit the same source interface later.
- **No user accounts.** One shared token for the review page; the helpdesk keeps its own permissions.
- **No live hosted demo.** `docker compose up` runs it on the demo tickets.

## 3. What it does

```
  new or updated ticket (Zendesk webhook, or the demo file)
        |
        v
  history: messages, channels, assignments, reopens, timestamps
        |
        v
  facts, counted: customer replies, reopens, agents and groups it passed through,
                  channel switches, hours since first contact, hours waiting on us
        |
        v
  the model reads the messages: topic, urgency, an effort score from 1 to 5,
  and a one-line reason that names the facts and quotes behind it
        |
        v
  decision: escalate when the effort score is at or above the measured line
        |                                   |
        v                                   v
  write back to the ticket:          post to the right Slack channel:
  tags, effort score, reason         link, score, reason, a short summary
        |
        v
  log: every decision, with the model, prompt version and facts it saw;
       people can correct a score or topic, and the corrections are kept
```

- **Facts are counted, not guessed.** Zendesk's ticket metrics give reopens, replies and how many
  agents and groups a ticket went through; the rest comes from the comments and their channels.
- **The model adds what the numbers miss**, such as "we can't take payments and it's Saturday
  lunch". It returns structured output (topic, urgency, score, reason), never free text that has to
  be parsed.
- **When it can't tell, it says so.** Missing history or a model error leaves the ticket untouched
  and marked "needs a human"; a failed call is retried and never half-written.
- **Shadow mode** logs decisions without posting to Slack, for the first days on live tickets.
- **Without an API key** a facts-only scorer runs instead, so the demo, the tests and the
  measurement baseline need no key.

## 4. Decisions made on Friday

### 4a. The escalation line is measured, not picked

A labelled set of ticket histories, written before any scoring code, is scored by the facts-only
scorer and by the model. The line is chosen by a rule fixed now: a missed high-effort ticket costs
3 (that is the failure this exists to prevent), a needless escalation costs 1 (it wears out the
people who get the alerts), and the line is the middle of the widest run of lowest-cost values.
Reported with it: how many high-effort tickets are caught and missed, and how many alerts per 100
tickets that means.

*Settled on Sunday 29 November, before the first scoring run:* a tie (two equally wide lowest-cost
runs, or a run with two middles) goes to the lower line, because a miss is the costlier mistake; a
labelled ticket the scorer hands to a person counts as not escalated; the two tickets with no
history are left out of the cost and reported on their own. *Measured the same day:* the
facts-only scorer's line is **4**, lowest on its own at cost 13, so no tie-break was needed. It
catches 23 of 27 high-effort tickets with 1 needless escalation, 24 alerts per 100 tickets. Its
four misses are the four urgent tickets with few messages. Each scorer now has its own default
line; the model's stays at 4 as a marked placeholder until it is measured. *Measured on 29
November with the user's key ($0.12):* the model's line is **3** (cost 0.33 a run over three
medium runs), catching all 27 with one needless escalation in one run, and 97 of 98 tickets had
the same decision in all three runs. `MODEL_LINE` is now 3.

### 4b. Consistency is measured too

The same tickets are scored three times by the model. The share that gets the same escalation
decision every time goes in the README, along with the settings that make it repeatable: a fixed
model version, structured output, and the prompt version stored with every score.

*(29 November: not measured yet. It needs a paid API key. `eval/model_run.py` is written and
tested against a scripted client: three passes at medium, one at low, an estimate of about $0.29
printed first, and no call without `--yes`. The README has a marked place for the numbers.)*

### 4c. Model

Claude Haiku 5.5 (`claude-haiku-5-5`): this is short classification run on every ticket update, so
cost and speed matter more than depth. The model is configuration, not code, and the measurement
script compares models for anyone with a key.

### 4d. Corrections

A small review page lists recent decisions with their facts and reason; a person can change the
score or topic, and the change is logged next to the original. Slack messages link to it.

## 5. Data model (SQLite)

| Table | What it holds |
|---|---|
| `decisions` | ticket id, when, source, facts (JSON), topic, urgency, score, reason, escalated, model, prompt version, mode (live or shadow) |
| `corrections` | decision id, who, old and new score or topic, note, when |

## 6. The demo tickets

Support tickets for Quillbrook Cycles, the made-up bike shop from grounded: orders, deliveries,
repairs, warranty claims and the online shop. About 100 ticket histories, from one-message
questions to tickets that bounced between three agents and were reopened twice. Each is labelled
with its topic, urgency and whether it is high effort, before any scoring code runs.

## 7. Test plan

| Area | Must work | Must not happen |
|---|---|---|
| Facts | counts from a Zendesk-shaped history and from the demo file agree with hand counts | a fact that can't be traced to the history |
| Scoring | structured output parsed; the facts-only scorer works without a key | a model error that writes a half decision |
| Decision | escalates at the line, shadow mode never posts | an escalation in shadow mode |
| Zendesk | reads tickets, comments and metrics; writes tags and a private note (recorded responses) | a public reply to the customer |
| Webhook | a signed Zendesk webhook is accepted; a bad signature is rejected | acting on an unsigned request |
| Slack | the right channel per topic, with the link and reason | the customer's private details beyond what the ticket shows |
| Log | every decision and correction stored and listed | a correction that overwrites the original |
| Measurement | the backtest and consistency scripts reproduce the README numbers | thresholds chosen after seeing the results |

## 8. Build order

- **Friday:** this plan; the repo and CI; the labelled demo tickets; the facts extractor and the
  facts-only scorer, with tests.
- **Saturday:** the model scorer with structured output and a fake for tests; the decision rule and
  shadow mode; the Zendesk source and write-back against recorded responses; the signed webhook; the
  Slack message; the decision log.
- **Sunday:** the backtest and the escalation line; the consistency check; the review page;
  `docker compose up`; the README with the measurements; publish.

*Sunday 29 November, as built:* the backtest (`eval/backtest.py`) and its chart; the model run,
written and tested but not run; a line per scorer; the subject and the tokens each decision used,
added to the log with a migration for an older file and the no-rewrite trigger rebuilt to cover
them; the review page, server-rendered with Jinja2 and plain CSS, off (404) without a token, with
a bearer header or a sign-in cookie, and a form token on corrections; Slack messages link to it
when `REDFLAG_PUBLIC_URL` is set; and `docker compose up`, one service that scores the demo tickets
in shadow mode into a volume before it starts and prints the review address and a made-up token.
Checked end to end in Docker without a key. With a key it sends the same request the tests check,
but no paid call was made.

## 9. Risks

| Risk | What I'll do |
|---|---|
| Three days is tight | The non-goals above; the review page is the first thing to shrink |
| No Zendesk account for the build | Recorded API responses in tests; a live run on a free trial is optional and labelled as such |
| Model measurement needs a paid key | The facts-only baseline runs without one; the model run costs cents on Haiku and is optional |
| Labels written by one person | Say so in the README; the scripts let anyone re-run on their own tickets |
