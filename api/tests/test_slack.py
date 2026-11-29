"""The Slack message, posted to a recording stand-in for Slack's incoming webhooks."""

from __future__ import annotations

import json
from dataclasses import replace

import httpx
import pytest

from fakes import FakeSlack
from history import chased
from redflag.decide import MODEL_LINE, Decision, decide
from redflag.facts import extract_facts
from redflag.model import Assessment
from redflag.pipeline import Incoming
from redflag.slack import SlackError, SlackNotifier, escape, message, scrub

WEBHOOKS = {
    "delivery": "https://hooks.slack.com/services/T000/B001/delivery-secret",
    "default": "https://hooks.slack.com/services/T000/B002/default-secret",
}
LINK = "https://quillbrook.zendesk.com/agent/tickets/4102"


def decision(
    effort: int = 5,
    topic: str | None = "delivery",
    reason: str = 'reopened twice, "where is my order?"',
    summary: str | None = "An order that never arrived.",
) -> Decision:
    assessment = Assessment(
        effort,
        reason,
        "claude-haiku-5-5",
        "score-1-abcdef12",
        topic=topic,
        urgency="high",
        summary=summary,
    )
    return decide(extract_facts(chased()), assessment, shadow=False, routes=tuple(WEBHOOKS))


def incoming(subject: str = "Order never arrived") -> Incoming:
    return Incoming(replace(chased(), subject=subject), "zendesk", link=LINK)


def notifier(fake: FakeSlack) -> SlackNotifier:
    return SlackNotifier(WEBHOOKS, transport=httpx.MockTransport(fake))


def test_an_escalation_goes_to_its_topics_webhook_with_link_score_reason_and_summary() -> None:
    fake = FakeSlack()

    notifier(fake).notify(incoming(), decision())

    [(url, payload)] = fake.posts
    assert url == WEBHOOKS["delivery"]
    assert payload["text"] == (
        'Escalated: Ticket 4102, effort 5 of 5. reopened twice, "where is my order?"'
    )
    header, lead, fields, why, context = payload["blocks"]
    assert header == {
        "type": "header",
        "text": {"type": "plain_text", "text": "Effort 5 of 5 · delivery"},
    }
    assert lead["text"] == {
        "type": "mrkdwn",
        "text": f"*<{LINK}|Ticket 4102>*: Order never arrived\nAn order that never arrived.",
    }
    assert [f["text"] for f in fields["fields"]] == [
        f"*Effort*\n5 of 5, line {MODEL_LINE}",
        "*Topic*\ndelivery",
        "*Urgency*\nhigh",
        "*Scored by*\nclaude-haiku-5-5",
    ]
    assert why["text"]["text"] == '*Why*\nreopened twice, "where is my order?"'
    assert context["elements"][0]["text"] == "redflag · prompt score-1-abcdef12 · live mode"


def test_a_topic_without_its_own_webhook_goes_to_the_default() -> None:
    fake = FakeSlack()

    notifier(fake).notify(incoming(), decision(topic="repairs"))

    assert fake.posts[0][0] == WEBHOOKS["default"]


def test_no_email_address_phone_number_or_customer_name_is_posted() -> None:
    fake = FakeSlack()
    quoting = decision(
        reason='"call me on 07700 900123 or +44 7700 900123, or email ada@quill.example"',
        summary="Customer (ada.quill+orders@quill.example) wants a call back.",
    )

    notifier(fake).notify(incoming("Order for ada@quill.example"), quoting)

    posted = json.dumps(fake.posts[0][1])
    for private in ("ada@quill.example", "ada.quill+orders", "07700", "900123", "Ada Quill"):
        assert private not in posted
    assert posted.count("[phone]") == 4  # the reason twice, in the text and the Why block
    assert "Order for [email]" in posted


def test_dates_prices_and_order_numbers_are_left_alone() -> None:
    text = "QC-31244, £2,400 on 2026-11-14, back by 30 November"

    assert scrub(text) == text


def test_slacks_control_characters_are_escaped() -> None:
    payload = message(incoming("Bikes <b> & stuff > yours"), decision())

    assert "Bikes &lt;b&gt; &amp; stuff &gt; yours" in payload["blocks"][1]["text"]["text"]
    assert escape("<!channel>") == "&lt;!channel&gt;"


def test_long_text_is_cut_to_block_kit_limits() -> None:
    payload = message(incoming("x" * 5000), decision(topic="delivery", reason="y" * 5000))

    header, lead, _, why, _ = payload["blocks"]
    assert len(header["text"]["text"]) <= 150
    assert len(lead["text"]["text"]) <= 3000
    assert len(why["text"]["text"]) <= 3000 and why["text"]["text"].endswith("…")


def test_without_a_link_the_ticket_is_named() -> None:
    payload = message(Incoming(chased(), "file"), decision())

    assert payload["blocks"][1]["text"]["text"].startswith("*Ticket 4102*: Order never arrived")


@pytest.mark.parametrize(("status", "body"), [(404, "no_service"), (400, "invalid_payload")])
def test_slack_refusing_the_post_is_an_error_without_the_secret_url(status: int, body: str) -> None:
    with pytest.raises(SlackError) as raised:
        notifier(FakeSlack(status, body)).notify(incoming(), decision())

    assert str(raised.value) == f"Slack answered {status}: {body}"
    assert "secret" not in str(raised.value)


def test_not_reaching_slack_is_an_error_without_the_secret_url() -> None:
    def unreachable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"can't connect to {request.url}")

    client = SlackNotifier(WEBHOOKS, transport=httpx.MockTransport(unreachable))
    with pytest.raises(SlackError, match=r"couldn't reach Slack \(ConnectError\)") as raised:
        client.notify(incoming(), decision())
    assert "secret" not in str(raised.value)


def test_only_escalations_are_posted() -> None:
    fake = FakeSlack()

    with pytest.raises(SlackError, match="only an escalation"):
        notifier(fake).notify(incoming(), decision(effort=2))
    assert fake.requests == []


def test_a_webhook_url_must_be_https() -> None:
    with pytest.raises(ValueError, match="https"):
        SlackNotifier({"default": "http://hooks.slack.com/services/x"})


def test_the_routes_are_the_configured_webhooks() -> None:
    assert SlackNotifier(WEBHOOKS).routes == {"delivery", "default"}


def test_with_the_review_page_on_the_message_links_to_the_ticket_there() -> None:
    fake = FakeSlack()
    posting = SlackNotifier(
        WEBHOOKS,
        transport=httpx.MockTransport(fake),
        review_url="https://redflag.example.com/review",
    )

    posting.notify(incoming(), decision())

    [(_, payload)] = fake.posts
    context = payload["blocks"][-1]["elements"][0]["text"]
    assert "<https://redflag.example.com/review?ticket=4102|Review or correct it>" in context


def test_without_the_review_page_there_is_no_review_link() -> None:
    assert "Review or correct it" not in json.dumps(message(incoming(), decision()))
