"""What to do with a score: escalate, leave it, or hand it to a person.

- **Escalate** when the effort score is at or above the line. ``DEFAULT_LINE`` is a placeholder:
  Sunday's backtest measures the line on the labelled tickets, by the cost rule fixed in the plan
  (section 4a), and the measured value replaces it.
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
from redflag.model import Assessment

# Placeholder until Sunday's backtest measures the line. Not chosen from any scores.
DEFAULT_LINE = 4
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


def route_for(topic: str | None, routes: Collection[str]) -> str | None:
    if topic is not None and topic in routes:
        return topic
    return DEFAULT_ROUTE if DEFAULT_ROUTE in routes else None


def decide(
    facts: Facts,
    assessment: Assessment,
    *,
    line: int = DEFAULT_LINE,
    shadow: bool = True,
    routes: Collection[str] = (),
    already_escalated: bool = False,
) -> Decision:
    check_line(line)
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
