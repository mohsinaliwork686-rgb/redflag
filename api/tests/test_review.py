"""The review page: off without a token, nothing shown without it, corrections kept beside the
original, and ticket text shown as text.
"""

from __future__ import annotations

import html
import re

import pytest
from fastapi.testclient import TestClient

from history import agent, chased, customer, quiet, status, ticket
from redflag import review
from redflag.app import Services, create_app
from redflag.log import DecisionLog
from redflag.model import FactsOnlyScorer
from redflag.pipeline import Incoming, Pipeline
from redflag.ticket import Ticket

TOKEN = "review-token-for-tests-only"
SCRIPT = "<script>alert('subject')</script>"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(review, "FAILED_LOGIN_SECONDS", 0)


def hostile() -> Ticket:
    """A ticket whose subject and words would run as markup if the page didn't escape them."""
    return ticket(
        status("1", 0, "new"),
        customer("2", 0, "Where is it?"),
        agent("3", 1),
        status("4", 1, "solved"),
        as_of=2,
        id="4199",
        subject=SCRIPT,
    )


class Page:
    def __init__(self, token: str | None = TOKEN, tickets: tuple[Ticket, ...] = ()) -> None:
        self.log = DecisionLog()
        pipeline = Pipeline(FactsOnlyScorer(), self.log, shadow=True)
        for item in tickets or (chased("4102"), quiet("4101"), hostile()):
            pipeline.handle(Incoming(item, "zendesk"))
        services = Services(
            pipeline, None, None, review_token=token, zendesk_subdomain="quillbrook"
        )
        self.client = TestClient(create_app(services))

    def sign_in(self) -> None:
        response = self.client.post("/review/login", data={"token": TOKEN}, follow_redirects=False)
        assert response.status_code == 303

    def decision_id(self, ticket_id: str) -> int:
        found = self.log.latest(ticket_id)
        assert found is not None
        return found.id

    def csrf(self) -> str:
        match = re.search(r'name="csrf" value="([0-9a-f]+)"', self.client.get("/review").text)
        assert match is not None
        return match.group(1)


BEARER = {"Authorization": f"Bearer {TOKEN}"}


# ----------------------------------------------------------------------------- off and on


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/review"),
        ("get", "/review/login"),
        ("get", "/review/style.css"),
        ("post", "/review/login"),
        ("post", "/review/decisions/1/corrections"),
    ],
)
def test_without_a_token_the_page_isnt_there(method: str, path: str) -> None:
    page = Page(token=None)

    response = page.client.request(method, path, headers=BEARER)

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_without_signing_in_the_page_shows_only_the_sign_in_form() -> None:
    page = Page()

    response = page.client.get("/review")

    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")
    assert 'name="token"' in response.text
    assert "4102" not in response.text and "Order never arrived" not in response.text


def test_a_wrong_bearer_token_is_refused_and_the_right_one_lets_a_script_in() -> None:
    page = Page()

    wrong = page.client.get("/review", headers={"Authorization": "Bearer not-the-token-at-all"})
    right = page.client.get("/review", headers=BEARER)

    assert wrong.status_code == 401
    assert right.status_code == 200
    assert "Ticket 4102" in right.text


def test_signing_in_sets_a_cookie_that_isnt_the_token() -> None:
    page = Page()

    wrong = page.client.post("/review/login", data={"token": "not-the-token-at-all"})
    assert wrong.status_code == 401
    assert "That isn't the review token." in html.unescape(wrong.text)

    response = page.client.post("/review/login", data={"token": TOKEN}, follow_redirects=False)
    assert response.status_code == 303
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/review" in cookie
    assert TOKEN not in cookie
    assert page.client.get("/review").status_code == 200
    # Signing out ends it.
    page.client.post("/review/logout")
    assert page.client.get("/review").status_code == 401


# ----------------------------------------------------------------------------- what it shows


def test_each_decision_shows_what_it_rests_on() -> None:
    page = Page()

    text = page.client.get("/review", headers=BEARER).text

    article = text[text.index('id="decision-' + str(page.decision_id("4102"))) :]
    article = article[: article.index("</article>")]
    assert "Ticket 4102" in article and "Order never arrived" in article
    assert "Escalated" in article
    assert "reopened twice" in article
    assert "<dt>Reopens</dt><dd>2</dd>" in article.replace("\n", "").replace(" ", "")
    assert "Scored by facts-only" in article
    assert "shadow mode" in article
    assert 'href="https://quillbrook.zendesk.com/agent/tickets/4102"' in article


