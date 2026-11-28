# Zendesk responses for the tests

Written by hand in the shapes Zendesk documents, not recorded from a real account: there was no
Zendesk account for the build (plan, section 9). Each file has a `_fixture` key saying which
documented endpoint it stands for. The people and businesses are made up.

| File | Stands for |
|---|---|
| `ticket.json` | `GET /api/v2/tickets/5158` ([Show Ticket](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/)) |
| `comments-1.json`, `comments-2.json` | `GET /api/v2/tickets/5158/comments`, two pages of cursor pagination ([List Comments](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_comments/), [pagination](https://developer.zendesk.com/api-reference/introduction/pagination/)) |
| `audits.json` | `GET /api/v2/tickets/5158/audits`, one page of offset pagination ([List Audits for a Ticket](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_audits/), [audit events](https://developer.zendesk.com/documentation/ticketing/reference-guides/ticket-audit-events-reference/)) |
| `users.json` | `GET /api/v2/users/show_many?ids=...` ([Show Many Users](https://developer.zendesk.com/api-reference/ticketing/users/users/)) |
| `metrics.json` | `GET /api/v2/tickets/5158/metrics` ([Show Ticket Metrics](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_metrics/)) |
| `updated.json` | the answer to `PUT /api/v2/tickets/5158` ([Update Ticket](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/)) |
| `webhook-ticket-created.json` | a `zen:event-type:ticket.created` webhook body ([ticket events](https://developer.zendesk.com/api-reference/webhooks/event-types/ticket-events/)) |

The ticket: a delivery business whose three cargo bikes are a day late. The customer emails, an
agent replies and leaves an internal note, the customer phones (a Talk `VoiceComment` with a
transcription), the ticket is solved, the customer emails again and it reopens, and it moves to
another group and agent. One of the comments is a private note redflag wrote earlier, which the
mapping must leave out.
