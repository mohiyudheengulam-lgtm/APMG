"""Local HTTP API for the Next.js UI (web/). Wraps the pipeline; adds no new decision paths.

    uv run uvicorn agent_on_duty.api:app --port 8000

Verifications run one at a time on a single worker thread (Ollama is used sequentially, as in the benchmark).
Final decisions are still written only by audit.store.approve().
"""

import csv
import json
import queue
import re
import shutil
import sqlite3
import threading
import uuid
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError

import tempfile

from agent_on_duty import chat, contracts, pipeline
from agent_on_duty.extraction.check import check_package
from agent_on_duty.extraction.extract import extract_package
from agent_on_duty.audit import actions, communication, reports, revisions, store, workflow as workflow_state
from agent_on_duty.audit.store import RecommendationWriter, list_verifications
from agent_on_duty.schemas import Decision

from agent_on_duty.paths import INDEX, PACKAGES, RESULTS, UPLOADS, WEB_BUILD

APP_DIR = RESULTS / "app"
SAFE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")

app = FastAPI(title="Agent On Duty API")


@app.exception_handler(store.DatabaseIdentityError)
def database_identity_error(_request, exc):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


# ------------------------------------------------------------------ helpers

def _safe(name: str) -> str:
    if not SAFE.match(name) or name.startswith("."):
        raise HTTPException(400, f"invalid name: {name}")
    return name


def _source_dir(source: str) -> Path:
    if source == "app":
        if (APP_DIR / "manifest.json").exists():
            raise store.DatabaseIdentityError("The workstation location contains a benchmark manifest.")
        return APP_DIR
    d = store.benchmark_directory(RESULTS, _safe(source))
    if not (d / "aod.sqlite").is_file():
        raise HTTPException(404, f"unknown source {source}")
    return d


def _source_kind(source: str) -> store.DatabaseKind:
    return store.WORKSTATION if source == "app" else store.BENCHMARK


def _package_dir(pkg: str) -> Path:
    for base in (PACKAGES, UPLOADS):
        if (base / _safe(pkg)).is_dir():
            return base / pkg
    raise HTTPException(404, f"unknown package {pkg}")


def _audit(path: str, verification_id: str | None = None) -> dict:
    try:
        record = json.loads(Path(path).read_bytes())
        if not isinstance(record, dict):
            return {}
        if verification_id is not None and record.get("verification_id", verification_id) != verification_id:
            return {}
        return record
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def _rows(source: str) -> list[dict]:
    db = _source_dir(source) / "aod.sqlite"
    if not db.exists():
        return []
    out = []
    for r in list_verifications(db, kind=_source_kind(source)):
        a = _audit(r["audit_path"], r["id"])
        findings = a.get("findings") or []
        out.append({
            "id": r["id"], "package_id": r["package_id"], "path": r["path"], "created_at": r["created_at"],
            "run_status": r["run_status"], "recommendation": r["recommendation"],
            "evidence_status": store.read_verdict(r.get("evidence_verdict")).status if source == "app" else None,
            "flags": [] if not r["recommendation"] or r["recommendation"] == "NO_DISCREPANCY" else r["recommendation"].split(","),
            "review_state": r["review_state"], "decision": r["decision"], "reviewer": r["reviewer"],
            "decided_at": r["decided_at"], "override_reason": r["override_reason"],
            "impact_eur": float(sum((Decimal(str(f.get("amount") or 0)) for f in findings), Decimal(0))),
            "seconds": a.get("seconds_total"), "prompt_tokens": a.get("prompt_tokens_total"),
            "steps": len(a.get("steps") or []), "invalid_tool_calls": a.get("invalid_tool_calls"), "run": a.get("run"),
        })
    return out


# ------------------------------------------------------------------ read endpoints

@app.get("/api/sources")
def sources():
    out = [{"id": "app", "label": "This workstation"}]
    out += [{"id": d.name, "label": f"Benchmark · {d.name}"} for d in store.benchmark_directories(RESULTS)
            if (d / "aod.sqlite").is_file()]
    return out


@app.get("/api/verifications")
def verifications(source: str = "app"):
    return _rows(source)


