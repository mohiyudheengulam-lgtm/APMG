"""Synthetic evidence, PDF fidelity, and durable report recovery."""

import hashlib
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal
from threading import Barrier

import pymupdf
import pytest

from agent_on_duty.agent.react import AgentRun, RunStatus
from agent_on_duty.audit import actions, reports, store
from agent_on_duty.schemas import Decision, Finding, Flag, Recommendation, SourceRef
from test_post_decision_actions import RELIABLE_EVIDENCE, approve, confirm, db, retry, rows, save


LONG_LABEL = "Réception " + "Matériel 東京 " * 85 + "FIN.pdf"


def fixture_recommendation(*, source=LONG_LABEL):
    return Recommendation(package_id="SYN", findings=[
        Finding(flag=Flag.QUANTITY_MISMATCH, item_no="Łódź 001", expected=Decimal("0.0000"),
                actual=Decimal("99.123456789012345678901234567890"), amount=Decimal("0.00"),
                formula="Internal finding rationale",
                evidence=[SourceRef(document=source, page=12), SourceRef(document="Eintrag.pdf", page=2)]),
        Finding(flag=Flag.SURCHARGE, item_no="Part-" + "Z" * 160, amount=Decimal("-5.1200"),
                evidence=[SourceRef(document="Contrat.pdf", page=9)]),
        Finding(flag=Flag.MISSING_DOCUMENT, evidence=[SourceRef(document="SYN", page=1)]),
    ])


def save_report_evidence(db, rec=None):
    rec = rec or fixture_recommendation()
    run = AgentRun(package_id=rec.package_id, path="B", status=RunStatus.FINISHED, recommendation=rec)
    store.initialize_database(db, store.WORKSTATION)
    return store.RecommendationWriter(db, db.parent / "audit", kind=store.WORKSTATION).save(run, extra={
        "source": "app",
        "notes": ["Internal private note"],
        "submitted_values": {"invoice": {"document": "invoice-from-filename.pdf", "vendor": "Unverified vendor"}},
        "internal_path": str(db),
    }, evidence=RELIABLE_EVIDENCE)


def draft_action(db, vid=None):
    return next(row for row in rows(db, "actions") if row["action_type"] == reports.ACTION_TYPE
                and (vid is None or row["verification_id"] == vid))


def assert_unchanged_rejection(db):
    assert rows(db, "decisions")[0]["decision"] == Decision.REJECTED
    assert rows(db, "payment_ledger")[0]["outcome"] == "PAYMENT_BLOCKED"


def test_a14_exact_finding_projection():
    rec = fixture_recommendation()
    # Older or hand-written payloads may use JSON numbers. Decode those exactly too.
    raw = rec.model_dump_json().replace('"99.123456789012345678901234567890"', '99.123456789012345678901234567890')
    findings = reports.prepare_findings(raw, rec.package_id, rec.label)
    assert [f.flag for f in findings] == [f.flag for f in rec.findings]
    assert findings[0] == reports.ReportFinding(
        Flag.QUANTITY_MISMATCH, "Łódź 001", Decimal("0.0000"),
        Decimal("99.123456789012345678901234567890"), Decimal("0.00"),
        ((LONG_LABEL, 12), ("Eintrag.pdf", 2)),
    )
    assert str(findings[0].expected) == "0.0000"
    assert str(findings[0].amount) == "0.00"
    assert findings[1].expected is findings[1].actual is None
    assert str(findings[1].amount) == "-5.1200"
    assert findings[2].item_no is findings[2].amount is None
    assert not hasattr(findings[0], "formula")


def test_invalid_saved_recommendation_is_never_projected_as_empty():
    rec = fixture_recommendation()
    payload = json.loads(rec.model_dump_json())
    del payload["findings"][0]["evidence"]
    for raw in (json.dumps(payload), "{}", "{invalid"):
        with pytest.raises(reports.ReportError, match="invalid or unsafe"):
            reports.prepare_findings(raw, rec.package_id, rec.label)


@pytest.mark.parametrize("version", [1, 2])
def test_pdf_renderer_rejects_empty_drafts_and_revisions(version):
    with pytest.raises(reports.ReportError, match="invalid or unsafe"):
        reports.render_pdf("DR-synthetic", version, ())


