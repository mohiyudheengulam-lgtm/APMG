"use client";

import { useEffect, useRef, useState } from "react";
import { when } from "@/lib/format";
import { api, ApiError, useApi, workflowLabels } from "@/lib/api";
import { ReportReview } from "./report-review";
import { useWorkflowRole } from "./shell";

const choices = {
  APPROVED: "Approve — authorize payment",
  REJECTED: "Reject — block payment and request a report",
  OVERRIDDEN: "Override — hold for internal review",
} as const;
type Decision = keyof typeof choices;

const evidenceReasons: Record<string, string> = {
  EVIDENCE_VERDICT_MISSING: "No evidence assessment is available.",
  RECOMMENDATION_MISSING: "The verification has no recommendation.",
  REQUIRED_RECORD_MISSING: "A required record is missing, ambiguous or incomplete.",
  REQUIRED_SUBMISSION_UNVERIFIED: "The submitted document does not match the assessed record.",
  EXTRACTION_CHECK_FAILED: "A document extraction check failed.",
  OCR_METADATA_MISSING: "OCR metadata is missing.",
  NONCRITICAL_OCR_LOSS: "OCR loss is outside the evidence used for this decision.",
  REQUIRED_OCR_LOSS: "OCR could not read required evidence.",
  OCR_RELEVANCE_UNCERTAIN: "The unread page may contain required evidence.",
  OCR_STRUCTURED_VALUES_UNVERIFIED: "OCR text could not be reconciled with structured document values.",
  OCR_STATUS_UNKNOWN: "The page OCR outcome is unknown.",
  REQUIRED_PAGE_EVIDENCE_MISSING: "The required document has no readable page evidence.",
  FINDING_SUPPORT_UNVERIFIED: "A finding citation could not be verified.",
  CLAUSE_SUPPORT_UNVERIFIED: "A contract citation could not be verified.",
  REQUIRED_CONTRACT_AMBIGUOUS: "More than one linked agreement may apply to the surcharge.",
  REQUIRED_CONTRACT_UNVERIFIED: "The applicable surcharge evidence could not be verified.",
};

const actionNames: Record<string, string> = {
  AUTHORIZE_PAYMENT: "Local payment authorization",
  BLOCK_PAYMENT: "Payment block",
  HOLD_PAYMENT: "Payment hold for internal review",
  DRAFT_DISCREPANCY_REPORT: "Discrepancy report draft",
};
type Outcome = { id: string; type: string; status: string; attempt_count: number; retryable: boolean; error: string | null;
  ledger: { outcome: string; amount: string | null; currency: string | null } | null };
type Event = {
  action_id: string; attempt: number; event_type: string; actor: string; role: string;
  created_at: string; previous_status: string | null; new_status: string | null;
  reason: string | null; error: string | null;
};
type Workflow = {
  audit_sync_warning: string | null;
  status: string | null;
  report: { revision_pending: boolean; eligible: boolean; export: object | null; recipient: object | null } | null;
  decision: Decision | null; reviewer: string | null; reason: string | null; flagged: boolean;
  evidence_verdict: { status: "RELIABLE" | "UNCERTAIN" | "UNRELIABLE";
    reasons: { code: string; document: string | null; page: number | null }[] };
  decision_eligible: boolean; approval_eligible: boolean; incomplete_run: boolean;
  rejection_creates_report: boolean; needs_confirmation: boolean; actions: Outcome[];
};
type Props = { id: string; source: string; onDone: () => void; onFeedback?: (message: string) => void;
  initialDecision?: Decision };
const emptyPayment = { supplier: "", invoice_number: "", amount: "", currency: "", evidence: "" };
const paymentFields = {
  supplier: "Confirmed supplier", invoice_number: "Confirmed invoice number",
  amount: "Payable amount", currency: "Currency (3-letter code)", evidence: "Evidence reference",
};
const inputClass = "block w-full rounded-xl border border-line bg-white px-3 py-2 text-sm";
const buttonClass = "btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50";

