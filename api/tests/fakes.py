"""Stand-ins for Zendesk, Slack and the Anthropic client.

Zendesk and Slack are httpx MockTransport handlers that answer with the recorded responses in
``tests/zendesk/`` and remember every request they were sent. ``FakeClient`` stands in for the
Anthropic client that ``ClaudeScorer`` calls.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

FIXTURES = Path(__file__).parent / "zendesk"
TICKET_ID = "5158"


def fixture(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return data


class FakeZendesk:
    """Serves one ticket's recorded responses, and records each request."""

    def __init__(self, *, update_status: int = 200, metrics: dict[str, Any] | None = None) -> None:
        self.requests: list[httpx.Request] = []
        self.responses: dict[str, dict[str, Any]] = {
            "ticket": fixture("ticket.json"),
            "comments-1": fixture("comments-1.json"),
            "comments-2": fixture("comments-2.json"),
            "audits": fixture("audits.json"),
            "users": fixture("users.json"),
            "metrics": metrics if metrics is not None else fixture("metrics.json"),
            "updated": fixture("updated.json"),
        }
        self.update_status = update_status

    @property
    def updates(self) -> list[dict[str, Any]]:
        return [json.loads(r.content) for r in self.requests if r.method == "PUT"]

    def add_comment(self, comment: dict[str, Any], updated_at: str) -> None:
        """The ticket gets a new comment, as if someone wrote one after the first read."""
        page = self.responses["comments-2"]
        page["comments"] = [*page["comments"], comment]
        self.responses["ticket"] = copy.deepcopy(self.responses["ticket"])
        self.responses["ticket"]["ticket"]["updated_at"] = updated_at

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path.removesuffix(".json")
        base = f"/api/v2/tickets/{TICKET_ID}"
        if request.method == "GET":
            if path == base:
                return httpx.Response(200, json=self.responses["ticket"])
            if path == f"{base}/comments":
                page = "comments-2" if "page[after]" in request.url.params else "comments-1"
                return httpx.Response(200, json=self.responses[page])
            if path == f"{base}/audits":
                return httpx.Response(200, json=self.responses["audits"])
            if path == f"{base}/metrics":
                return httpx.Response(200, json=self.responses["metrics"])
            if path == "/api/v2/users/show_many":
                return httpx.Response(200, json=self.responses["users"])
        if request.method == "PUT" and path == base:
            if self.update_status != 200:
                error = {
                    "error": "UpdateConflict",
                    "description": "Safe Update prevented the update",
                }
                return httpx.Response(self.update_status, json=error)
            # As Zendesk would: the ticket now carries the tags it was sent.
            sent = json.loads(request.content)["ticket"]
            self.responses["ticket"] = copy.deepcopy(self.responses["ticket"])
            self.responses["ticket"]["ticket"]["tags"] = sent["tags"]
            return httpx.Response(200, json=self.responses["updated"])
        return httpx.Response(404, json={"error": "RecordNotFound", "description": "Not found"})


class FakeSlack:
    """Answers incoming-webhook posts the way Slack does, with a plain-text body."""

    def __init__(self, status: int = 200, body: str = "ok") -> None:
        self.requests: list[httpx.Request] = []
        self.status = status
        self.body = body

    @property
    def posts(self) -> list[tuple[str, dict[str, Any]]]:
        return [(str(r.url), json.loads(r.content)) for r in self.requests]

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, text=self.body)


class FakeClient:
    """Records each ``messages.parse`` request; answers with a fixed response, or raises.

    ``respond`` answers each request instead, for a scripted run over many tickets.
    """

    def __init__(
        self,
        response: Any = None,
        error: Exception | None = None,
        respond: Callable[[dict[str, Any]], Any] | None = None,
    ) -> None:
        self.requests: list[dict[str, Any]] = []
        outer = self

        class Messages:
            def parse(self, **request: Any) -> Any:
                outer.requests.append(request)
                if error is not None:
                    raise error
                return respond(request) if respond is not None else response

        self.messages = Messages()
