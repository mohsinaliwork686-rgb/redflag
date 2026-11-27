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

## How the measurements will use it

The facts-only scorer and the model both score every ticket. The escalation line is chosen by the
rule fixed in the plan before any scoring: a missed high-effort ticket costs 3, a needless
escalation costs 1, and the line is the middle of the widest run of lowest-cost values. Reported
with it: how many of the 27 high-effort tickets are caught and missed, and how many alerts per 100
tickets that means. The results will be added below, with the date they were measured.

## Where the files come from

`tickets.jsonl` and `labels.jsonl` are generated from the hand-written timelines in `source/`,
one file per topic: `cd eval/source && python3 build.py ..` rebuilds both. Edit the timelines,
not the JSON.
