from app.risk.policy import RiskPolicy
from app.risk.sensitive import SensitiveDataDetector


def test_rate_limit_blocks_after_threshold():
    policy = RiskPolicy(max_requests=2, window_seconds=60)
    assert policy.evaluate("k1", "hello").allowed
    assert policy.evaluate("k1", "hello").allowed
    assert not policy.evaluate("k1", "hello").allowed


def test_sensitive_data_is_blocked():
    policy = RiskPolicy()
    result = policy.evaluate("k2", "my key is sk-abcdefghijklmnopqrstuvwxyz123456")
    assert not result.allowed
    assert result.reason == "sensitive data detected"


def test_detector_finds_private_key():
    detector = SensitiveDataDetector()
    assert detector.contains_sensitive("-----BEGIN RSA PRIVATE KEY----- abc")


def test_detector_ignores_clean_text():
    detector = SensitiveDataDetector()
    assert not detector.contains_sensitive("hello world, nothing sensitive here")
