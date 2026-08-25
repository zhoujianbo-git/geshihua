from business.reconcile.ad_roas import AdRoasReconciler


def test_roas_loss_high():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":30.0}],
    )
    assert len(diffs) == 1
    assert diffs[0].severity == "high"
    assert diffs[0].detail["roas"] == 0.3


def test_roas_medium():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":150.0}],
    )
    assert len(diffs) == 1
    assert diffs[0].severity == "medium"


def test_roas_normal_no_diff():
    diffs = AdRoasReconciler().reconcile(
        [{"sku":"A","spend":100.0}],
        [{"sku":"A","amount":600.0}],
    )
    assert diffs == []
