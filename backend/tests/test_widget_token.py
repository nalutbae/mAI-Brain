"""위젯 익명 토큰 발급·검증 테스트"""

from app.core.widget import WidgetTokenIssuer


def test_token_with_https_origin_and_port_verifies():
    issuer = WidgetTokenIssuer(secret="s" * 32)
    for origin in ("https://www.example.com", "http://localhost:8443"):
        data = issuer.verify_token(issuer.issue_token(widget_id="w1", origin=origin))
        assert data is not None
        assert data["widget_id"] == "w1"
        assert data["origin"] == origin


def test_tampered_or_expired_token_rejected():
    issuer = WidgetTokenIssuer(secret="s" * 32)
    token = issuer.issue_token(widget_id="w1", origin="https://a.com")
    assert issuer.verify_token(token[:-1] + ("0" if token[-1] != "0" else "1")) is None
    assert WidgetTokenIssuer(secret="x" * 32).verify_token(token) is None
    expired = issuer.issue_token(widget_id="w1", origin="https://a.com", ttl=-10)
    assert issuer.verify_token(expired) is None
