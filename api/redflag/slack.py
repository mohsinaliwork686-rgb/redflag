"""The Slack message for an escalation, posted through an incoming webhook.

There is one incoming webhook per route: one for each topic's team channel, and a default. A
webhook can only post to the channel it was made for, so choosing the route chooses the channel.

The message is Block Kit: the ticket link, the score against the line, the topic and urgency, the
reason and a one-line summary, and a link to the ticket on the review page when it's on. It never
carries the customer's name, email address or phone number. Slack reaches more people than the
helpdesk does, and whoever needs those details follows the link. The subject, reason and summary are
free text that can quote the customer, so email addresses and phone numbers are taken out of them
before anything is posted.

Webhook URLs are secrets, so they never appear in an error message, and so never in the log.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import quote

import httpx

from redflag.decide import Decision
from redflag.pipeline import Incoming

TIMEOUT_SECONDS = 10.0
# Block Kit limits: https://docs.slack.dev/reference/block-kit/blocks/
HEADER_LIMIT = 150
SECTION_LIMIT = 3000
FIELD_LIMIT = 2000

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# A run of digits with the spaces, dots, dashes and brackets phone numbers are written with. Only a
# run with nine digits or more is a phone number: that leaves dates, prices and order numbers.
_PHONE = re.compile(r"\+?\d[\d\s().-]{6,}\d")
PHONE_DIGITS = 9


class SlackError(RuntimeError):
    """Slack didn't take the post."""


def scrub(text: str) -> str:
    """The text with email addresses and phone numbers replaced."""
    text = _EMAIL.sub("[email]", text)

    def phone(match: re.Match[str]) -> str:
        digits = sum(ch.isdigit() for ch in match.group())
        return "[phone]" if digits >= PHONE_DIGITS else match.group()

    return _PHONE.sub(phone, text)


def escape(text: str) -> str:
    """Slack's three control characters, as its formatting guide says to escape them."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _mrkdwn(text: str, limit: int = SECTION_LIMIT) -> dict[str, str]:
    return {"type": "mrkdwn", "text": _cut(text, limit)}


def _safe(text: str | None) -> str:
    return escape(scrub(" ".join((text or "").split())))


def message(
    incoming: Incoming, decision: Decision, review_url: str | None = None
) -> dict[str, Any]:
    assessment = decision.assessment
    ticket = incoming.ticket
    name = f"Ticket {ticket.id}"
    link = f"<{incoming.link}|{name}>" if incoming.link else name
    subject = _safe(ticket.subject)
    summary = _safe(assessment.summary)
    reason = _safe(assessment.reason)
    topic = assessment.topic or "no topic"
    lead = f"*{link}*: {subject}" + (f"\n{summary}" if summary else "")
    version = f"prompt {assessment.prompt_version} · " if assessment.prompt_version else ""
    review = ""
    if review_url:
        review = f" · <{review_url}?ticket={quote(ticket.id, safe='')}|Review or correct it>"
    return {
        "text": _cut(f"Escalated: {name}, effort {assessment.effort} of 5. {reason}", 3000),
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": _cut(f"Effort {assessment.effort} of 5 · {topic}", HEADER_LIMIT),
                },
            },
            {"type": "section", "text": _mrkdwn(lead)},
            {
                "type": "section",
                "fields": [
                    _mrkdwn(
                        f"*Effort*\n{assessment.effort} of 5, line {decision.line}", FIELD_LIMIT
                    ),
                    _mrkdwn(f"*Topic*\n{topic}", FIELD_LIMIT),
                    _mrkdwn(f"*Urgency*\n{assessment.urgency or '-'}", FIELD_LIMIT),
                    _mrkdwn(f"*Scored by*\n{escape(assessment.scorer)}", FIELD_LIMIT),
                ],
            },
            {"type": "section", "text": _mrkdwn(f"*Why*\n{reason}")},
            {
                "type": "context",
                "elements": [_mrkdwn(f"redflag · {version}{decision.mode} mode{review}")],
            },
        ],
    }


class SlackNotifier:
    """Posts escalations to the incoming webhook for their route."""

    def __init__(
        self,
        webhooks: Mapping[str, str],
        *,
        transport: httpx.BaseTransport | None = None,
        review_url: str | None = None,
    ) -> None:
        for route, url in webhooks.items():
            if not url.startswith("https://"):
                raise ValueError(f"the Slack webhook for {route!r} should be an https URL")
        self._webhooks = dict(webhooks)
        self._review_url = review_url
        self._http = httpx.Client(
            timeout=TIMEOUT_SECONDS, transport=transport or httpx.HTTPTransport(retries=2)
        )

    @property
    def routes(self) -> frozenset[str]:
        return frozenset(self._webhooks)

    def close(self) -> None:
        self._http.close()

    def notify(self, incoming: Incoming, decision: Decision) -> None:
        if not decision.escalate:
            raise SlackError("only an escalation is posted")
        url = self._webhooks.get(decision.route or "")
        if url is None:
            raise SlackError(f"no Slack webhook for route {decision.route!r}")
        try:
            response = self._http.post(url, json=message(incoming, decision, self._review_url))
        except httpx.HTTPError as error:
            raise SlackError(f"couldn't reach Slack ({type(error).__name__})") from None
        if response.status_code != 200:
            raise SlackError(f"Slack answered {response.status_code}: {response.text[:100]}")
