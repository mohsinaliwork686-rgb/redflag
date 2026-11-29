"""Scoring a ticket: the model reads its messages beside the counted facts, and says what it sees.

Three scorers share one interface, ``assess(ticket, facts) -> Assessment``:

- ``ClaudeScorer``: Claude Haiku 5.5 with structured output. The answer is held to the ``Answer``
  schema by the API (``output_config.format``, through the SDK's ``messages.parse``), so nothing is
  parsed out of free text. The system prompt is ``prompts/score.md``, and ``PROMPT_VERSION`` goes
  into the log with every score so a score can be traced to the prompt that produced it.
- ``FactsOnlyScorer``: no model, no key. The baseline rule in ``redflag.score``, so the demo, the
  tests and the measurement baseline all run without an API key.
- ``FakeScorer``: for tests. Plays back scripted answers.

A scorer never returns half an answer. Anything it can't do (no customer messages to read, an API
error after the SDK's retries, a refusal, an answer cut off at the token limit) comes back as
"needs a human": no score, and a reason saying why.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from importlib.resources import files
from typing import Any, Literal, Protocol, get_args

import anthropic
import pydantic
from pydantic import BaseModel, ConfigDict, Field

from redflag.facts import Facts
from redflag.score import score
from redflag.ticket import Comment, Event, Ticket

# The demo shop's teams. The prompt describes each one; change both together.
Topic = Literal["orders", "delivery", "repairs", "warranty", "returns", "account"]
Urgency = Literal["low", "normal", "high"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]
TOPICS: tuple[str, ...] = get_args(Topic)
URGENCIES: tuple[str, ...] = get_args(Urgency)

# Short classification run on every ticket update, so cost and speed matter more than depth (plan,
# section 4c). Configuration, not code: REDFLAG_MODEL picks another.
DEFAULT_MODEL = "claude-haiku-5-5"
# Haiku 5.5 thinks adaptively by default; effort is the lever. Medium is the model's own default,
# set explicitly so a change in that default can't change the scores. Sunday's measurement can try
# low against it.
DEFAULT_EFFORT: Effort = "medium"
# Room for adaptive thinking and a short answer. Running out gives "needs a human", never half a
# score.
MAX_TOKENS = 4096
TIMEOUT_SECONDS = 60.0
FACTS_ONLY = "facts-only"

# Bump when the way a ticket is written into the request changes. The prompt and the schema are
# hashed in, so editing either changes the version without anyone having to remember to.
PROMPT_REVISION = 1
SYSTEM_PROMPT = files("redflag").joinpath("prompts/score.md").read_text(encoding="utf-8")

logger = logging.getLogger(__name__)


class Answer(BaseModel):
    """The model's answer. The API holds the response to this schema, field for field.

    The reason comes before the score so the score is written after what it rests on.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    summary: str = Field(
        description="One short sentence on what the ticket is about, without names or contact "
        "details."
    )
    topic: Topic = Field(description="The team that should own the ticket.")
    urgency: Urgency = Field(description="How soon the business has to act.")
    reason: str = Field(
        description="One line naming the facts, or quoting the customer's words, behind the score."
    )
    effort: Literal[1, 2, 3, 4, 5] | None = Field(
        description="Customer effort from 1 to 5, or null when you can't tell and a person should "
        "read the ticket."
    )


def _prompt_version() -> str:
    schema = json.dumps(anthropic.transform_schema(Answer.model_json_schema()), sort_keys=True)
    digest = hashlib.sha256((SYSTEM_PROMPT + schema).encode("utf-8")).hexdigest()
    return f"score-{PROMPT_REVISION}-{digest[:8]}"


PROMPT_VERSION = _prompt_version()


@dataclass(frozen=True)
class Assessment:
    """What a scorer made of one ticket. ``effort`` is None when a person has to look."""

    effort: int | None
    reason: str
    scorer: str
    prompt_version: str | None = None
    topic: str | None = None
    urgency: str | None = None
    summary: str | None = None
    # Why the scorer couldn't score, for the log, when it couldn't.
    error: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None

    @property
    def needs_human(self) -> bool:
        return self.effort is None


