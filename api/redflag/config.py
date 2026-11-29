"""Settings, read from the environment so the same code runs on a laptop, in CI and in production.

- ``REDFLAG_MODEL`` (``auto``): ``auto`` is Claude Haiku 5.5 when ``ANTHROPIC_API_KEY`` is set and
  the facts-only rule otherwise; or ``facts-only``, or a Claude model id.
- ``REDFLAG_EFFORT`` (``medium``): the model's effort level.
- ``REDFLAG_LINE`` (unset): escalate at or above this effort score, whichever scorer runs. Unset,
  each scorer has its own default (``redflag.decide``): 4 for the facts-only rule, measured on the
  labelled tickets, and 4 for Claude, a placeholder until ``eval/model_run.py`` has run.
- ``REDFLAG_SHADOW`` (``true``): log decisions only, with nothing written to tickets or posted.
- ``REDFLAG_DATABASE`` (``redflag.db``): the decision log's SQLite file.
- ``REDFLAG_ZENDESK_SUBDOMAIN``, ``REDFLAG_ZENDESK_EMAIL``, ``REDFLAG_ZENDESK_API_TOKEN``: the
  account (``{subdomain}.zendesk.com``), and the agent and API token redflag reads and writes as.
- ``REDFLAG_ZENDESK_SCORE_FIELD_ID``: the numeric ticket field the score goes in. Unset, only the
  tags and the note are written.
- ``REDFLAG_ZENDESK_WEBHOOK_SECRET``: the webhook's signing secret. Unset, every webhook is refused.
- ``REDFLAG_SLACK_WEBHOOK_URL``: the default route's incoming webhook, and
  ``REDFLAG_SLACK_WEBHOOK_URL_<TOPIC>`` a topic's own, such as ``..._DELIVERY``.

The Anthropic SDK reads ``ANTHROPIC_API_KEY`` itself. Shadow mode is the default on purpose: going
live should be a choice, made after a few days of reading what redflag would have done.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import cast, get_args

from redflag.decide import DEFAULT_ROUTE, check_line
from redflag.model import DEFAULT_EFFORT, TOPICS, Effort

PREFIX = "REDFLAG_"
SLACK_PREFIX = "REDFLAG_SLACK_WEBHOOK_URL"
DEFAULT_DATABASE = "redflag.db"


class ConfigError(ValueError):
    """A setting in the environment that redflag can't use."""


@dataclass(frozen=True)
class Settings:
    model: str = "auto"
    effort: Effort = DEFAULT_EFFORT
    # None: each scorer's own default line.
    line: int | None = None
    shadow: bool = True
    database: str = DEFAULT_DATABASE
    zendesk_subdomain: str | None = None
    zendesk_email: str | None = None
    zendesk_api_token: str | None = field(default=None, repr=False)
    zendesk_score_field_id: int | None = None
    zendesk_webhook_secret: str | None = field(default=None, repr=False)
    # Route (a topic, or "default") -> incoming webhook URL. The URLs are secrets.
    slack_webhooks: Mapping[str, str] = field(default_factory=dict, repr=False)

    @property
    def zendesk_configured(self) -> bool:
        return bool(self.zendesk_subdomain and self.zendesk_email and self.zendesk_api_token)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env

        def text(name: str) -> str | None:
            value = env.get(PREFIX + name, "").strip()
            return value or None

        return cls(
            model=text("MODEL") or "auto",
            effort=_effort(text("EFFORT")),
            line=_line(text("LINE")),
            shadow=_bool("REDFLAG_SHADOW", text("SHADOW"), default=True),
            database=text("DATABASE") or DEFAULT_DATABASE,
            zendesk_subdomain=text("ZENDESK_SUBDOMAIN"),
            zendesk_email=text("ZENDESK_EMAIL"),
            zendesk_api_token=text("ZENDESK_API_TOKEN"),
            zendesk_score_field_id=_field_id(text("ZENDESK_SCORE_FIELD_ID")),
            zendesk_webhook_secret=text("ZENDESK_WEBHOOK_SECRET"),
            slack_webhooks=_slack_webhooks(env),
        )


def _bool(name: str, value: str | None, *, default: bool) -> bool:
    if value is None:
        return default
    if value.lower() in ("1", "true", "yes", "on"):
        return True
    if value.lower() in ("0", "false", "no", "off"):
        return False
    raise ConfigError(f"{name} should be true or false, not {value!r}")


def _line(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return check_line(int(value))
    except ValueError as error:
        raise ConfigError(f"REDFLAG_LINE: {error}") from None


def _effort(value: str | None) -> Effort:
    if value is None:
        return DEFAULT_EFFORT
    if value not in get_args(Effort):
        choices = ", ".join(get_args(Effort))
        raise ConfigError(f"REDFLAG_EFFORT should be one of {choices}, not {value!r}")
    return cast(Effort, value)


def _field_id(value: str | None) -> int | None:
    if value is None:
        return None
    if not value.isdigit():
        raise ConfigError(f"REDFLAG_ZENDESK_SCORE_FIELD_ID should be a number, not {value!r}")
    return int(value)


def _slack_webhooks(env: Mapping[str, str]) -> dict[str, str]:
    webhooks: dict[str, str] = {}
    for name, value in env.items():
        if not name.startswith(SLACK_PREFIX) or not value.strip():
            continue
        if name == SLACK_PREFIX:
            route = DEFAULT_ROUTE
        else:
            route = name.removeprefix(SLACK_PREFIX + "_").lower()
            if route not in TOPICS:
                topics = ", ".join(t.upper() for t in TOPICS)
                raise ConfigError(f"{name}: the topic should be one of {topics}")
        url = value.strip()
        if not url.startswith("https://"):
            raise ConfigError(f"{name} should be an https URL")
        webhooks[route] = url
    return webhooks
