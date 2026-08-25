"""tools/common 测试：data_mask / datetime_util / retry_util / sign_utils"""
from datetime import datetime, timezone, timedelta

import pytest

from tools.common.data_mask import (
    mask_phone, mask_id_card, mask_email, mask_name,
    mask_bank_card, mask_address, mask_field, mask_dict,
)
from tools.common.datetime_util import (
    CST, now_ts, now_dt, now_iso,
    ts_to_dt, ts_to_iso, iso_to_dt, iso_to_ts,
    dt_to_iso, format_dt, parse_dt, humanize_duration,
)
from tools.common.retry_util import async_retry
from tools.common.sign_utils import (
    md5_sign, sha256_sign, hmac_sha256,
    sign_params, verify_sign,
)


# ========== data_mask 测试 ==========

def test_mask_phone_normal():
    assert mask_phone("13812345678") == "138****5678"

def test_mask_phone_short_returns_original():
    assert mask_phone("12345") == "12345"

def test_mask_phone_empty():
    assert mask_phone("") == ""

def test_mask_id_card_normal():
    # 18 位身份证
    masked = mask_id_card("110101199001011234")
    assert masked.startswith("110101")
    assert masked.endswith("1234")
    assert masked.count("*") == 8

def test_mask_id_card_short_returns_original():
    assert mask_id_card("12345") == "12345"

def test_mask_email_normal():
    # "zhangsan" 8 字符，保留首字 + 7 个 *
    assert mask_email("zhangsan@example.com") == "z*******@example.com"

def test_mask_email_single_char_name():
    assert mask_email("a@example.com") == "a@example.com"

def test_mask_email_no_at_returns_original():
    assert mask_email("notanemail") == "notanemail"

def test_mask_email_empty():
    assert mask_email("") == ""

def test_mask_name_two_chars():
    assert mask_name("张三") == "张*"

def test_mask_name_three_chars():
    assert mask_name("诸葛亮") == "诸**"

def test_mask_name_single_char():
    assert mask_name("李") == "李"

def test_mask_name_empty():
    assert mask_name("") == ""

def test_mask_bank_card_normal():
    masked = mask_bank_card("6222021234567890123")
    assert masked.startswith("6222")
    assert masked.endswith("0123")
    assert "*" in masked

def test_mask_bank_card_short():
    assert mask_bank_card("1234") == "1234"

def test_mask_address_normal():
    # 11 字符，保留前 6 + 5 个 *
    assert mask_address("北京市朝阳区xx路1号") == "北京市朝阳区*****"

def test_mask_address_short_returns_original():
    assert mask_address("北京") == "北京"

def test_mask_field_dispatch():
    assert mask_field("13812345678", "phone") == "138****5678"
    assert mask_field("张三", "name") == "张*"

def test_mask_field_unknown_raises():
    with pytest.raises(ValueError):
        mask_field("xxx", "unknown")

def test_mask_dict_deep_copies_and_masks():
    data = {"name": "张三", "phone": "13812345678", "extra": "保留"}
    masked = mask_dict(data, {"name": "name", "phone": "phone"})
    assert masked["name"] == "张*"
    assert masked["phone"] == "138****5678"
    assert masked["extra"] == "保留"
    # 原数据不变
    assert data["name"] == "张三"
    assert data["phone"] == "13812345678"

def test_mask_dict_skips_none_values():
    data = {"phone": None}
    masked = mask_dict(data, {"phone": "phone"})
    assert masked["phone"] is None


# ========== datetime_util 测试 ==========

def test_cst_is_east_8():
    assert CST == timezone(timedelta(hours=8))

def test_now_ts_positive():
    assert now_ts() > 0

def test_now_dt_has_cst_tz():
    assert now_dt().tzinfo == CST

def test_now_iso_contains_plus08():
    assert "+08:00" in now_iso()

def test_ts_to_iso_roundtrip():
    ts = 1700000000.0
    iso = ts_to_iso(ts)
    assert iso_to_ts(iso) == ts

def test_iso_to_dt_naive_assumes_cst():
    dt = iso_to_dt("2024-12-01T10:00:00")
    assert dt.tzinfo == CST

def test_dt_to_iso_naive_assumes_cst():
    dt = datetime(2024, 12, 1, 10, 0, 0)
    assert dt_to_iso(dt).endswith("+08:00")

def test_format_dt_default_format():
    dt = datetime(2024, 12, 1, 10, 30, 45, tzinfo=CST)
    assert format_dt(dt) == "2024-12-01 10:30:45"

def test_parse_dt_returns_cst():
    dt = parse_dt("2024-12-01 10:00:00")
    assert dt.tzinfo == CST
    assert dt.year == 2024

def test_humanize_duration_seconds():
    assert humanize_duration(30) == "30秒"

def test_humanize_duration_minutes():
    assert humanize_duration(90) == "1分钟"