class Scorer(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def prompt_version(self) -> str | None: ...

    def assess(self, ticket: Ticket, facts: Facts) -> Assessment: ...


def needs_human(scorer: Scorer, why: str, error: str | None = None) -> Assessment:
    return Assessment(
        None, f"needs a human: {why}", scorer.name, scorer.prompt_version, error=error
    )


def one_line(text: str) -> str:
    return " ".join(text.split())


def from_answer(
    scorer: Scorer,
    answer: Answer,
    *,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
) -> Assessment:
    reason = one_line(answer.reason)
    if answer.effort is None and not reason.startswith("needs a human"):
        reason = f"needs a human: {reason}"
    return Assessment(
        effort=answer.effort,
        reason=reason,
        scorer=scorer.name,
        prompt_version=scorer.prompt_version,
        topic=answer.topic,
        urgency=answer.urgency,
        summary=one_line(answer.summary),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )


# ----------------------------------------------------------------------------- the request

FACT_LABELS = (
    ("customer_messages", "messages from the customer"),
    ("agent_replies", "public replies from agents"),
    ("reopens", "times reopened after being solved"),
    ("assignees", "agents it was assigned to"),
    ("groups", "groups it was assigned to"),
    ("channel_switches", "times the customer switched channel"),
    ("repeats", "customer messages that repeat an earlier one"),
    ("hours_since_first_contact", "hours since the customer's first message"),
    ("hours_waiting", "hours the customer has been waiting for a reply"),
)
_TICKET_TAG = re.compile(r"<(/?)ticket>", re.IGNORECASE)


def _when(moment: datetime) -> str:
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _text(text: str) -> str:
    # The ticket block is delimited by tags; a message can't close it early.
    return _TICKET_TAG.sub(r"<\1 ticket>", text.strip())


def _fact_line(name: str, label: str, facts: Facts) -> str:
    value = getattr(facts, name)
    if value is None:
        return f"- {label}: none, the customer hasn't written"
    shown = f"{value:.1f}" if isinstance(value, float) else str(value)
    ids = facts.evidence.get(name, ())
    source = f" (from {', '.join(f'[{i}]' for i in ids)})" if ids else ""
    return f"- {label}: {shown}{source}"


def _comment(comment: Comment) -> str:
    note = ", internal note the customer can't see" if not comment.public else ""
    who = f"{comment.role} {comment.author}, by {comment.channel}"
    return f"[{comment.id}] {_when(comment.at)}, {who}{note}:\n{_text(comment.body)}"


def _event(event: Event) -> str:
    when = f"[{event.id}] {_when(event.at)}"
    if event.field == "status":
        return f"{when}, status set to {event.value}"
    if event.value is None:
        return f"{when}, {event.field} cleared"
    return f"{when}, {event.field} set to {event.value}"


def _order(item: Comment | Event) -> tuple[datetime, int]:
    # Ids increase with time in Zendesk and in the demo file, so they settle ties.
    return item.at, int(item.id) if item.id.isdigit() else 0


def render(ticket: Ticket, facts: Facts) -> str:
    """The ticket as the model reads it: subject, counted facts, then the history, oldest first."""
    items: list[Comment | Event] = [*ticket.comments, *ticket.events]
    history = sorted(items, key=_order)
    lines = [
        "<ticket>",
        f"Ticket {ticket.id}: {_text(ticket.subject)}",
        f"Opened {_when(ticket.created_at)}; read at {_when(ticket.as_of)}.",
        "",
        "Facts counted from the history (ids in brackets):",
        *(_fact_line(name, label, facts) for name, label in FACT_LABELS),
        "",
        "History, oldest first:",
    ]
    for item in history:
        lines += ["", _comment(item) if isinstance(item, Comment) else _event(item)]
    if not history:
        lines.append("(nothing yet)")
    lines.append("</ticket>")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- Claude


class ClaudeScorer:
    """Claude with structured output, through ``client.messages.parse``.

    ``parse`` turns ``Answer`` into a JSON schema, sends it as ``output_config.format`` alongside
    the effort level, and validates the reply against it. No ``temperature``: Haiku 5.5 rejects a
    non-default one, and repeatability comes from the fixed model, the schema and the versioned
    prompt instead. No server-side ``fallbacks`` either, which Haiku 5.5 doesn't have; a refusal
    is a ticket a person reads.
    """

    def __init__(
        self,
        model: str = DEFAULT_MODEL,
        *,
        effort: Effort = DEFAULT_EFFORT,
        max_tokens: int = MAX_TOKENS,
        client: Any = None,
    ) -> None:
        self._model = model
        self._effort = effort
        self._max_tokens = max_tokens
        self._client = client

    @property
    def name(self) -> str:
        return self._model

    @property
    def prompt_version(self) -> str:
        return PROMPT_VERSION

    def _get_client(self) -> Any:
        if self._client is None:
            # The SDK retries connection errors, 429s and 5xx twice before giving up.
            self._client = anthropic.Anthropic(timeout=TIMEOUT_SECONDS)
        return self._client

    def request(self, ticket: Ticket, facts: Facts) -> dict[str, Any]:
        """The request, kept separate so tests can check it without a network call."""
        return {
            "model": self._model,
            "max_tokens": self._max_tokens,
            "system": SYSTEM_PROMPT,
            "output_config": {"effort": self._effort},
            "output_format": Answer,
            "messages": [{"role": "user", "content": render(ticket, facts)}],
        }

    def assess(self, ticket: Ticket, facts: Facts) -> Assessment:
        if facts.customer_messages == 0:
            return needs_human(self, "no messages from the customer in the history")
        try:
            response = self._get_client().messages.parse(**self.request(ticket, facts))
        except anthropic.APIError as error:
            logger.warning("scoring ticket %s failed: %s", ticket.id, error)
            return needs_human(self, f"the model call failed ({type(error).__name__})", str(error))
        except pydantic.ValidationError as error:
            return needs_human(self, "the model's answer didn't fit the schema", str(error))
        return self.read(response)

    def read(self, response: Any) -> Assessment:
        """An ``Assessment`` from a parsed response, checking how it stopped before reading it.

        The tokens are kept even when the answer can't be used: a refusal or an answer cut off at
        the token limit was still paid for.
        """
        usage = getattr(response, "usage", None)
        input_tokens: int | None = getattr(usage, "input_tokens", None)
        output_tokens: int | None = getattr(usage, "output_tokens", None)

        def paid(assessment: Assessment) -> Assessment:
            return replace(assessment, input_tokens=input_tokens, output_tokens=output_tokens)

        stop = response.stop_reason
        if stop == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) or "no category"
            return paid(needs_human(self, f"the model declined to score it ({category})", stop))
        if stop != "end_turn":
            return paid(needs_human(self, f"the model stopped early ({stop})", stop))
        answer = response.parsed_output
        if not isinstance(answer, Answer):
            why = "the model gave no structured answer"
            return paid(needs_human(self, why, "no parsed output"))
        return paid(from_answer(self, answer))


