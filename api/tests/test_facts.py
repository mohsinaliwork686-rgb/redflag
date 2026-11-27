"""The extractor on small hand-written histories, with every expected value counted by hand."""

from __future__ import annotations

import dataclasses
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from redflag.facts import Facts, extract_facts
from redflag.jsonfile import read_tickets
from redflag.ticket import Channel, Comment, Event, Status, Ticket, TicketError

T0 = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
CUSTOMER = "Ada Quill"


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


def customer(id: str, hours: float, body: str = "Hello?", channel: Channel = "email") -> Comment:
    return Comment(id, at(hours), CUSTOMER, "customer", channel, body)


def agent(
    id: str,
    hours: float,
    body: str = "Hi Ada, it's on its way.",
    channel: Channel = "email",
    *,
    public: bool = True,
    author: str = "Megan Hart",
) -> Comment:
    return Comment(id, at(hours), author, "agent", channel, body, public)


def status(id: str, hours: float, value: Status) -> Event:
    return Event(id, at(hours), "status", value)


def assign(id: str, hours: float, who: str | None) -> Event:
    return Event(id, at(hours), "assignee", who)


def group(id: str, hours: float, name: str) -> Event:
    return Event(id, at(hours), "group", name)


def ticket(*items: Comment | Event, as_of: float) -> Ticket:
    return Ticket(
        id="4101",
        subject="Where is my order?",
        created_at=T0,
        as_of=at(as_of),
        comments=tuple(i for i in items if isinstance(i, Comment)),
        events=tuple(i for i in items if isinstance(i, Event)),
    )


def test_one_question_and_one_answer() -> None:
    facts = extract_facts(
        ticket(
            status("e1", 0, "new"),
            customer("c2", 0, "Where is order QC-31244?"),
            group("e3", 1, "Online orders"),
            assign("e4", 1, "Jess Okoro"),
            agent("c5", 1.5, author="Jess Okoro"),
            status("e6", 1.5, "solved"),
            as_of=2,
        )
    )

    assert facts.as_dict() == {
        "customer_messages": 1,
        "agent_replies": 1,
        "reopens": 0,
        "assignees": 1,
        "groups": 1,
        "channel_switches": 0,
        "hours_since_first_contact": 2.0,
        "hours_waiting": 0.0,
        "repeats": 0,
    }
    assert facts.evidence == {
        "customer_messages": ("c2",),
        "agent_replies": ("c5",),
        "reopens": (),
        "assignees": ("e4",),
        "groups": ("e3",),
        "channel_switches": (),
        "hours_since_first_contact": ("c2",),
        "hours_waiting": (),
        "repeats": (),
    }


def test_an_empty_history_has_nothing_to_count() -> None:
    facts = extract_facts(ticket(as_of=1))

    assert facts.as_dict() == {
        "customer_messages": 0,
        "agent_replies": 0,
        "reopens": 0,
        "assignees": 0,
        "groups": 0,
        "channel_switches": 0,
        "hours_since_first_contact": None,
        "hours_waiting": 0.0,
        "repeats": 0,
    }
    assert all(ids == () for ids in facts.evidence.values())


def test_events_without_any_comments() -> None:
    facts = extract_facts(
        ticket(
            status("e1", 0, "new"),
            group("e2", 0, "Warranty"),
            assign("e3", 0, "Callum Reid"),
            as_of=1,
        )
    )

    assert (facts.customer_messages, facts.assignees, facts.groups) == (0, 1, 1)
    assert facts.hours_since_first_contact is None
    assert facts.hours_waiting == 0.0


def test_internal_notes_are_not_replies_but_phone_notes_are() -> None:
    facts = extract_facts(
        ticket(
            customer("c1", 0, channel="phone"),
            agent("c2", 0.1, "Told her it ships today.", "phone"),
            agent("c3", 0.2, "Jess, can you check stock?", "web", public=False),
            agent("c4", 1, author="Jess Okoro"),
            as_of=2,
        )
    )

    assert facts.agent_replies == 2
    assert facts.evidence["agent_replies"] == ("c2", "c4")


class TestReopens:
    def test_only_leaving_solved_or_closed_is_a_reopen(self) -> None:
        facts = extract_facts(
            ticket(
                status("e1", 0, "new"),
                status("e2", 1, "open"),
                status("e3", 2, "solved"),
                status("e4", 3, "open"),  # reopen
                status("e5", 4, "pending"),
                status("e6", 5, "open"),  # back from pending: not a reopen
                status("e7", 6, "solved"),
                status("e8", 6.5, "solved"),  # the same status again: not a change
                status("e9", 7, "hold"),  # reopen
                status("e10", 8, "closed"),
                as_of=9,
            )
        )

        assert facts.reopens == 2
        assert facts.evidence["reopens"] == ("e4", "e9")

    def test_a_ticket_created_solved_can_be_reopened(self) -> None:
        # A phone call logged and solved in one go, then the customer comes back.
        facts = extract_facts(ticket(status("e1", 0, "solved"), status("e2", 5, "open"), as_of=6))

        assert facts.reopens == 1

    def test_leaving_closed_counts(self) -> None:
        facts = extract_facts(ticket(status("e1", 0, "closed"), status("e2", 5, "new"), as_of=6))

        assert facts.reopens == 1

    def test_no_status_events_means_no_reopens(self) -> None:
        assert extract_facts(ticket(customer("c1", 0), as_of=1)).reopens == 0


