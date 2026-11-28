"""Small hand-written ticket histories shared by the tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from redflag.ticket import Channel, Comment, Event, Status, Ticket

T0 = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
CUSTOMER = "Ada Quill"
AGENT = "Megan Hart"


def at(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


def customer(
    id: str, hours: float, body: str = "Where is order QC-31244?", channel: Channel = "email"
) -> Comment:
    return Comment(id, at(hours), CUSTOMER, "customer", channel, body)


def agent(
    id: str,
    hours: float,
    body: str = "Hi Ada, it's on its way.",
    channel: Channel = "email",
    *,
    public: bool = True,
) -> Comment:
    return Comment(id, at(hours), AGENT, "agent", channel, body, public)


def status(id: str, hours: float, value: Status) -> Event:
    return Event(id, at(hours), "status", value)


def ticket(
    *items: Comment | Event,
    as_of: float,
    id: str = "4101",
    subject: str = "Where is my order?",
) -> Ticket:
    return Ticket(
        id=id,
        subject=subject,
        created_at=T0,
        as_of=at(as_of),
        comments=tuple(i for i in items if isinstance(i, Comment)),
        events=tuple(i for i in items if isinstance(i, Event)),
    )


def quiet(id: str = "4101") -> Ticket:
    """A question and its answer."""
    return ticket(
        status("1", 0, "new"),
        customer("2", 0),
        agent("3", 1),
        status("4", 1, "solved"),
        as_of=2,
        id=id,
    )


def chased(id: str = "4102") -> Ticket:
    """Reopened twice, chased three times, still waiting: the facts-only rule scores it 5."""
    return ticket(
        status("1", 0, "new"),
        customer("2", 0, "My order QC-31244 hasn't arrived."),
        agent("3", 2),
        status("4", 2, "solved"),
        customer("5", 30, "Still nothing. As I said, the order hasn't arrived."),
        status("6", 30, "open"),
        agent("7", 31, "Sorry, chasing the courier."),
        status("8", 31, "solved"),
        customer("9", 60, "Third time asking: where is my order?", channel="chat"),
        status("10", 60, "open"),
        customer("11", 90, "Any update? Still waiting.", channel="phone"),
        as_of=120,
        id=id,
        subject="Order never arrived",
    )


def empty(id: str = "4103") -> Ticket:
    """Opened during a phone call nobody wrote up."""
    return ticket(status("1", 0, "new"), as_of=1, id=id, subject="Phone call")