# ----------------------------------------------------------------------------- no model


class FactsOnlyScorer:
    """The baseline rule from ``redflag.score``: no topic, urgency or summary, just the facts."""

    @property
    def name(self) -> str:
        return FACTS_ONLY

    @property
    def prompt_version(self) -> None:
        return None

    def assess(self, ticket: Ticket, facts: Facts) -> Assessment:
        result = score(facts)
        return Assessment(result.effort, result.reason, self.name)


class FakeScorer:
    """Plays back scripted answers, one per call, as if the model had returned them. Tests only.

    An exception in the script is raised instead, to stand in for a scorer that fails.
    """

    def __init__(self, *script: Answer | Exception) -> None:
        self._script = list(script)
        self.calls: list[str] = []

    @property
    def name(self) -> str:
        return "fake"

    @property
    def prompt_version(self) -> str:
        return "fake-1"

    def assess(self, ticket: Ticket, facts: Facts) -> Assessment:
        self.calls.append(ticket.id)
        if not self._script:
            raise AssertionError(f"FakeScorer has no answer left for ticket {ticket.id}")
        item = self._script.pop(0)
        if isinstance(item, Exception):
            raise item
        return from_answer(self, item)


def has_key() -> bool:
    return any(os.environ.get(name) for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"))


def get_scorer(name: str = "auto", *, effort: Effort = DEFAULT_EFFORT) -> Scorer:
    """``auto`` picks Claude when an API key is set and the facts-only rule otherwise."""
    if name == "auto":
        name = DEFAULT_MODEL if has_key() else FACTS_ONLY
    if name == FACTS_ONLY:
        return FactsOnlyScorer()
    return ClaudeScorer(name, effort=effort)
