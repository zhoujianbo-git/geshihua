from unittest.mock import patch
from src.jobs.adapters.base import random_delay, JobAdapter, parse_job_salary_fields

def test_random_delay_in_range():
    with patch("src.jobs.adapters.base.time.sleep") as mock_sleep:
        for _ in range(20):
            d = random_delay({"delay_range": [1.5, 4.0]})
            assert 1.5 <= d <= 4.0
        assert mock_sleep.call_count == 20

def test_parse_job_salary_fields():
    fields = parse_job_salary_fields("15-25K·13薪")
    assert fields == {"salary_raw": "15-25K·13薪", "salary_min": 15.0, "salary_max": 25.0, "salary_months": 13}
