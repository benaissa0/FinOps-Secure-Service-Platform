import pytest

from app.config import Settings


def test_config_refuses_sk_live():
    s = Settings(stripe_api_key="sk_live_abc123")
    with pytest.raises(RuntimeError, match="sk_live"):
        s.refuse_live_keys()


def test_config_accepts_test_keys():
    s = Settings(stripe_api_key="sk_test_abc123")
    s.refuse_live_keys()


def test_mock_defaults_offline():
    s = Settings()
    assert s.llm_mode == "mock"
    assert s.payment_mode == "mock"
    assert s.voice_mode == "off"