def test_a15_automatic_pdf_fidelity_and_determinism(db):
    rec = fixture_recommendation()
    # Add enough findings to exercise wrapping, headers and pagination.
    rec.findings.extend(rec.findings[1:] * 8)
    vid = save_report_evidence(db, rec)
    decision, outcomes = actions.decide_and_run(db, vid, Decision.REJECTED, "Private manager",
                                               role="manager", reason="Internal rejection rationale")
    assert {row["status"] for row in outcomes} == {"DONE"}
    assert_unchanged_rejection(db)
    report, = rows(db, "report_versions")
    action = draft_action(db)
    assert report["version"] == 1
    assert report["verification_id"] == vid and report["action_id"] == action["id"]
    assert (report["decision"], report["decision_reviewer"], report["decision_role"]) == (
        "REJECTED", "Private manager", "manager",
    )
    assert report["decision_timestamp"] == decision.timestamp.isoformat()
    path = db.parent / report["output_ref"]
    assert path.name == f"{report['report_id']}-v1.pdf"
    assert action["output_ref"] == report["output_ref"]
    content = path.read_bytes()
    assert hashlib.sha256(content).hexdigest() == report["sha256"]
    findings = reports.prepare_findings(rec.model_dump_json(), rec.package_id, rec.label)
    assert reports.render_pdf(report["report_id"], 1, findings) == content
    with pymupdf.open(stream=content) as pdf:
        assert pdf.page_count > 2
        assert pdf.xref_get_key(-1, "ID")[0] == "null"
        assert not pdf.metadata["creationDate"] and not pdf.metadata["modDate"]
        pages = [page.get_text() for page in pdf]
        for i, text in enumerate(pages, 1):
            assert f"Page {i}" in text and "Approval is recorded separately in the manager workflow." in text
    combined = "\n".join(pages)
    assert combined.count("Source:") == sum(len(finding.evidence) for finding in rec.findings)
    assert combined.count("Missing document") == 9
    assert combined.count("Matériel") == combined.count("東京") == 85
    assert "Z" * 160 in "".join(combined.split())
    for value in ("Łódź 001", "FIN.pdf (page 12)", "Eintrag.pdf (page 2)", "99.123456789012345678901234567890",
                  "Expected: 0.0000", "Discrepancy impact: 0.00", "Actual: Not recorded",
                  "Currency is unverified", "Supplier identifier: Unverified", "Invoice number: Unverified",
                  "Purchase order number: Unverified"):
        assert value in combined
    for private in ("Internal", "Private manager", "invoice-from-filename", "Unverified vendor", str(db.parent), "EUR"):
        assert private not in combined
    assert retry(db, action) == action  # A lost response reads the completed version.
    assert actions.run_pending_actions(db, vid) == outcomes
    assert rows(db, "report_versions") == [report]
    assert sorted(p.name for p in path.parent.iterdir()) == [path.name]
    print(f"Synthetic PDF: {path} (SHA-256 {report['sha256']}, {len(pages)} pages)")


def test_business_punctuation_survives_pdf_and_revision(db):
    from test_report_revisions import prepare, publish, request

    rec = fixture_recommendation(source="MSA §4.2")
    rec.findings[0].item_no = "10/20"
    rec.findings[1].item_no = "Part #12: Type A; Revision 2"
    vid = save_report_evidence(db, rec)
    _, outcomes = actions.decide_and_run(db, vid, Decision.REJECTED, "Manager", role="manager")
    assert all(action["status"] == "DONE" for action in outcomes)
    original = reports.current_report(db, vid)
    request(db, vid, original)
    proposal = prepare(db, vid, original)["proposal"]["id"]
    publish(db, vid, original, proposal)
    for version in sorted(rows(db, "report_versions"), key=lambda row: row["version"]):
        content = (db.parent / version["output_ref"]).read_bytes()
        assert hashlib.sha256(content).hexdigest() == version["sha256"]
        with pymupdf.open(stream=content) as pdf:
            text = "\n".join(page.get_text() for page in pdf)
        for label in ("10/20", "MSA §4.2", "Part #12: Type A; Revision 2"):
            assert label in text
    assert [r["version"] for r in rows(db, "report_versions")] == [1, 2]