def test_ticket_text_is_shown_as_text_never_run() -> None:
    page = Page()

    text = page.client.get("/review", headers=BEARER).text

    assert "&lt;script&gt;alert(&#39;subject&#39;)&lt;/script&gt;" in text
    assert "<script" not in text


def test_every_page_says_not_to_cache_frame_or_load_anything_else() -> None:
    page = Page()

    for response in (page.client.get("/review", headers=BEARER), page.client.get("/review")):
        assert "default-src 'none'" in response.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
    css = page.client.get("/review/style.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")


def test_the_list_can_be_narrowed_to_escalations_or_one_ticket() -> None:
    page = Page()

    escalated = page.client.get("/review?show=escalated", headers=BEARER).text
    one = page.client.get("/review?ticket=4101", headers=BEARER).text

    assert "Ticket 4102" in escalated and "Ticket 4101" not in escalated
    assert "Ticket 4101" in one and "Ticket 4102" not in one
    assert "Decisions for ticket 4101" in one


# ----------------------------------------------------------------------------- corrections


def test_a_correction_is_saved_beside_the_original_and_shown() -> None:
    page = Page()
    page.sign_in()
    decision_id = page.decision_id("4102")

    response = page.client.post(
        f"/review/decisions/{decision_id}/corrections",
        data={
            "csrf": page.csrf(),
            "score": "3",
            "topic": "orders",
            "note": "The customer was happy by the end.",
            "who": "Megan Hart",
        },
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"].endswith(f"#decision-{decision_id}")
    logged = page.log.get(decision_id)
    assert logged is not None
    assert (logged.score, logged.topic) == (5, None)
    assert (logged.current_score, logged.current_topic) == (3, "orders")
    text = page.client.get("/review").text
    assert "redflag said 5" in text and "redflag said none" in text
    assert "Megan Hart" in text and "score 5 → 3" in text and "topic none → orders" in text
    assert "The customer was happy by the end." in text
    # The name is remembered for the next correction.
    assert 'value="Megan Hart"' in text


def test_a_correction_with_the_cookie_needs_the_pages_form_token() -> None:
    page = Page()
    page.sign_in()
    decision_id = page.decision_id("4102")

    response = page.client.post(
        f"/review/decisions/{decision_id}/corrections",
        data={"score": "1", "who": "Someone else's site"},
    )

    assert response.status_code == 403
    assert page.log.corrections(decision_id) == []


def test_a_script_with_the_bearer_token_can_correct_without_a_form_token() -> None:
    page = Page()
    decision_id = page.decision_id("4101")

    response = page.client.post(
        f"/review/decisions/{decision_id}/corrections",
        data={"score": "2", "who": "Tom Bell"},
        headers=BEARER,
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert page.log.corrections(decision_id)[0].new_score == 2


@pytest.mark.parametrize(
    ("form", "message"),
    [
        ({"who": "Megan Hart"}, "A correction changes the score, the topic or both."),
        ({"score": "3", "who": " "}, "A correction needs the name of who made it."),
        ({"score": "lots", "who": "Megan Hart"}, "The score is a number from 1 to 5."),
        ({"topic": "bikes", "who": "Megan Hart"}, "Unknown topic"),
    ],
)
def test_a_correction_that_doesnt_make_sense_is_explained_on_the_page(
    form: dict[str, str], message: str
) -> None:
    page = Page()
    decision_id = page.decision_id("4102")

    response = page.client.post(
        f"/review/decisions/{decision_id}/corrections", data=form, headers=BEARER
    )

    assert response.status_code == 400
    assert message in response.text
    assert page.log.corrections(decision_id) == []


def test_correcting_a_decision_that_doesnt_exist_is_a_404() -> None:
    page = Page()

    response = page.client.post(
        "/review/decisions/999/corrections", data={"score": "2", "who": "Tom"}, headers=BEARER
    )

    assert response.status_code == 404


def test_the_correction_is_refused_without_signing_in() -> None:
    page = Page()
    decision_id = page.decision_id("4102")

    response = page.client.post(
        f"/review/decisions/{decision_id}/corrections", data={"score": "1", "who": "Mallory"}
    )

    assert response.status_code == 401
    assert page.log.corrections(decision_id) == []