def test_humanize_duration_hours():
    assert humanize_duration(3700) == "1小时"

def test_humanize_duration_days():
    assert humanize_duration(90000) == "1天"

def test_humanize_duration_negative():
    assert humanize_duration(-5) == "0秒"


# ========== retry_util 测试 ==========

async def test_async_retry_success_first_try():
    calls = {"n": 0}

    @async_retry(max_retries=3, base_delay=0.01)
    async def fn():
        calls["n"] += 1
        return "ok"

    assert await fn() == "ok"
    assert calls["n"] == 1


async def test_async_retry_succeeds_after_failures():
    calls = {"n": 0}

    @async_retry(max_retries=3, base_delay=0.01)
    async def fn():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RuntimeError("transient")
        return "ok"

    assert await fn() == "ok"
    assert calls["n"] == 3


async def test_async_retry_exhausted_raises_last_error():
    calls = {"n": 0}

    @async_retry(max_retries=2, base_delay=0.01)
    async def fn():
        calls["n"] += 1
        raise RuntimeError(f"fail-{calls['n']}")

    with pytest.raises(RuntimeError) as exc:
        await fn()
    # 总共尝试 max_retries + 1 = 3 次
    assert calls["n"] == 3
    assert "fail-3" in str(exc.value)


async def test_async_retry_filters_exceptions_by_type():
    calls = {"n": 0}

    @async_retry(max_retries=3, base_delay=0.01, exceptions=(ValueError,))
    async def fn():
        calls["n"] += 1
        raise TypeError("not retried")

    with pytest.raises(TypeError):
        await fn()
    # TypeError 不在 exceptions 中，不重试
    assert calls["n"] == 1


async def test_async_retry_retry_on_filter():
    calls = {"n": 0}

    @async_retry(
        max_retries=3, base_delay=0.01,
        retry_on=lambda e: "RETRYABLE" in str(e),
    )
    async def fn():
        calls["n"] += 1
        if calls["n"] < 2:
            raise ValueError("RETRYABLE: retry me")
        raise ValueError("skip me")

    with pytest.raises(ValueError) as exc:
        await fn()
    assert calls["n"] == 2
    assert "skip me" in str(exc.value)


def test_async_retry_invalid_args():
    with pytest.raises(ValueError):
        async_retry(max_retries=-1)
    with pytest.raises(ValueError):
        async_retry(base_delay=-0.1)


# ========== sign_utils 测试 ==========

def test_md5_sign_known_value():
    # md5("hello") = 5d41402abc4b2a76b9719d911017c592
    assert md5_sign("hello") == "5d41402abc4b2a76b9719d911017c592"

def test_sha256_sign_known_value():
    # sha256("hello") = 2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
    assert sha256_sign("hello") == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"

def test_hmac_sha256_known_value():
    # RFC 4231 test case 1
    expected = "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"
    assert hmac_sha256("\x0b" * 20, "Hi There") == expected

def test_sign_params_hmac_sha256():
    sig = sign_params({"b": 2, "a": 1}, "secret")
    # 与手工计算一致
    expected = hmac_sha256("secret", "a=1&b=2")
    assert sig == expected

def test_sign_params_normalizes_order():
    sig1 = sign_params({"a": 1, "b": 2}, "secret")
    sig2 = sign_params({"b": 2, "a": 1}, "secret")
    assert sig1 == sig2

def test_sign_params_skips_none():
    sig1 = sign_params({"a": 1, "b": None}, "secret")
    sig2 = sign_params({"a": 1}, "secret")
    assert sig1 == sig2

def test_sign_params_md5_method():
    sig = sign_params({"a": 1, "b": 2}, "secret", method="md5")
    expected = md5_sign("secreta=1&b=2secret")
    assert sig == expected

def test_sign_params_sha256_method():
    sig = sign_params({"a": 1}, "secret", method="sha256")
    assert sig == sha256_sign("secreta=1")

def test_sign_params_empty_secret_raises():
    with pytest.raises(ValueError):
        sign_params({"a": 1}, "")

def test_sign_params_unknown_method_raises():
    with pytest.raises(ValueError):
        sign_params({"a": 1}, "secret", method="unknown")

def test_verify_sign_correct():
    params = {"a": 1, "b": 2}
    sig = sign_params(params, "secret")
    assert verify_sign(params, "secret", sig) is True

def test_verify_sign_wrong_signature():
    params = {"a": 1}
    assert verify_sign(params, "secret", "wrong") is False

def test_verify_sign_empty_signature():
    assert verify_sign({"a": 1}, "secret", "") is False

def test_verify_sign_different_params():
    sig = sign_params({"a": 1}, "secret")
    assert verify_sign({"a": 2}, "secret", sig) is False

def test_verify_sign_md5_method():
    params = {"a": 1}
    sig = sign_params(params, "secret", method="md5")
    assert verify_sign(params, "secret", sig, method="md5") is True