@pytest.mark.parametrize(("label", "error"), [
    (r"C:\private\invoice.pdf", reports.INVALID_EVIDENCE),
    ("Invoice\nprivate note.pdf", reports.INVALID_EVIDENCE),
    ("Receipt\u05d0.pdf", reports.UNSUPPORTED_TEXT),
])
def test_bad_finding_stops_draft_without_affecting_block(db, label, error):
    vid = save_report_evidence(db, fixture_recommendation(source=label))
    actions.decide_and_run(db, vid, Decision.REJECTED, "Manager", role="manager")
    assert draft_action(db)["error"] == error
    assert draft_action(db)["status"] == "FAILED"
    assert not rows(db, "report_versions")
    assert not (db.parent / "reports").exists()
    assert_unchanged_rejection(db)


@pytest.mark.parametrize("stage", ["render_pdf", "_publish"])
def test_report_failure_is_retryable(db, monkeypatch, stage):
    vid = save(db, flagged=True)

    def fail(*args):
        if stage == "render_pdf":
            raise pymupdf.mupdf.FzErrorArgument("Private rendering detail")
        raise OSError("Private local path")

    with monkeypatch.context() as ctx:
        ctx.setattr(reports, stage, fail)
        actions.decide_and_run(db, vid, Decision.REJECTED, "Manager", role="manager")
    action = draft_action(db)
    assert (action["status"], action["error"], action["attempt_count"]) == ("FAILED", reports.WRITE_ERROR, 1)
    assert_unchanged_rejection(db)
    assert not rows(db, "report_versions")
    assert retry(db, action, reviewer="Recovery manager")["status"] == "DONE"
    assert draft_action(db)["attempt_count"] == 2
    assert rows(db, "report_versions")[0]["decision_reviewer"] == "Manager"
    assert any(event["actor"] == "Recovery manager" for event in rows(db, "workflow_events"))


@pytest.mark.parametrize("table", ["report_versions", "workflow_events"])
def test_report_recovers_published_file_after_database_rollback(db, monkeypatch, table):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    action = draft_action(db)
    connect = store.connect

    def fail_report_insert(path):
        con = connect(path)
        predicate = "WHEN NEW.action_id = " + "'" + action["id"] + "'"
        con.execute(f"CREATE TEMP TRIGGER fail_report BEFORE INSERT ON {table} {predicate} "
                    "BEGIN SELECT RAISE(ABORT, 'synthetic database failure'); END")
        return con

    with monkeypatch.context() as ctx:
        ctx.setattr(store, "connect", fail_report_insert)
        with pytest.raises(sqlite3.IntegrityError, match="synthetic database failure"):
            actions.run_pending_actions(db, vid)
    assert_unchanged_rejection(db)
    assert not rows(db, "report_versions")
    assert draft_action(db) == action
    pdf, = (db.parent / "reports").glob("*.pdf")
    before = pdf.stat().st_mtime_ns, pdf.read_bytes()
    assert retry(db, action)["status"] == "DONE"
    assert (pdf.stat().st_mtime_ns, pdf.read_bytes()) == before
    assert sum(e["event_type"] == "ACTION_OUTCOME" for e in rows(db, "workflow_events")) == 2


@pytest.mark.parametrize("change", ["conflicting-pending", "corrupt-done", "missing-done"])
def test_conflicting_or_unavailable_artifact_fails_closed(db, change):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    action = draft_action(db)
    _, _, path = reports._coordinates(db, action["id"])
    if change == "conflicting-pending":
        path.parent.mkdir()
        path.write_bytes(b"conflicting evidence")
        result = retry(db, action)
        assert (result["status"], result["error"]) == ("FAILED", reports.ARTIFACT_CONFLICT)
        assert path.read_bytes() == b"conflicting evidence"
        assert not rows(db, "report_versions")
    else:
        assert retry(db, action)["status"] == "DONE"
        if change == "corrupt-done":
            path.write_bytes(b"damaged")
        else:
            path.unlink()
        for operation in (lambda: retry(db, action), lambda: actions.run_pending_actions(db, vid)):
            with pytest.raises(reports.ReportError, match="completed draft is missing"):
                operation()
        if change == "corrupt-done":
            assert path.read_bytes() == b"damaged"
        else:
            assert not path.exists()
        assert draft_action(db)["attempt_count"] == 1
        assert len(rows(db, "report_versions")) == 1


