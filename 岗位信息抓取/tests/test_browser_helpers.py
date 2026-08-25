from src.jobs.browser import is_login_expired, url_matches_pattern

def test_login_expired_detects_keywords():
    assert is_login_expired("请扫码登录后查看")
    assert is_login_expired("请完成验证")
    assert not is_login_expired("岗位职责：负责AI开发")

def test_url_matches_pattern():
    assert url_matches_pattern("https://fe-api.zhaopin.com/c/i/search/positions", "fe-api.zhaopin.com")
    assert not url_matches_pattern("https://www.zhaopin.com/", "fe-api.zhaopin.com")
