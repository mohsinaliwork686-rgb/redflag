from __future__ import annotations

import pytest

from redflag.config import ConfigError, Settings

DELIVERY = "https://hooks.slack.com/services/T000/B001/delivery-secret"
DEFAULT = "https://hooks.slack.com/services/T000/B002/default-secret"


def test_the_defaults_are_safe() -> None:
    settings = Settings.from_env({})

    assert settings.shadow is True
    # No line: each scorer uses its own default (redflag.decide).
    assert (settings.model, settings.effort, settings.line) == ("auto", "medium", None)
    assert settings.database == "redflag.db"
    assert not settings.zendesk_configured
    assert settings.zendesk_webhook_secret is None
    assert settings.slack_webhooks == {}


def test_everything_can_be_set() -> None:
    settings = Settings.from_env(
        {
            "REDFLAG_MODEL": "claude-haiku-5-5",
            "REDFLAG_EFFORT": "low",
            "REDFLAG_LINE": "3",
            "REDFLAG_SHADOW": "false",
            "REDFLAG_DATABASE": "/data/redflag.db",
            "REDFLAG_ZENDESK_SUBDOMAIN": "quillbrook",
            "REDFLAG_ZENDESK_EMAIL": "agent@quillbrook.example",
            "REDFLAG_ZENDESK_API_TOKEN": "test-token",
            "REDFLAG_ZENDESK_SCORE_FIELD_ID": "360011",
            "REDFLAG_ZENDESK_WEBHOOK_SECRET": "test-secret",
            "REDFLAG_SLACK_WEBHOOK_URL": DEFAULT,
            "REDFLAG_SLACK_WEBHOOK_URL_DELIVERY": DELIVERY,
            "UNRELATED": "x",
        }
    )

    assert (settings.model, settings.effort, settings.line) == ("claude-haiku-5-5", "low", 3)
    assert settings.shadow is False
    assert settings.database == "/data/redflag.db"
    assert settings.zendesk_configured
    assert settings.zendesk_score_field_id == 360011
    assert settings.zendesk_webhook_secret == "test-secret"
    assert settings.slack_webhooks == {"default": DEFAULT, "delivery": DELIVERY}


def test_secrets_stay_out_of_the_repr() -> None:
    settings = Settings.from_env(
        {
            "REDFLAG_ZENDESK_API_TOKEN": "test-token",
            "REDFLAG_ZENDESK_WEBHOOK_SECRET": "test-secret",
            "REDFLAG_SLACK_WEBHOOK_URL": DEFAULT,
        }
    )

    shown = repr(settings)
    for secret in ("test-token", "test-secret", "default-secret"):
        assert secret not in shown


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"REDFLAG_SHADOW": "maybe"}, "REDFLAG_SHADOW should be true or false"),
        ({"REDFLAG_LINE": "7"}, "REDFLAG_LINE: the escalation line is an effort score from 1 to 5"),
        ({"REDFLAG_LINE": "high"}, "REDFLAG_LINE"),
        ({"REDFLAG_EFFORT": "extreme"}, "REDFLAG_EFFORT should be one of low, medium"),
        ({"REDFLAG_ZENDESK_SCORE_FIELD_ID": "score"}, "should be a number"),
        ({"REDFLAG_SLACK_WEBHOOK_URL_BIKES": DELIVERY}, "the topic should be one of ORDERS"),
        ({"REDFLAG_SLACK_WEBHOOK_URL": "http://hooks.slack.com/x"}, "should be an https URL"),
    ],
)
def test_settings_redflag_cant_use_are_refused(env: dict[str, str], message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        Settings.from_env(env)


@pytest.mark.parametrize(("value", "shadow"), [("1", True), ("yes", True), ("off", False)])
def test_shadow_reads_the_usual_ways_of_writing_true_and_false(value: str, shadow: bool) -> None:
    assert Settings.from_env({"REDFLAG_SHADOW": value}).shadow is shadow


def test_the_environment_is_read_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDFLAG_LINE", "5")

    assert Settings.from_env().line == 5


def test_the_review_page_needs_a_long_token_and_links_need_the_public_url() -> None:
    token = "a-review-token-of-some-length"
    assert Settings.from_env({}).review_token is None
    assert Settings.from_env({"REDFLAG_REVIEW_TOKEN": token}).review_url is None
    settings = Settings.from_env(
        {"REDFLAG_REVIEW_TOKEN": token, "REDFLAG_PUBLIC_URL": "https://redflag.example.com/"}
    )
    assert settings.review_url == "https://redflag.example.com/review"
    assert token not in repr(settings)
    with pytest.raises(ConfigError, match="at least 16 characters"):
        Settings.from_env({"REDFLAG_REVIEW_TOKEN": "short"})
    with pytest.raises(ConfigError, match="REDFLAG_PUBLIC_URL should be an http or https URL"):
        Settings.from_env({"REDFLAG_PUBLIC_URL": "redflag.example.com"})