class TestAssigneesAndGroups:
    def test_the_same_agent_reassigned_counts_once(self) -> None:
        facts = extract_facts(
            ticket(
                assign("e1", 0, "Megan Hart"),
                assign("e2", 1, "Tom Bell"),
                assign("e3", 2, "Megan Hart"),
                assign("e4", 3, None),  # unassigned
                assign("e5", 4, "Tom Bell"),
                assign("e6", 5, "Megan Hart"),
                as_of=6,
            )
        )

        assert facts.assignees == 2
        assert facts.evidence["assignees"] == ("e1", "e2")

    def test_groups_are_counted_the_same_way(self) -> None:
        facts = extract_facts(
            ticket(
                group("e1", 0, "Front desk"),
                group("e2", 1, "Workshop"),
                group("e3", 2, "Front desk"),
                group("e4", 3, "Returns"),
                as_of=4,
            )
        )

        assert facts.groups == 3
        assert facts.evidence["groups"] == ("e1", "e2", "e4")

    def test_never_assigned(self) -> None:
        facts = extract_facts(ticket(customer("c1", 0), as_of=1))

        assert (facts.assignees, facts.groups) == (0, 0)


def test_channel_switches_count_only_the_customers_channels() -> None:
    facts = extract_facts(
        ticket(
            customer("c1", 0, channel="email"),
            customer("c2", 1, channel="email"),
            agent("c3", 1.5, channel="chat"),  # an agent's channel is never a switch
            customer("c4", 2, channel="chat"),
            customer("c5", 3, channel="phone"),
            customer("c6", 4, channel="phone"),
            customer("c7", 5, channel="email"),
            as_of=6,
        )
    )

    assert facts.channel_switches == 3
    assert facts.evidence["channel_switches"] == ("c4", "c5", "c7")


def test_first_contact_is_the_customers_first_message_not_the_first_comment() -> None:
    # The workshop wrote first, asking before fitting a part; the customer replied two hours later.
    facts = extract_facts(ticket(agent("c1", 0), customer("c2", 2), as_of=10))

    assert facts.hours_since_first_contact == 8.0
    assert facts.evidence["hours_since_first_contact"] == ("c2",)


class TestWaiting:
    def test_measured_from_the_first_unanswered_message_not_the_latest(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0),
                agent("c2", 1),
                customer("c3", 3),
                customer("c4", 5),  # chasing doesn't restart the clock
                as_of=9,
            )
        )

        assert facts.hours_waiting == 6.0
        assert facts.evidence["hours_waiting"] == ("c3",)

    def test_never_answered(self) -> None:
        facts = extract_facts(ticket(customer("c1", 0), customer("c2", 2), as_of=10))

        assert facts.hours_waiting == 10.0
        assert facts.evidence["hours_waiting"] == ("c1",)

    def test_an_internal_note_doesnt_stop_the_clock(self) -> None:
        facts = extract_facts(
            ticket(customer("c1", 0), agent("c2", 1, "Over to you, Tom.", public=False), as_of=4)
        )

        assert facts.hours_waiting == 4.0

    def test_solving_after_a_thank_you_isnt_waiting(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0),
                agent("c2", 1),
                status("e3", 1, "pending"),
                customer("c4", 2, "Thanks, all sorted!"),
                status("e5", 2, "open"),
                status("e6", 2.5, "solved"),
                as_of=5,
            )
        )

        assert facts.hours_waiting == 0.0
        assert facts.evidence["hours_waiting"] == ()

    def test_pending_hands_it_back_to_the_customer_but_hold_doesnt(self) -> None:
        pending = extract_facts(ticket(customer("c1", 0), status("e2", 1, "pending"), as_of=5))
        hold = extract_facts(ticket(customer("c1", 0), status("e2", 1, "hold"), as_of=5))

        assert pending.hours_waiting == 0.0
        assert hold.hours_waiting == 5.0

    def test_a_reopen_starts_a_new_wait(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0),
                agent("c2", 1),
                status("e3", 1, "solved"),
                customer("c4", 30, "It's broken again."),
                status("e5", 30, "open"),
                as_of=32,
            )
        )

        assert facts.hours_waiting == 2.0
        assert facts.evidence["hours_waiting"] == ("c4",)


