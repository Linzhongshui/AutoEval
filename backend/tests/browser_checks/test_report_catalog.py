from urllib.parse import urlsplit

from playwright.sync_api import expect


def test_catalog_scores_and_history_actions(browser_page):
    page, url, _ = browser_page
    records = []
    for key, successful, expected, accuracy, evidence, validity in [
        ("failed", 0, 5, None, "verified", "partial"),
        ("complete", 5, 5, None, "verified", "complete"),
        ("empty", 0, 0, None, "verified", "partial"),
        ("zero", 2, 5, 0, "verified", "partial"),
        ("missing", 5, 5, 80, "missing", "complete"),
    ]:
        records.append({
            "id": key, "run_id": f"task-{key}", "task_type": "accuracy", "dataset_key": "DeepSWE",
            "remote_model": "test-model", "evidence_status": evidence, "validity": validity,
            "review_status": "pending", "analysis_status": "queued",
            "created_at": "2026-11-30T00:00:00Z",
            "summary": {
                "successful_samples": successful, "expected_samples": expected,
                "executed_attempts": expected, "failed_samples": expected - successful,
                "missing_samples": 0, "accuracy": accuracy, "subset_scope": None,
            },
        })
    decisions = []

    def respond(route):
        request = route.request
        path = urlsplit(request.url).path
        if request.method == "POST":
            assert path.endswith("/reports/complete/review")
            decision = request.post_data_json["decision"]
            decisions.append(decision)
            records[1]["review_status"] = {"approve": "approved", "revoke": "revoked"}[decision]
            return route.fulfill(json={"data": records[1]})
        if path.endswith("/reports"):
            return route.fulfill(json={"data": records, "total": len(records), "next_offset": None})
        return route.fulfill(json={"data": {"evaluation_enabled": True}})

    page.route("**/api/autoeval/v1/**", respond)
    page.goto(url + "/#reports")
    rows = page.locator(".reports-table tbody tr")
    expect(rows).to_have_count(5)
    expect(rows.locator(".report-model small")).to_have_text(["DeepSWE"] * 5)
    expect(rows.locator(".report-coverage > span")).to_have_text(
        ["成功 0/5", "成功 5/5", "成功 0/0", "成功 2/5", "成功 5/5"]
    )
    expect(rows.locator(".report-accuracy")).to_have_text(["—", "—", "—", "0%仅成功样本", "—"])
    expect(rows.last).to_contain_text("原始证据暂不可用")

    for row, reason in [(rows.first, "仅完整报告"), (rows.last, "原始证据不可用")]:
        trigger = row.get_by_role("button", name="更多")
        trigger.press("Enter")
        menu = page.get_by_role("menu")
        expect(menu).to_be_in_viewport()
        expect(menu).to_contain_text(reason)
        item = menu.get_by_role("menuitem")
        expect(item).to_be_disabled()
        expect(item).to_be_focused()
        item.press("Enter")
        page.keyboard.press("Escape")
        expect(menu).to_have_count(0)
        expect(trigger).to_be_focused()
    assert decisions == []

    complete = rows.nth(1)
    trigger = complete.get_by_role("button", name="更多")
    for action, state in [("录入为有效历史", "已录入有效历史"), ("撤销有效历史", "已撤销")]:
        trigger.press("Space")
        item = page.get_by_role("menuitem", name=action)
        expect(item).to_be_focused()
        item.press("Enter")
        expect(complete.locator(".badge")).to_have_text(state)
        expect(trigger).to_be_focused()
    assert decisions == ["approve", "revoke"]