export function DecisionForm({ id, source, onDone, onFeedback, initialDecision }: Props) {
  const role = useWorkflowRole();
  if (source !== "app") return <p className="text-sm text-ink-2">Benchmark evidence and decisions are available for inspection.</p>;
  return <WorkflowPanel key={id + ":" + role} id={id} role={role} onDone={onDone} onFeedback={onFeedback}
    initialDecision={initialDecision} />;
}

function WorkflowPanel({ id, role, onDone, onFeedback, initialDecision }: Omit<Props, "source"> & { role: string }) {
  const base = `/api/verifications/${encodeURIComponent(id)}`;
  const readUrl = `/api/workflows/${encodeURIComponent(id)}`;
  const history = useApi<Event[]>(readUrl + "/history");
  const [workflow, setWorkflow] = useState<Workflow>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const submitting = useRef(false);
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [reviewer, setReviewer] = useState("");
  const [selectedDecision, setDecision] = useState<Decision | null>(initialDecision ?? null);
  const [reason, setReason] = useState("");
  const [payment, setPayment] = useState(emptyPayment);
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    let active = true;
    api<Workflow>(readUrl).then(
      (stored) => { if (active) { setWorkflow(stored); setError(""); } },
      () => { if (active) setError("Could not load the stored decision and actions."); },
    );
    return () => { active = false; };
  }, [readUrl, refresh]);

  async function submit(path: string, fields: Record<string, unknown> = {}) {
    if (submitting.current) return;
    submitting.current = true;
    setBusy(true);
    setError("");
    setNotice("");
    onFeedback?.("");
    const actor = reviewer.trim();

    try {
      try {
        await api(base + path, {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reviewer: actor, role, ...fields }),
        });
      } catch (e) {
        const requestError = e instanceof Error ? e.message : "The request was interrupted.";
        setError(requestError);
        onFeedback?.(requestError);
        try {
          const stored = await api<Workflow>(readUrl, { cache: "no-store" });
          setWorkflow(stored);
          const uncertain = !(e instanceof ApiError) || e.status === 503;
          if (path === "/decision" && uncertain && !workflow?.decision &&
              stored.decision === fields.decision && stored.reviewer === actor &&
              stored.reason === fields.override_reason) {
            setError("");
            const recovered = "The response was interrupted. The recorded decision was recovered from the saved workflow.";
            setNotice(recovered);
            onFeedback?.(recovered);
          }
        } catch {
          setWorkflow(undefined);
          setError(requestError + " Refresh the stored state before submitting again.");
        }
        return;
      }

      try {
        setWorkflow(await api<Workflow>(readUrl, { cache: "no-store" }));
      } catch {
        const refreshWarning = "The operation was recorded. Refresh to see the stored outcomes before continuing.";
        setWorkflow(undefined);
        setError(refreshWarning);
        onFeedback?.(refreshWarning);
        return;
      }
      onDone();
    } finally {
      history.reload();
      submitting.current = false;
      setBusy(false);
    }
  }

  if (!workflow) return <div className="text-sm text-ink-2" role="status">{error || "Loading stored decision…"}
    {error && <button className="ml-2 underline" onClick={() => setRefresh(refresh + 1)}>Refresh state</button>}
  </div>;

  function refreshStored() {
    setRefresh((value) => value + 1);
    history.reload();
  }

  const deciding = workflow.decision_eligible;
  const decision = selectedDecision === null || (selectedDecision === "APPROVED" && !workflow.approval_eligible)
    ? workflow.approval_eligible ? "APPROVED" : "REJECTED"
    : selectedDecision;
  const decisionLabels = {
    ...choices,
    REJECTED: workflow.rejection_creates_report ? choices.REJECTED : "Reject \u2014 block payment and route to internal review",
  };
  const needsPayment = (deciding && decision === "APPROVED") || workflow.needs_confirmation;
  const evidence = workflow.evidence_verdict;
  const needsReason = deciding && (workflow.incomplete_run || evidence.status !== "RELIABLE" ||
    decision === "OVERRIDDEN" ||
    (decision === "APPROVED" && workflow.flagged));
  const canAct = deciding || workflow.actions.some((a) => a.retryable);
  const validPayment = confirmed && Object.values(payment).every((v) => v.trim()) &&
    /^[A-Z]{3}$/.test(payment.currency) && /^[0-9]+(?:\.[0-9]+)?$/.test(payment.amount) && /[1-9]/.test(payment.amount);
  const disabled = !reviewer.trim() || (needsPayment && !validPayment) || (needsReason && !reason.trim());
  const paymentBody = { ...payment, confirmed };

  return <section className="space-y-3 rounded-xl border border-line bg-surface p-4 text-sm">
    <div>
      <h3 className="font-semibold">{workflowLabels[workflow.status ?? "unset"]}</h3>
      <p>{nextAction(workflow, role)}</p>
    </div>
    <div role={evidence.status === "RELIABLE" ? undefined : "status"}>
      <p>Evidence reliability: {evidence.status.toLowerCase()}</p>
      {evidence.reasons.length > 0 && <ul>
        {evidence.reasons.map((reason, index) => <li key={index}>
          {evidenceReasons[reason.code] ?? reason.code}
          {reason.document && ` \u00b7 ${reason.document}`}{reason.page && ` page ${reason.page}`}
        </li>)}
      </ul>}
    </div>
    <details>
      <summary className="cursor-pointer font-semibold">Workflow history</summary>
      {history.error && <p role="alert">{history.error}</p>}
      {history.loading && <p>Loading history…</p>}
      {history.data?.length === 0 && <p>No workflow events recorded.</p>}
      <ol className="mt-2 space-y-2">
        {history.data?.map((event) => <li key={event.action_id + ":" + event.attempt} className="border-l border-line pl-3">
          <p>{event.event_type.replaceAll("_", " ").toLowerCase()} · {event.actor} ({event.role}) · {when(event.created_at)}</p>
          {event.new_status && <p>{workflowLabels[event.previous_status ?? "unset"]} → {workflowLabels[event.new_status]}</p>}
          {event.reason && <p>{event.reason}</p>}
          {event.error && <p className="text-bad">{event.error}</p>}
        </li>)}
      </ol>
    </details>
    {notice && <p role="status">{notice}</p>}
    {workflow.audit_sync_warning && <p role="alert">{workflow.audit_sync_warning}</p>}
    {workflow.decision && <div>
      <h3 className="font-semibold">Recorded decision</h3>
      <p>{workflow.decision} by {workflow.reviewer}</p>
      {workflow.reason && <p className="text-ink-2">{workflow.reason}</p>}
    </div>}
    {workflow.actions.length > 0 && <div className="space-y-2">
      <h3 className="font-semibold">Action outcomes</h3>
      {workflow.actions.map((a) => <div key={a.id} className="rounded-xl border border-line bg-tile p-3">
        <p><strong>{actionNames[a.type] ?? a.type}</strong> · {a.status} · Attempts {a.attempt_count}</p>
        {a.ledger && <p>Ledger · {a.ledger.outcome.replaceAll("_", " ").toLowerCase()}
          {a.ledger.amount && ` · ${a.ledger.amount} ${a.ledger.currency}`}</p>}
        {a.error && <p className="mt-1 text-bad">{a.error}</p>}
        {role === "manager" && a.retryable && <button className="mt-2 text-link underline disabled:opacity-50"
          disabled={busy || !reviewer.trim() || (workflow.needs_confirmation && a.type === "AUTHORIZE_PAYMENT")}
          onClick={() => submit(`/actions/${encodeURIComponent(a.id)}/retry`)}>Retry {actionNames[a.type]?.toLowerCase() ?? "action"}</button>}
      </div>)}
    </div>}
    {workflow.actions.some((action) => action.type === "DRAFT_DISCREPANCY_REPORT" && action.status === "DONE") &&
      <ReportReview base={base} role={role} reviewer={reviewer} setReviewer={setReviewer} workflowStatus={workflow.status} onWorkflowChanged={refreshStored} />}
    {workflow.decision && !workflow.actions.length && <p>No downstream actions were recorded for this decision.</p>}
    {!workflow.decision && !deciding && <p>This verification is ineligible for a financial decision.</p>}
    {role === "procurement" && <p>Procurement can upload documents, run verification and inspect evidence and outcomes. Financial decisions, payment confirmation and retries require a manager.</p>}
    {!role && canAct && <p>Select a simulated role above to access the controls for your role.</p>}
    {role === "manager" && canAct && <fieldset disabled={busy} className="space-y-3">
      <legend className="font-semibold">Manager financial controls</legend>
      <p className="text-xs text-ink-2">The demo uses a self-declared role and reviewer name.</p>
      <label className="block">Reviewer name<input className={inputClass} value={reviewer} onChange={(e) => setReviewer(e.target.value)} /></label>
      {deciding && <>
        {workflow.incomplete_run && <p>Verification did not finish. You can reject or override with a written reason.</p>}
        <label className="block">Decision<select className={inputClass} value={decision}
          onChange={(e) => setDecision(e.target.value as Decision)}>
          {(Object.keys(choices) as Decision[])
            .filter((d) => d !== "APPROVED" || workflow.approval_eligible)
            .map((d) => <option key={d} value={d}>{decisionLabels[d]}</option>)}
        </select></label>
        <label className="block">{needsReason ? "Written justification (required)" : "Reason or comment (optional)"}
          <input className={inputClass} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      </>}
      {needsPayment && <>
        <p>{workflow.needs_confirmation ? "Record the first payment confirmation, then retry the authorization." : "Local authorization records permission to pay. Funds are transferred separately."}</p>
        <div className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(emptyPayment) as (keyof typeof emptyPayment)[]).map((key) => <label key={key}>{paymentFields[key]}
            <input className={inputClass} value={payment[key]} inputMode={key === "amount" ? "decimal" : "text"}
              onChange={(e) => { setPayment({ ...payment, [key]: key === "currency" ? e.target.value.toUpperCase() : e.target.value }); setConfirmed(false); }} />
          </label>)}
        </div>
        <label className="flex items-start gap-2"><input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
          I checked these payment details against the cited evidence.</label>
      </>}
      {deciding && <button className={buttonClass} disabled={disabled}
        onClick={() => submit("/decision", { decision, override_reason: reason.trim() || null,
          ...(decision === "APPROVED" ? { payment: paymentBody } : {}) })}>{decisionLabels[decision]}</button>}
      {workflow.needs_confirmation && <button className={buttonClass} disabled={disabled}
        onClick={() => submit("/payment-confirmation", { payment: paymentBody })}>Record verified payment details</button>}
    </fieldset>}
    {busy && <p role="status">Saving and checking stored outcomes…</p>}
    {error && <p role="alert" className="text-bad">{error}</p>}
  </section>;
}

