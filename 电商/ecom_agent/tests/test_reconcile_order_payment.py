from business.reconcile.order_vs_payment import OrderVsPaymentReconciler


def test_no_diff_when_all_match():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    payments = [{"platform":"amazon","platform_order_id":"O1","amount":100.0}]
    assert OrderVsPaymentReconciler().reconcile(orders, payments) == []


def test_missing_payment_high():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    diffs = OrderVsPaymentReconciler().reconcile(orders, [])
    assert len(diffs) == 1
    assert diffs[0].diff_type == "missing_payment"
    assert diffs[0].severity == "high"


def test_extra_payment_medium():
    payments = [{"platform":"amazon","platform_order_id":"P1","amount":50.0}]
    diffs = OrderVsPaymentReconciler().reconcile([], payments)
    assert len(diffs) == 1
    assert diffs[0].diff_type == "extra_payment"
    assert diffs[0].severity == "medium"


def test_amount_mismatch_high():
    orders = [{"platform":"amazon","platform_order_id":"O1","amount":100.0,"sku":"A"}]
    payments = [{"platform":"amazon","platform_order_id":"O1","amount":99.0}]
    diffs = OrderVsPaymentReconciler().reconcile(orders, payments)
    assert len(diffs) == 1
    assert diffs[0].diff_type == "amount_mismatch"
    assert diffs[0].severity == "high"
