import json

from pipeline.report_failures import build_report


def write(folder, name, results):
    (folder / name).write_text(json.dumps({"results": results}))


def test_only_failures_are_listed(tmp_path):
    write(tmp_path, "run_results.json", [
        {"unique_id": "test.lumina.unique_users.abc", "status": "fail", "message": "Got 2 results"},
        {"unique_id": "test.lumina.good_test", "status": "pass", "message": None},
        {"unique_id": "model.lumina.later", "status": "skipped", "message": None}])
    write(tmp_path, "sources.json", [
        {"unique_id": "source.lumina.raw.events", "status": "error", "max_loaded_at": "2026-01-01"}])
    report = build_report(tmp_path)
    assert "unique_users**: Got 2 results" in report
    assert "Freshness of raw.events" in report
    assert "good_test" not in report and "later" not in report


def test_nothing_is_reported_when_all_pass_or_nothing_ran(tmp_path):
    assert build_report(tmp_path) == ""
    write(tmp_path, "run_results.json", [
        {"unique_id": "test.lumina.good_test", "status": "pass", "message": None}])
    assert build_report(tmp_path) == ""