@app.get("/api/overview")
def overview(source: str = "app"):
    rows = _rows(source)
    flags: dict[str, int] = {}
    for r in rows:
        for f in r["flags"]:
            flags[f] = flags.get(f, 0) + 1
    secs = sorted(r["seconds"] for r in rows if r["seconds"] is not None)
    pending = [r for r in rows if r["review_state"] == "PENDING_REVIEW"]
    by_day: dict[str, int] = {}
    for r in rows:
        by_day[r["created_at"][:10]] = by_day.get(r["created_at"][:10], 0) + 1
    return {
        "total": len(rows),
        "packages": len({r["package_id"] for r in rows}),
        "pending": len(pending),
        "pending_flagged": sum(bool(r["flags"]) for r in pending),
        "flagged": sum(bool(r["flags"]) for r in rows),
        "no_result": sum(r["recommendation"] is None for r in rows),
        "clean": sum(r["recommendation"] == "NO_DISCREPANCY" for r in rows),
        "reviewed": sum(r["review_state"] == "REVIEWED" for r in rows),
        "overrides": sum(r["decision"] == "OVERRIDDEN" for r in rows),
        "impact_eur": sum(r["impact_eur"] for r in rows),
        "median_seconds": secs[len(secs) // 2] if secs else None,
        "flags": flags,
        "by_path": {p: sum(r["path"] == p for r in rows) for p in ("A", "B")},
        "by_day": by_day,
    }


@app.get("/api/verifications/{vid}")
def verification(vid: str, source: str = "app"):
    db = _source_dir(source) / "aod.sqlite"
    if not db.is_file():
        raise HTTPException(404)
    row = next((r for r in list_verifications(db, kind=_source_kind(source)) if r["id"] == _safe(vid)), None)
    if row is None:
        raise HTTPException(404)
    audit = _audit(row["audit_path"], vid)
    gt_file = None
    if row["package_id"]:
        try:
            gt_file = _package_dir(row["package_id"]) / "ground_truth.json"
        except HTTPException as exc:
            if exc.status_code != 404:
                raise
            # The stored verification still exists when its original package is unavailable.
    expected = json.loads(gt_file.read_text())["expected_recommendation"] if gt_file and gt_file.exists() else None
    public_row = {k: v for k, v in row.items() if k not in ("audit_path", "recommendation_json")}
    return {"row": public_row, "audit": audit, "expected": expected}


class WorkflowActor(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    reviewer: str = Field(min_length=1)
    role: Literal["manager", "procurement"]


class ConfirmedPaymentIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    supplier: str = Field(min_length=1)
    invoice_number: str = Field(min_length=1)
    amount: str = Field(pattern=r"^[0-9]+(?:\.[0-9]+)?$")
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    evidence: str = Field(min_length=1)
    confirmed: Literal[True]

    def for_actor(self, vid: str, actor: WorkflowActor) -> actions.PaymentConfirmation:
        try:
            return actions.PaymentConfirmation(
                **self.model_dump(exclude={"amount", "confirmed"}), amount=Decimal(self.amount),
                verification_id=vid, actor=actor.reviewer, role=actor.role,
            )
        except ValidationError:
            raise HTTPException(422, "A positive confirmed payable amount and complete evidence are required.") from None


class DecisionIn(WorkflowActor):
    decision: Decision
    override_reason: str | None = None
    payment: ConfirmedPaymentIn | None = None


class ConfirmationIn(WorkflowActor):
    payment: ConfirmedPaymentIn


class ReportApprovalIn(WorkflowActor):
    report_id: str = Field(pattern=r"^DR-[0-9a-f]{32}$")
    version: int = Field(strict=True, gt=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    def report_target(self) -> tuple[str, int, str]:
        return self.report_id, self.version, self.sha256


class RevisionRequestIn(ReportApprovalIn):
    reason: str = Field(min_length=1, max_length=2000)


class RevisionProposalIn(ReportApprovalIn):
    proposal_id: int | None = Field(default=None, strict=True, gt=0)
    edits: revisions.RevisionEdits


class RevisionPublishIn(ReportApprovalIn):
    proposal_id: int = Field(strict=True, gt=0)


class ReportRecipientIn(ReportApprovalIn):
    recipient: str = Field(min_length=1, max_length=254)


class ConfirmRecipientIn(ReportRecipientIn):
    confirmed: StrictBool


class ExportedDraftIn(ReportRecipientIn):
    export_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ConfirmDispatchIn(ExportedDraftIn):
    confirmed: StrictBool
    dispatch_reference: str | None = Field(default=None, max_length=240)


def _workflow_db(vid: str | None, source: str, actor: WorkflowActor | None = None) -> Path:
    if vid is not None:
        _safe(vid)
    db = APP_DIR / "aod.sqlite"
    if source != "app":
        raise HTTPException(403, "Financial workflow operations require a workstation verification.")
    if actor is not None and actor.role != "manager":
        raise HTTPException(403, "A simulated manager is required for this operation.")
    if not db.is_file():
        raise HTTPException(404, "Verification not found.")
    if not store.is_workstation_db(db):
        try:
            store.initialize_database(db, store.WORKSTATION)
        except store.DatabaseIdentityError:
            raise HTTPException(403, "Financial workflow operations require an identified workstation database.") from None
        except sqlite3.Error:
            raise HTTPException(503, "Database operation interrupted. Refresh the stored state.") from None
    return db


@contextmanager
def _workflow_errors():
    try:
        yield
    except KeyError:
        raise HTTPException(404, "Verification or linked action not found.") from None
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise HTTPException(503, "Audit file error. Refresh the stored decision before continuing.") from None
    except sqlite3.Error:
        raise HTTPException(503, "Database operation interrupted. Refresh the stored state.") from None
    except ValidationError:
        raise HTTPException(409, "Stored workflow data requires review.") from None
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


def _safe_action_error(error):
    if error and error not in actions.PUBLIC_ACTION_ERRORS:
        return "The action could not be recorded. Review the local audit before retrying."
    return error


def _stored_workflow(db: Path, vid: str, *, detail=False):
    with closing(store.connect(db)) as con, con:
        con.execute("BEGIN")
        row = con.execute(
            """SELECT v.id, v.package_id, v.workflow_status, v.run_status, v.recommendation, v.review_state,
                      v.recommendation_json, v.evidence_verdict, d.decision, d.reviewer, d.timestamp AS decided_at,
                      d.override_reason, s.role,
                      EXISTS(SELECT 1 FROM payment_confirmations WHERE verification_id = v.id) AS confirmed
               FROM verifications v LEFT JOIN decisions d ON d.verification_id = v.id
               LEFT JOIN workflow_signoffs s ON s.verification_id = v.id WHERE v.id = ?""", (vid,),
        ).fetchone()
        if row is None:
            raise KeyError(vid)
        ledger = {r["action_id"]: dict(r) for r in con.execute(
            "SELECT action_id, outcome, amount, currency FROM payment_ledger WHERE verification_id = ?", (vid,),
        )}
        outcomes = []
        verdict = store.read_verdict(row["evidence_verdict"])
        can_approve = (workflow_state.can_approve(row["run_status"], row["recommendation"])
                       and verdict.status == "RELIABLE")
        decision_eligible = row["workflow_status"] == workflow_state.PENDING and not row["decision"]
        for action in store.list_actions(con, vid):
            error = _safe_action_error(action["error"])
            if action["action_type"] == reports.ACTION_TYPE and action["status"] == "DONE":
                try:
                    reports.require_valid_draft(con, db, action)
                except reports.ReportError as exc:
                    error = str(exc)
            retryable = (row["role"] == "manager" and action["status"] in ("PENDING", "FAILED")
                         and action["action_type"] in actions.SUPPORTED_ACTIONS
                         and (can_approve or action["action_type"] in ("BLOCK_PAYMENT", "HOLD_PAYMENT")))
            outcomes.append({"id": action["id"], "type": action["action_type"], "status": action["status"],
                             "attempt_count": action["attempt_count"], "error": error, "retryable": retryable,
                             "ledger": ledger.get(action["id"])})
        audit_sync_pending = con.execute(
            "SELECT 1 FROM decision_audit_sync_pending WHERE verification_id = ?", (vid,),
        ).fetchone()
        result = {"audit_sync_warning": store.AUDIT_SYNC_WARNING if audit_sync_pending else None,
                "decision": row["decision"], "reviewer": row["reviewer"], "reason": row["override_reason"],
                "evidence_verdict": verdict.model_dump(),
                "decision_eligible": decision_eligible,
                "approval_eligible": decision_eligible and can_approve,
                "incomplete_run": row["run_status"] in ("error", "step_limit"),
                "rejection_creates_report": decision_eligible and store.can_draft_rejection(row),
                "flagged": bool(row["recommendation"] and row["recommendation"] != "NO_DISCREPANCY"),
                "needs_confirmation": not row["confirmed"] and any(
                    a["retryable"] and a["type"] == "AUTHORIZE_PAYMENT" for a in outcomes),
                "actions": outcomes}

        if detail:
            result.update(id=row["id"], package_id=row["package_id"], status=row["workflow_status"],
                          decision_role=row["role"], decided_at=row["decided_at"], report=None)
            current = con.execute(
                "SELECT * FROM current_report_versions WHERE verification_id = ?", (vid,),
            ).fetchone()
            if current is not None:
                result["report"] = reports._review_record(con, current) | communication._state(con, current)
        return result


@app.get("/api/workflows")
def workflows(source: str = "app", status: str | None = None):
    db = APP_DIR / "aod.sqlite"
    if source == "app" and not db.exists() and not (db.parent / "manifest.json").exists():
        return []
    db = _workflow_db(None, source)
    if status is not None and status not in (*workflow_state.STATUSES, "unset"):
        raise HTTPException(422, "Unknown workflow status.")
    with _workflow_errors(), closing(store.connect(db)) as con:
        return [dict(row) for row in con.execute(
            """SELECT v.id, v.package_id, v.created_at, v.workflow_status AS status, d.decision,
                      EXISTS (SELECT 1 FROM actions a WHERE a.verification_id = v.id AND a.status = 'FAILED')
                          AS has_failure
               FROM verifications v LEFT JOIN decisions d ON d.verification_id = v.id
               WHERE ? IS NULL OR v.workflow_status IS ?
               ORDER BY v.created_at DESC, v.id""", (status, None if status == "unset" else status),
        )]


@app.get("/api/workflows/{vid}")
def workflow_detail(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return _stored_workflow(db, vid, detail=True)


@app.get("/api/workflows/{vid}/history")
def workflow_history(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors(), closing(store.connect(db)) as con, con:
        con.execute("BEGIN")
        if con.execute("SELECT 1 FROM verifications WHERE id = ?", (vid,)).fetchone() is None:
            raise KeyError(vid)
        return [dict(row) | {"error": _safe_action_error(row["error"])} for row in con.execute(
            """SELECT action_id, attempt, event_type, actor, role, created_at, outcome, error,
                      previous_status, new_status, reason, operation_ref
               FROM workflow_events WHERE verification_id = ? ORDER BY rowid""", (vid,),
        )]


@app.get("/api/verifications/{vid}/actions")
def workflow(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return _stored_workflow(db, vid)


@app.post("/api/verifications/{vid}/decision")
def decide(vid: str, body: DecisionIn, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        actions.decide_and_run(db, vid, body.decision, body.reviewer, role=body.role, reason=body.override_reason,
                               confirmation=body.payment.for_actor(vid, body) if body.payment else None)
        return _stored_workflow(db, vid)


@app.post("/api/verifications/{vid}/payment-confirmation")
def confirm_payment(vid: str, body: ConfirmationIn, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        actions.confirm_missing_payment(db, body.payment.for_actor(vid, body))
        return _stored_workflow(db, vid)


@app.post("/api/verifications/{vid}/actions/{action_id}/retry")
def retry(vid: str, action_id: str, body: WorkflowActor, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        actions.retry_action(db, vid, _safe(action_id), reviewer=body.reviewer, role=body.role)
        return _stored_workflow(db, vid)


@app.get("/api/verifications/{vid}/report")
def current_report(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return reports.current_report(db, vid)


@app.post("/api/verifications/{vid}/report/approval")
def approve_report(vid: str, body: ReportApprovalIn, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        return reports.approve_report(db, vid, body.report_id, body.version, body.sha256,
                                      reviewer=body.reviewer, role=body.role)


@app.get("/api/verifications/{vid}/report/preview", response_class=Response,
         responses={200: {"content": {"application/pdf": {}}}})
def preview_report(
    vid: str,
    report_id: Annotated[str, Query(pattern=r"^DR-[0-9a-f]{32}$")],
    version: Annotated[int, Query(gt=0)],
    sha256: Annotated[str, Query(pattern=r"^[0-9a-f]{64}$")],
    source: str = "app",
):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        pdf = reports.preview_report(db, vid, report_id, version, sha256)
        return Response(pdf, media_type="application/pdf", headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'inline; filename="{report_id}-v{version}.pdf"',
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "SAMEORIGIN",
        })


@app.get("/api/verifications/{vid}/report/revision")
def report_revision(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return revisions.revision_state(db, vid)


@app.post("/api/verifications/{vid}/report/revision/request")
def request_report_revision(vid: str, body: RevisionRequestIn, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        return revisions.request_revision(db, vid, body.report_target(), reviewer=body.reviewer,
                                          role=body.role, reason=body.reason)


@app.post("/api/verifications/{vid}/report/revision/proposal")
def prepare_report_revision(vid: str, body: RevisionProposalIn, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return revisions.prepare_revision(db, vid, body.report_target(), reviewer=body.reviewer, role=body.role,
                                          proposal_id=body.proposal_id, edits=body.edits)


@app.post("/api/verifications/{vid}/report/revision/publish")
def publish_report_revision(vid: str, body: RevisionPublishIn, source: str = "app"):
    db = _workflow_db(vid, source, body)
    with _workflow_errors():
        return revisions.publish_revision(db, vid, body.report_target(), reviewer=body.reviewer, role=body.role,
                                          proposal_id=body.proposal_id)


@app.get("/api/verifications/{vid}/report/communication")
def report_communication(vid: str, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return communication.communication_state(db, vid)


@app.post("/api/verifications/{vid}/report/communication/recipient")
def confirm_report_recipient(vid: str, body: ConfirmRecipientIn, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return communication.confirm_recipient(db, vid, body.report_target(), reviewer=body.reviewer,
                                               role=body.role, recipient=body.recipient, confirmed=body.confirmed)


@app.post("/api/verifications/{vid}/report/communication/export")
def export_report_email(vid: str, body: ReportRecipientIn, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return communication.export_email_draft(db, vid, body.report_target(), reviewer=body.reviewer,
                                                role=body.role, recipient=body.recipient)


@app.post("/api/verifications/{vid}/report/communication/download", response_class=Response,
          responses={200: {"content": {"message/rfc822": {}}}})
def download_report_email(vid: str, body: ExportedDraftIn, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        name, content = communication.download_email_draft(
            db, vid, body.report_target(), reviewer=body.reviewer, role=body.role,
            recipient=body.recipient, export_sha256=body.export_sha256,
        )
        return Response(content, media_type="message/rfc822", headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
        })


@app.post("/api/verifications/{vid}/report/communication/dispatch")
def confirm_report_dispatch(vid: str, body: ConfirmDispatchIn, source: str = "app"):
    db = _workflow_db(vid, source)
    with _workflow_errors():
        return communication.confirm_dispatch(
            db, vid, body.report_target(), reviewer=body.reviewer, role=body.role,
            recipient=body.recipient, export_sha256=body.export_sha256,
            confirmed=body.confirmed, dispatch_reference=body.dispatch_reference,
        )


# ------------------------------------------------------------------ packages

_LINK_CACHE: dict[str, tuple[tuple, dict]] = {}


def _info(pdir: Path) -> dict:
    """Linked library contracts and the extraction self-check; cached until the package files or the library change."""
    lib_state = tuple(sorted((f.parent.name, f.stat().st_mtime) for f in contracts.LIBRARY.glob("*/contract.json")))
    key = (tuple(sorted((f.name, f.stat().st_mtime) for f in pdir.glob("*.pdf"))), lib_state)
    hit = _LINK_CACHE.get(str(pdir))
    if hit and hit[0] == key:
        return hit[1]
    try:
        pkg = extract_package(pdir)
        check = check_package(pkg, pdir)
        out = {"contracts": [{"id": c.id, "kind": c.kind, "filename": c.filename, "number": c.number}
                             for c in pipeline.linked_contracts(pkg)],
               "extraction": {"status": check.status,
                              "problems": [f"{c.document}: {c.name} ({c.detail})" for c in check.problems]}}
    except Exception as e:  # unreadable upload: show it rather than failing the list
        out = {"contracts": [], "extraction": {"status": "uncertain", "problems": [f"could not read package: {e}"]}}
    _LINK_CACHE[str(pdir)] = (key, out)
    return out


@app.get("/api/packages")
def packages():
    out = []
    for base, kind in ((PACKAGES, "benchmark"), (UPLOADS, "upload")):
        if not base.exists():
            continue
        for p in sorted(base.iterdir()):
            if not p.is_dir() or not any(p.glob("*.pdf")):
                continue
            gt = json.loads((p / "ground_truth.json").read_text()) if (p / "ground_truth.json").exists() else {}
            out.append({"id": p.name, "kind": kind, "files": sorted(f.name for f in p.glob("*.pdf")),
                        "case_type": gt.get("case_type"), "vendor": gt.get("vendor"),
                        "expected": gt.get("expected_recommendation"), **_info(p),
                        "indexed": {path: (INDEX / path / p.name / "build.json").exists() for path in ("A", "B")}})
    return out


@app.post("/api/packages")
async def upload(name: str = Form(...), files: list[UploadFile] = File(...)):
    target = UPLOADS / _safe(name)
    if (PACKAGES / name).exists():
        raise HTTPException(400, "name clashes with a benchmark package")
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for f in files:
        fname = Path(f.filename or "").name
        if not fname.lower().endswith(".pdf"):
            continue
        (target / _safe(fname)).write_bytes(await f.read())
    for path in ("A", "B"):  # stale indexes from a previous upload under the same name
        shutil.rmtree(INDEX / path / name, ignore_errors=True)
    return {"id": name, "files": sorted(f.name for f in target.glob("*.pdf"))}


@app.get("/api/packages/{pkg}/files/{fname}")
def package_file(pkg: str, fname: str):
    """A package PDF, or a linked contract from the library (evidence often cites the MSA)."""
    f = _package_dir(pkg) / _safe(fname)
    if not f.exists():
        f = contracts.find_file(fname) or f
    if not f.exists() or f.suffix.lower() != ".pdf":
        raise HTTPException(404)
    return FileResponse(f, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{fname}"'})


# ------------------------------------------------------------------ verification jobs (single worker)

JOBS: dict[str, dict] = {}
QUEUE: "queue.Queue[str]" = queue.Queue()
LOCK = threading.Lock()


class JobIn(BaseModel):
    package: str
    path: str
    assisted: bool = True


class BatchIn(BaseModel):
    packages: list[str]
    paths: list[str] = ["A", "B"]
    assisted: bool = True


def _worker():
    while True:
        jid = QUEUE.get()
        job = JOBS[jid]
        try:
            pdir = _package_dir(job["package"])
            job.update(status="running", stage="Extracting documents & building index",
                       started_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            pipeline.prepare(pdir, job["path"], pipeline.workstation_index(INDEX),
                             source_pages=True)
            job["stage"] = "Agent verifying"

            def on_step(step):
                with LOCK:
                    job["steps"].append(asdict(step))

            writer = RecommendationWriter(APP_DIR / "aod.sqlite", APP_DIR / "audit", kind=store.WORKSTATION)
            run, vid = pipeline.verify(pdir, job["path"], INDEX, writer, extra={"source": "app"}, on_step=on_step,
                                       assisted=job.get("assisted", False))
            job.update(status="done", stage="Saved as PENDING_REVIEW", verification_id=vid,
                       recommendation=run.recommendation.label if run.recommendation else None, run_status=run.status.value)
        except Exception as e:  # surfaced to the UI
            job.update(status="error", stage="Failed", error=f"{type(e).__name__}: {e}")
        finally:
            QUEUE.task_done()


threading.Thread(target=_worker, daemon=True).start()


def _enqueue(package: str, path: str, assisted: bool) -> dict:
    if path not in ("A", "B"):
        raise HTTPException(400, "path must be A or B")
    _package_dir(package)
    store.initialize_database(APP_DIR / "aod.sqlite", store.WORKSTATION)
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = {"id": jid, "package": package, "path": path, "assisted": assisted, "status": "queued", "stage": "Queued",
                 "steps": [], "created_at": datetime.now(timezone.utc).isoformat(timespec="microseconds")}
    QUEUE.put(jid)
    return JOBS[jid]


@app.post("/api/jobs")
def create_job(body: JobIn):
    return _enqueue(body.package, body.path, body.assisted)


@app.post("/api/jobs/batch")
def create_batch(body: BatchIn):
    """Queue many verifications; the single worker runs them one after another (e.g. overnight)."""
    return [_enqueue(p, path, body.assisted) for p in body.packages for path in body.paths]


@app.get("/api/queue")
def queue_status():
    counts: dict[str, int] = {}
    for j in JOBS.values():
        counts[j["status"]] = counts.get(j["status"], 0) + 1
    return counts


@app.get("/api/jobs")
def jobs():
    return [dict(j, steps=[]) for j in sorted(JOBS.values(), key=lambda j: j["created_at"], reverse=True)[:60]]


@app.get("/api/jobs/{jid}")
def job(jid: str):
    if jid not in JOBS:
        raise HTTPException(404)
    with LOCK:
        return dict(JOBS[jid], steps=list(JOBS[jid]["steps"]))


# ------------------------------------------------------------------ chat mode

class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    verification_id: str | None = None
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)


def _chat_target(intent: chat.Intent, current: str | None, rows: list[dict]) -> dict | None:
    """The verification a message is about: named id, else the latest run of a named package, else the current one."""
    if intent.verification_id:
        return next((r for r in rows if r["id"] == intent.verification_id), None)
    if intent.package:
        return next((r for r in rows if r["package_id"] == intent.package), None)  # rows are newest first
    return next((r for r in rows if r["id"] == current), None)


def _chat_summary(row: dict) -> str:
    result = ("no discrepancy" if row["recommendation"] == "NO_DISCREPANCY" else
              "no valid result" if not row["recommendation"] else
              ", ".join(f.removeprefix("FLAGGED_").replace("_", " ").lower() for f in row["flags"]))
    state = f"decided: {row['decision']}" if row["decision"] else "waiting for a manager decision"
    return f"{row['package_id']} (Path {row['path']}, verification {row['id']}): {result}, {state}."


@app.post("/api/chat")
def chat_message(body: ChatIn):
    """Route one chat message onto the existing workflow. Decisions stay in the manager controls (DecisionForm)."""
    intent = chat.parse(body.message)
    if intent.kind == "help":
        return {"intent": "help", "reply": chat.HELP, "actions": [], "verification_id": body.verification_id}
    if intent.kind == "verify":
        try:
            job = _enqueue(intent.package, intent.path, intent.assisted)
        except HTTPException as exc:
            return {"intent": "verify", "reply": f"I could not start that: {exc.detail}.", "actions": [],
                    "verification_id": body.verification_id}
        mode = "assisted mode" if intent.assisted else "research mode"
        return {"intent": "verify", "verification_id": None, "actions": [{"type": "job", "job_id": job["id"]}],
                "reply": f"Starting {intent.package} with Path {intent.path} "
                         f"({'OKF' if intent.path == 'B' else 'vector RAG'}, {mode}). "
                         "This takes a minute or two on this laptop; I will show each agent step."}
    rows = _rows("app")
    if intent.kind == "pending":
        pending = [r for r in rows if r["review_state"] == "PENDING_REVIEW"]
        items = [{k: r[k] for k in ("id", "package_id", "path", "recommendation", "flags", "impact_eur")} for r in pending]
        reply = (f"{len(pending)} verification(s) wait for a manager decision. Pick one to talk about it."
                 if pending else "Nothing is waiting for a decision.")
        return {"intent": "pending", "reply": reply, "actions": [{"type": "list", "items": items[:12]}],
                "verification_id": body.verification_id}
    row = _chat_target(intent, body.verification_id, rows)
    if row is None:
        named = intent.verification_id or intent.package
        reply = (f"I found no verification for {named} on this workstation. Say \"verify {named}\" to run one."
                 if intent.package else f"I found no verification {named}." if named else
                 "Which verification do you mean? Start one (\"verify PKG-003\") or ask \"what is pending?\".")
        return {"intent": intent.kind, "reply": reply, "actions": [], "verification_id": body.verification_id}
    if intent.kind == "show":
        return {"intent": "show", "reply": _chat_summary(row) + " Ask me anything about it.",
                "actions": [{"type": "verification", "verification_id": row["id"]}], "verification_id": row["id"]}
    if intent.kind in ("decide", "email"):
        reply = ("Here are the manager controls. Every decision needs a manager and, for flagged results, a written reason."
                 if intent.kind == "decide" else
                 "Supplier communication follows a rejection: approve the report, confirm the recipient and export the "
                 "email draft below. You send it from your own mail program; the agent never sends email.")
        action = {"type": "decision", "verification_id": row["id"]}
        if intent.decision:
            action["decision"] = intent.decision
        return {"intent": intent.kind, "reply": _chat_summary(row) + " " + reply, "actions": [action],
                "verification_id": row["id"]}
    db = APP_DIR / "aod.sqlite"
    detail = verification(row["id"])
    with closing(store.connect(db)) as con:
        status = workflow_state.status(con, row["id"])
    try:
        report = reports.current_report_text(db, row["id"])
    except reports.ReportError:
        report = None
    context = chat.case_file(row, detail["audit"], status, report)
    try:
        result = chat.answer(body.message, context, [t.model_dump() for t in body.history])
    except Exception as exc:  # Ollama down or model missing: say so in the chat instead of failing the request
        return {"intent": "question", "verification_id": row["id"], "actions": [],
                "reply": f"The local model is not reachable ({type(exc).__name__}). Start Ollama and ask again."}
    return {"intent": "question", "reply": result.text, "verification_id": row["id"], "actions": [],
            "grounding": {"report": report is not None, "seconds": result.seconds, "prompt_tokens": result.prompt_tokens}}


# ------------------------------------------------------------------ benchmark results

@app.get("/api/benchmarks")
def benchmarks():
    return [d.name for d in store.benchmark_directories(RESULTS)
            if (d / "aod.sqlite").is_file() and (d / "summary.json").is_file()]


@app.get("/api/benchmarks/{tag}")
def benchmark(tag: str):
    d = store.benchmark_directory(RESULTS, _safe(tag))
    if not (d / "aod.sqlite").is_file() or not (d / "summary.json").is_file():
        raise HTTPException(404)
    runs = list(csv.DictReader((d / "runs.csv").open())) if (d / "runs.csv").exists() else []
    manifest = json.loads((d / "manifest.json").read_text()) if (d / "manifest.json").exists() else {}
    return {"summary": json.loads((d / "summary.json").read_text()), "runs": runs, "manifest": manifest}


# ------------------------------------------------------------------ contract library

class ContractPatch(BaseModel):
    match_terms: list[str]


def _contract_json(c: contracts.Contract, pkgs: list[dict] | None = None) -> dict:
    d = json.loads(c.model_dump_json())
    if pkgs is not None:
        d["packages"] = [p["id"] for p in pkgs if any(x["id"] == c.id for x in p.get("contracts", []))]
    return d


@app.get("/api/contracts")
def list_contracts():
    pkgs = packages()
    return [_contract_json(c, pkgs) for c in contracts.all_contracts()]


@app.post("/api/contracts")
async def add_contract(file: UploadFile = File(...), match_terms: str = Form("")):
    """Add a partner MSA or the purchasing guideline. Match terms: comma-separated; empty = auto-detect."""
    name = _safe(Path(file.filename or "contract.pdf").name)
    if not name.lower().endswith(".pdf"):
        raise HTTPException(400, "PDF files only")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / name
        src.write_bytes(await file.read())
        terms = [t.strip() for t in match_terms.split(",") if t.strip()] or None
        try:
            c = contracts.add(src, filename=name, match_terms=terms)
        except ValueError as e:
            raise HTTPException(400, str(e))
    for path in ("A", "B"):
        shutil.rmtree(INDEX / path / "contracts" / c.id, ignore_errors=True)
    return _contract_json(c, packages())


@app.patch("/api/contracts/{cid}")
def edit_contract(cid: str, body: ContractPatch):
    c = contracts.get(_safe(cid))
    if c is None:
        raise HTTPException(404)
    c.match_terms = [t.strip() for t in body.match_terms if t.strip()]
    contracts.save(c)
    return _contract_json(c, packages())


@app.delete("/api/contracts/{cid}")
def delete_contract(cid: str):
    if contracts.get(_safe(cid)) is None:
        raise HTTPException(404)
    contracts.remove(cid, index_root=INDEX)
    return {"deleted": cid}


@app.get("/api/contracts/{cid}/file")
def contract_file(cid: str):
    c = contracts.get(_safe(cid))
    if c is None:
        raise HTTPException(404)
    return FileResponse(c.pdf(), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{c.filename}"'})


# ------------------------------------------------------------------ prebuilt web app (single-process mode)

if (WEB_BUILD / "index.html").exists():
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=WEB_BUILD, html=True), name="web")  # after all /api routes
