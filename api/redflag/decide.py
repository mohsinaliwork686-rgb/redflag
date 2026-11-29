"""What to do with a score: escalate, leave it, or hand it to a person.

- **Escalate** when the effort score is at or above the line. Each scorer has its own default,
  because a line measured on one scorer's scores says nothing about another's. Both are chosen on
  the labelled demo tickets by the cost rule fixed in the plan (section 4a), and ``REDFLAG_LINE``
  overrides both:

  - ``FACTS_ONLY_LINE``, 4, measured by ``eval/backtest.py`` on 29 November: it catches 23 of the
    27 high-effort tickets with 1 needless escalation (``eval/results/backtest.json``).
  - ``MODEL_LINE``, 4, **a placeholder, not a measurement**. ``eval/model_run.py`` measures it,
    but it needs an API key and hasn't run yet; until ``eval/results/model.json`` exists and this
    is updated from it, the Claude line is a guess.
- **Needs a human** when there is no score: the scorer couldn't tell, the model call failed, or
  the customer hasn't written at all. Nothing is written to the ticket or posted to Slack; the
  decision is only logged, so a person reads the ticket without redflag's guess in the way.
- **Shadow mode** logs every decision and does nothing else: no write-back, no Slack. It is for the
  first days on live tickets, and it is the default.

The topic picks the Slack route through a mapping: a topic with its own webhook gets it, anything
else goes to the default route if there is one. A ticket already tagged as escalated isn't posted
again; the people looking after it already have it.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, replace
from typing import Literal

from redflag.facts import Facts
from redflag.model import FACTS_ONLY, Assessment

# Measured: eval/backtest.py, 29 November 2026, eval/results/backtest.json.
FACTS_ONLY_LINE = 4
# PLACEHOLDER until eval/model_run.py has run with a key: the same as the facts-only line, not
# measured on any model scores.
MODEL_LINE = 4
DEFAULT_ROUTE = "default"

TAG_PREFIX = "redflag_"
ESCALATED_TAG = "redflag_escalated"

Mode = Literal["live", "shadow"]
Verdict = Literal["escalate", "below_line", "needs_human"]


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    assessment: Assessment
    line: int
    mode: Mode
    # Where an escalation is posted: a topic with its own Slack webhook, the default route, or
    # None when no webhook is configured for it.
    route: str | None
    # Write redflag's tags, the score and a private note back to the ticket.
    write: bool
    # Post to Slack.
    post: bool

    @property
    def escalate(self) -> bool:
        return self.verdict == "escalate"

    @property
    def needs_human(self) -> bool:
        return self.verdict == "needs_human"


def check_line(line: int) -> int:
    if not 1 <= line <= 5:
        raise ValueError(f"the escalation line is an effort score from 1 to 5, not {line}")
    return line


def default_line(scorer: str) -> int:
    """The line for a scorer, by its name: the facts-only rule's own, or the model line."""
    return FACTS_ONLY_LINE if scorer == FACTS_ONLY else MODEL_LINE


def route_for(topic: str | None, routes: Collection[str]) -> str | None:
    if topic is not None and topic in routes:
        return topic
    return DEFAULT_ROUTE if DEFAULT_ROUTE in routes else None


def decide(
    facts: Facts,
    assessment: Assessment,
    *,
    line: int | None = None,
    shadow: bool = True,
    routes: Collection[str] = (),
    already_escalated: bool = False,
) -> Decision:
    """Decide at ``line``, or at the default line for the scorer that made the assessment."""
    line = check_line(default_line(assessment.scorer) if line is None else line)
    mode: Mode = "shadow" if shadow else "live"
    if facts.customer_messages == 0 and not assessment.needs_human:
        # Whatever a scorer made of it, there is nothing from the customer to judge.
        reason = "needs a human: no messages from the customer in the history"
        assessment = replace(assessment, effort=None, reason=reason)
    if assessment.effort is None:
        return Decision("needs_human", assessment, line, mode, None, write=False, post=False)
    live = not shadow
    route = route_for(assessment.topic, routes)
    if assessment.effort >= line:
        post = live and not already_escalated
        return Decision("escalate", assessment, line, mode, route, write=live, post=post)
    return Decision("below_line", assessment, line, mode, route, write=live, post=False)


def tags_for(decision: Decision) -> tuple[str, ...]:
    """The tags redflag puts on a ticket for a decision. Every one starts with ``TAG_PREFIX``."""
    assessment = decision.assessment
    if assessment.effort is None:
        return ()
    tags = [f"{TAG_PREFIX}effort_{assessment.effort}"]
    if assessment.topic:
        tags.append(f"{TAG_PREFIX}topic_{assessment.topic}")
    if assessment.urgency:
        tags.append(f"{TAG_PREFIX}urgency_{assessment.urgency}")
    if decision.escalate:
        tags.append(ESCALATED_TAG)
    return tuple(tags)


def merged_tags(current: Collection[str], decision: Decision) -> tuple[str, ...]:
    """The ticket's own tags kept as they are, and redflag's replaced with this decision's."""
    kept = [tag for tag in current if not tag.startswith(TAG_PREFIX)]
    return (*kept, *tags_for(decision))