function nextAction(workflow: Workflow, role: string) {
  if (workflow.actions.some((action) => action.retryable)) {
    if (role !== "manager") return "Waiting for a manager to complete the outstanding action.";
    if (workflow.needs_confirmation) return "Confirm the payment details, then retry local authorization.";
    return "Review the outstanding action below and retry when ready.";
  }
  switch (workflow.status) {
    case "PENDING_MANAGER_REVIEW":
      return role === "manager" ? "Review the evidence and record a decision." : "Waiting for a manager decision.";
    case "REPORT_DRAFT_PENDING":
      return workflow.report?.revision_pending
        ? role === "manager" ? "Prepare or publish the requested revision." : "A procurement reviewer can prepare the revision."
        : "Review the recorded draft and payment block outcomes.";
    case "REPORT_AWAITING_APPROVAL":
      return role === "manager" ? "Preview and approve the current report, or request a revision." : "Waiting for manager report review.";
    case "REPORT_APPROVED_AWAITING_DISPATCH":
      if (!workflow.report?.eligible) return "Review supplier communication eligibility.";
      if (!role) return "Select Manager or Procurement to handle supplier communication.";
      if (!workflow.report.recipient) return "Confirm the supplier email address.";
      if (!workflow.report.export) return "Export the local email draft.";
      return "Send the draft externally, then record dispatch here. Export alone does not send email.";
    case "RESOLVED":
      return "The local ledger records authorization. No payment was made by the workstation.";
    case "AWAITING_CORRECTED_INVOICE":
      return "Supplier dispatch was confirmed. This workflow ends here.";
    case "INTERNAL_REVIEW":
      return workflow.decision === "REJECTED"
        ? "Review the invoice internally. No supplier report was generated."
        : "Review the invoice internally.";
    default:
      return "Review the stored evidence and decision.";
  }
}