def test_concurrent_manager_retries_publish_one_version(db, monkeypatch):
    vid = save(db, flagged=True)
    approve(db, vid, Decision.REJECTED)
    action = draft_action(db)
    barrier = Barrier(2)
    connect = store.connect

    def connected(path):
        connection = connect(path)
        barrier.wait(timeout=15)
        return connection

    with monkeypatch.context() as ctx, ThreadPoolExecutor(max_workers=2) as pool:
        ctx.setattr(store, "connect", connected)
        first = pool.submit(retry, db, action)
        second = pool.submit(retry, db, action)
        assert first.result(timeout=30) == second.result(timeout=30)
    assert len(rows(db, "report_versions")) == 1
    assert sum(e["event_type"] == "ACTION_OUTCOME" for e in rows(db, "workflow_events")) == 1
    assert len(list((db.parent / "reports").iterdir())) == 1
    assert draft_action(db)["status"] == "DONE"


def test_migration_keeps_legacy_decisions_and_ignores_benchmark(db):
    benchmark = db.parent.parent / "bench" / db.name
    vid = save(benchmark, kind=store.BENCHMARK)
    with pytest.raises(ValueError, match="workstation"):
        store.approve(benchmark, vid, Decision.REJECTED, "Legacy manager", workflow_role="manager")
    with closing(sqlite3.connect(benchmark.as_uri() + "?mode=ro", uri=True)) as con:
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = 'report_versions'").fetchone() is None
    with pytest.raises(ValueError, match="workstation"):
        actions.run_pending_actions(benchmark, vid)
    db.parent.mkdir()
    with closing(sqlite3.connect(benchmark)) as source, closing(sqlite3.connect(db)) as destination:
        source.backup(destination)
    before = db.read_bytes()
    with pytest.raises(store.DatabaseIdentityError, match="location"):
        store.initialize_database(db, store.WORKSTATION)
    with pytest.raises(ValueError, match="workstation"):
        actions.run_pending_actions(db, vid)
    assert db.read_bytes() == before


def test_report_only_for_committed_workstation_rejection(db):
    pending = save(db)
    with pytest.raises(ValueError, match="sign-off"):
        actions.run_pending_actions(db, pending)
    authorized = save(db)
    actions.decide_and_run(db, authorized, Decision.APPROVED, "Manager",
                           role="manager", confirmation=confirm(authorized))
    actions.decide_and_run(db, save(db), Decision.OVERRIDDEN, "Manager",
                           role="manager", reason="Internal hold")
    assert not rows(db, "report_versions")
    assert not (db.parent / "reports").exists()


def test_pinned_input_and_version_metadata_are_immutable(db):
    vid = save(db, flagged=True)
    actions.decide_and_run(db, vid, Decision.REJECTED, "Manager", role="manager")
    statements = [
        ("UPDATE verifications SET recommendation_json = '{}' ", "recommendation is immutable"),
        ("UPDATE report_versions SET sha256 = 'bad'", "versions are immutable"),
        ("DELETE FROM report_versions", "versions are immutable"),
        ("INSERT OR REPLACE INTO report_versions SELECT * FROM report_versions", "already recorded"),
    ]
    with closing(store.connect(db)) as con, con:
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
        for statement, error in statements:
            with pytest.raises(sqlite3.IntegrityError, match=error):
                con.execute(statement)


def test_legacy_action_key_cannot_supply_a_path(db):
    _, reference, path = reports._coordinates(db, r"C:\private\..\outside.pdf")
    assert path.parent == db.parent.resolve() / "reports"
    assert reference == f"reports/{path.name}"
    assert "private" not in reference and "outside" not in reference
