"""One ticket through redflag: count the facts, score, decide, write back, notify, log.

The webhook and ``redflag run`` both go through ``Pipeline.handle``. It is idempotent: a ticket
history is decided once. The key is the ticket id and a fingerprint of the comments and events in
the history (``history_key``), not the moment it was read, so the same update delivered twice, or
redflag's own write-back coming round as another webhook, finds the decision already logged and
does nothing.

The order matters:

1. The decision is logged before anything is done about it. The log's unique key is the claim, so
   two copies of one update racing each other can't both post.
2. The write-back to the ticket goes first, then Slack. If the write-back fails, nothing is
   posted, so Slack never announces an escalation the ticket doesn't show. Either failure is kept
   on the decision in the log.
3. In shadow mode, or when a person has to look, neither happens; the decision is only logged.
"""

from __future__ import annotations

import hashlib
import logging
import threading
from collections.abc import Callable, Collection
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Protocol

from redflag.decide import ESCALATED_TAG, Decision, check_line, decide, default_line
from redflag.facts import Facts, extract_facts
from redflag.log import DecisionLog, LoggedDecision
from redflag.model import Assessment, Scorer
from redflag.ticket import Ticket

logger = logging.getLogger(__name__)

LOCKS = 64


@dataclass(frozen=True)
class Incoming:
    """A ticket as a source read it, with what's needed to write back to it.

    ``tags`` are the ticket's current tags, so redflag can tell what it wrote last time.
    ``updated_stamp`` is the helpdesk's last-updated time, so a write-back can refuse to land on
    a ticket that changed after it was read.
    """

    ticket: Ticket
    source: str
    link: str | None = None
    tags: tuple[str, ...] = ()
    updated_stamp: str | None = None


class Writer(Protocol):
    def write_back(self, incoming: Incoming, decision: Decision) -> bool:
        """Write the decision to the ticket. False when the ticket already shows it."""
        ...


class Notifier(Protocol):
    @property
    def routes(self) -> Collection[str]: ...

    def notify(self, incoming: Incoming, decision: Decision) -> None: ...


@dataclass(frozen=True)
class Outcome:
    logged: LoggedDecision
    # True when this history had been decided before, and nothing new was done.
    duplicate: bool = False


def history_key(ticket: Ticket) -> str:
    """A fingerprint of what has happened on the ticket: its comments and events, by id and time.

    The moment it was read isn't part of it, so the same history read twice gives the same key.
    """
    items = sorted(
        [f"c{c.id}@{c.at.astimezone(UTC).isoformat()}" for c in ticket.comments]
        + [f"e{e.id}@{e.at.astimezone(UTC).isoformat()}" for e in ticket.events]
    )
    return hashlib.sha256("\n".join(items).encode("utf-8")).hexdigest()[:32]


class Pipeline:
    def __init__(
        self,
        scorer: Scorer,
        log: DecisionLog,
        *,
        line: int | None = None,
        shadow: bool = True,
        writer: Writer | None = None,
        notifier: Notifier | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.scorer = scorer
        self.log = log
        # Unset, the scorer's own measured line (or the model's placeholder): see redflag.decide.
        self.line = check_line(default_line(scorer.name) if line is None else line)
        self.shadow = shadow
        self._writer = writer
        self._notifier = notifier
        self._now = now
        self._locks = [threading.Lock() for _ in range(LOCKS)]

    def _lock_for(self, ticket_id: str) -> threading.Lock:
        # One ticket at a time, so a second copy of an update waits and then finds the first's
        # decision instead of paying for another model call. A fixed set of locks, shared by
        # tickets whose ids hash alike, so memory doesn't grow with every ticket seen.
        return self._locks[hash(ticket_id) % LOCKS]

    def handle(self, incoming: Incoming) -> Outcome:
        ticket = incoming.ticket
        with self._lock_for(ticket.id):
            history = history_key(ticket)
            earlier = self.log.find(ticket.id, history)
            if earlier is not None:
                logger.info("ticket %s: this history was decided already", ticket.id)
                return Outcome(earlier, duplicate=True)

            facts = extract_facts(ticket)
            decision = decide(
                facts,
                self._assess(ticket, facts),
                line=self.line,
                shadow=self.shadow,
                routes=self._notifier.routes if self._notifier else (),
                already_escalated=ESCALATED_TAG in incoming.tags,
            )
            logged = self.log.record(
                decision,
                ticket_id=ticket.id,
                source=incoming.source,
                history=history,
                facts=facts,
                at=self._now(),
                subject=ticket.subject,
            )
            if logged is None:  # another process decided it between the check and now
                found = self.log.find(ticket.id, history)
                assert found is not None
                return Outcome(found, duplicate=True)

            written, posted, error = self._act(incoming, decision)
            if written or posted or error:
                logged = self.log.mark(logged.id, written=written, posted=posted, error=error)
            logger.info(
                "ticket %s: %s, effort %s (%s, %s mode)%s",
                ticket.id,
                decision.verdict.replace("_", " "),
                decision.assessment.effort if decision.assessment.effort else "-",
                decision.assessment.scorer,
                decision.mode,
                f": {error}" if error else "",
            )
            return Outcome(logged)

    def _assess(self, ticket: Ticket, facts: Facts) -> Assessment:
        try:
            return self.scorer.assess(ticket, facts)
        except Exception as error:  # a scorer that breaks still leaves a decision: a person looks
            logger.exception("scoring ticket %s failed", ticket.id)
            reason = f"needs a human: the scorer failed ({type(error).__name__})"
            failed = Assessment(None, reason, self.scorer.name, self.scorer.prompt_version)
            return replace(failed, error=str(error) or type(error).__name__)

    def _act(self, incoming: Incoming, decision: Decision) -> tuple[bool, bool, str | None]:
        written = posted = False
        if decision.write and self._writer is not None:
            try:
                written = self._writer.write_back(incoming, decision)
            except Exception as error:
                logger.exception("writing back to ticket %s failed", incoming.ticket.id)
                return False, False, f"write-back failed, so nothing was posted: {error}"
        if decision.post and self._notifier is not None:
            if decision.route is None:
                return written, False, "no Slack webhook for this topic and no default"
            try:
                self._notifier.notify(incoming, decision)
                posted = True
            except Exception as error:
                logger.exception("posting ticket %s to Slack failed", incoming.ticket.id)
                return written, False, f"Slack post failed: {error}"
        return written, posted, None