class TestTimezones:
    def test_offsets_are_compared_as_instants_not_wall_clock_times(self) -> None:
        karachi = timezone(timedelta(hours=5))
        # 15:00 in UTC+5 is 10:00 UTC, so the 10:30 UTC reply came after the message, even though
        # 10:30 < 15:00 on the clock. Given out of order, too.
        message = Comment(
            "c1",
            datetime(2026, 11, 20, 15, 0, tzinfo=karachi),
            CUSTOMER,
            "customer",
            "email",
            "Hi?",
        )
        reply = Comment(
            "c2", datetime(2026, 11, 20, 10, 30, tzinfo=UTC), "Megan Hart", "agent", "email", "Hi!"
        )
        history = Ticket(
            id="4101",
            subject="Where is my order?",
            created_at=datetime(2026, 11, 20, 10, 0, tzinfo=UTC),
            as_of=datetime(2026, 11, 20, 7, 0, tzinfo=timezone(timedelta(hours=-5))),  # 12:00 UTC
            comments=(reply, message),
        )

        facts = extract_facts(history)

        assert facts.hours_waiting == 0.0
        assert facts.hours_since_first_contact == 2.0

    def test_a_time_without_a_timezone_is_refused(self) -> None:
        with pytest.raises(TicketError, match="no timezone"):
            Comment("c1", datetime(2026, 11, 20, 9, 0), CUSTOMER, "customer", "email", "Hi?")

    def test_unsorted_input_gives_the_same_facts(self) -> None:
        items = (
            customer("c1", 0, channel="email"),
            agent("c2", 1),
            status("e3", 1, "solved"),
            customer("c4", 5, "Still waiting for my order.", channel="chat"),
            status("e5", 5, "open"),
            assign("e6", 6, "Tom Bell"),
        )
        shuffled = (items[3], items[5], items[0], items[4], items[2], items[1])

        assert extract_facts(ticket(*shuffled, as_of=8)) == extract_facts(ticket(*items, as_of=8))


class TestRepeats:
    def test_a_phrase_that_says_so(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0, "My order QC-31290 hasn't arrived."),
                agent("c2", 1),
                customer("c3", 30, "As I said, the order hasn't arrived."),
                customer("c4", 40, "Any update?"),
                as_of=41,
            )
        )

        assert facts.repeats == 2
        assert facts.evidence["repeats"] == ("c3", "c4")

    def test_the_first_message_cant_repeat_anything_in_the_history(self) -> None:
        facts = extract_facts(
            ticket(customer("c1", 0, "I've already emailed twice and I'm still waiting."), as_of=1)
        )

        assert facts.repeats == 0

    def test_a_thank_you_isnt_a_repeat(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0, "Where's my order?"),
                agent("c2", 1),
                customer("c3", 2, "Thanks again, that's brilliant!"),
                as_of=3,
            )
        )

        assert facts.repeats == 0

    def test_saying_the_same_thing_again_counts_without_a_phrase(self) -> None:
        facts = extract_facts(
            ticket(
                customer(
                    "c1", 0, "The rear brake on my Quill Roam squeals loudly when braking downhill."
                ),
                agent("c2", 1, "Could you describe the problem?", author="Tom Bell"),
                customer("c3", 2, "Rear brake on the Quill Roam squeals loudly downhill."),
                as_of=3,
            )
        )

        assert facts.repeats == 1
        assert facts.evidence["repeats"] == ("c3",)

    def test_new_information_about_the_same_thing_isnt_a_repeat(self) -> None:
        facts = extract_facts(
            ticket(
                customer("c1", 0, "The rear brake on my Quill Roam squeals."),
                agent("c2", 1, "What's your order number?"),
                customer("c3", 2, "It's QC-31540, bought in May."),
                as_of=3,
            )
        )

        assert facts.repeats == 0

    def test_only_the_customer_can_repeat_themselves(self) -> None:
        body = "Your Quill Roam order QC-31540 ships on Friday by standard delivery."
        facts = extract_facts(
            ticket(
                customer("c1", 0, "When will it ship?"),
                agent("c2", 1, body),
                agent("c3", 2, body),
                as_of=3,
            )
        )

        assert facts.repeats == 0

    def test_a_sign_off_with_their_own_name_isnt_a_repeat(self) -> None:
        name = "Ada Mary Quill Jones"
        first = Comment("c1", at(0), name, "customer", "email", "Order for Ada Mary Quill Jones.")
        second = Comment(
            "c2", at(1), name, "customer", "email", "Delivery for Ada Mary Quill Jones."
        )
        facts = extract_facts(Ticket("4101", "Order", T0, at(2), comments=(first, second)))

        assert facts.repeats == 0


def test_every_fact_traces_to_the_history_of_every_demo_ticket(eval_dir: Path) -> None:
    counts = {
        "customer_messages",
        "agent_replies",
        "reopens",
        "assignees",
        "groups",
        "channel_switches",
        "repeats",
    }
    for history in read_tickets(eval_dir / "tickets.jsonl"):
        facts = extract_facts(history)
        ids = {item.id for item in (*history.comments, *history.events)}
        fact_names = {f.name for f in dataclasses.fields(Facts)} - {"evidence"}

        assert set(facts.evidence) == fact_names, history.id
        for name, evidence in facts.evidence.items():
            assert set(evidence) <= ids, (history.id, name)
            if name in counts:
                assert len(evidence) == getattr(facts, name), (history.id, name)
        assert (facts.hours_since_first_contact is None) == (facts.customer_messages == 0)
        if not facts.evidence["hours_waiting"]:
            assert facts.hours_waiting == 0.0, history.id
