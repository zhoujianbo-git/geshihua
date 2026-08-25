from src.jobs.salary_parser import parse_salary

def test_daily_range():
    assert parse_salary("100-200元/天") == (100.0, 200.0, None, "元/天")

def test_daily_single():
    assert parse_salary("200元/天") == (200.0, 200.0, None, "元/天")

def test_monthly_k_with_months():
    assert parse_salary("15-25K·13薪") == (15.0, 25.0, 13, "K/月")

def test_monthly_k_no_months():
    assert parse_salary("20-40K") == (20.0, 40.0, None, "K/月")

def test_negotiable():
    assert parse_salary("薪资面议") == (None, None, None, "面议")

def test_empty():
    assert parse_salary("") == (None, None, None, "面议")

def test_k_lowercase_with_months():
    assert parse_salary("15-25k·14薪") == (15.0, 25.0, 14, "K/月")
