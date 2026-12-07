"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ReportReview } from "./report-review";
import { useWorkflowRole } from "./shell";

const choices = {
  APPROVED: "Approve — authorize payment",
  REJECTED: "Reject — block payment and request a report",
  OVERRIDDEN: "Override — hold for internal review",
} as const;
type Decision = keyof typeof choices;

const actionNames: Record<string, string> = {
  AUTHORIZE_PAYMENT: "Local payment authorization",
  BLOCK_PAYMENT: "Payment block",
  HOLD_PAYMENT: "Payment hold for internal review",
  DRAFT_DISCREPANCY_REPORT: "Discrepancy report draft",
};
type Outcome = { id: string; type: string; status: string; attempt_count: number; retryable: boolean; error: string | null;
  ledger: { outcome: string; amount: string | null; currency: string | null } | null };
type Workflow = {
  decision: Decision | null; reviewer: string | null; reason: string | null; flagged: boolean;
  decision_eligible: boolean; needs_confirmation: boolean; actions: Outcome[];
};
type Props = { id: string; source: string; onDone: () => void };
const emptyPayment = { supplier: "", invoice_number: "", amount: "", currency: "", evidence: "" };
const paymentFields = {
  supplier: "Confirmed supplier", invoice_number: "Confirmed invoice number",
  amount: "Payable amount", currency: "Currency (3-letter code)", evidence: "Evidence reference",
};
const inputClass = "block w-full rounded-xl border border-line bg-white px-3 py-2 text-sm";
const buttonClass = "btn-primary px-4 py-2 text-sm font-semibold disabled:opacity-50";

export function DecisionForm({ id, source, onDone }: Props) {
  const role = useWorkflowRole();
  if (source !== "app") return <p className="text-sm text-ink-2">Benchmark evidence and decisions are available for inspection.</p>;
  return <WorkflowPanel key={id + ":" + role} id={id} role={role} onDone={onDone} />;
}

function WorkflowPanel({ id, role, onDone }: { id: string; role: string; onDone: () => void }) {
  const base = `/api/verifications/${encodeURIComponent(id)}`;
  const [workflow, setWorkflow] = useState<Workflow>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [reviewer, setReviewer] = useState("");
  const [decision, setDecision] = useState<Decision>("APPROVED");
  const [reason, setReason] = useState("");
  const [payment, setPayment] = useState(emptyPayment);
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    let active = true;
    api<Workflow>(base + "/actions").then(
      (stored) => { if (active) { setWorkflow(stored); setError(""); } },
      () => { if (active) setError("Could not load the stored decision and actions."); },
    );
    return () => { active = false; };
  }, [base, refresh]);

  async function submit(path: string, fields: Record<string, unknown> = {}) {
    if (busy) return;
    setBusy(true);
    setError("");

    try {
      const result = await api<Workflow>(base + path, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reviewer: reviewer.trim(), role, ...fields }),
      });
      setWorkflow(result);
      if (result.decision) onDone();
    } catch (e) {
      let requestError = e instanceof Error ? e.message : "The request was interrupted.";
      try {
        setWorkflow(await api<Workflow>(base + "/actions"));
      } catch {
        setWorkflow(undefined);
        requestError += " Refresh the stored state before submitting again.";
      }
      setError(requestError);
    } finally {
      setBusy(false);
    }
  }

  if (!workflow) return <div className="text-sm text-ink-2" role="status">{error || "Loading stored decision…"}
    {error && <button className="ml-2 underline" onClick={() => setRefresh(refresh + 1)}>Refresh state</button>}
  </div>;

  const deciding = workflow.decision_eligible;
  const needsPayment = (deciding && decision === "APPROVED") || workflow.needs_confirmation;
  const needsReason = deciding && (decision === "OVERRIDDEN" || (decision === "APPROVED" && workflow.flagged));
  const canAct = deciding || workflow.actions.some((a) => a.retryable);
  const validPayment = confirmed && Object.values(payment).every((v) => v.trim()) &&
    /^[A-Z]{3}$/.test(payment.currency) && /^[0-9]+(?:\.[0-9]+)?$/.test(payment.amount) && /[1-9]/.test(payment.amount);
  const disabled = !reviewer.trim() || (needsPayment && !validPayment) || (needsReason && !reason.trim());
  const paymentBody = { ...payment, confirmed };

  return <section className="space-y-3 rounded-xl border border-line bg-surface p-4 text-sm">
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
      <ReportReview base={base} role={role} reviewer={reviewer} setReviewer={setReviewer} />}
    {workflow.decision && !workflow.actions.length && <p>No downstream actions were recorded for this decision.</p>}
    {!workflow.decision && !deciding && <p>This verification is ineligible for a financial decision.</p>}
    {role === "procurement" && <p>Procurement can upload documents, run verification and inspect evidence and outcomes. Financial decisions, payment confirmation and retries require a manager.</p>}
    {!role && canAct && <p>Select a simulated role above to access the controls for your role.</p>}
    {role === "manager" && canAct && <fieldset disabled={busy} className="space-y-3">
      <legend className="font-semibold">Manager financial controls</legend>
      <p className="text-xs text-ink-2">The demo uses a self-declared role and reviewer name.</p>
      <label className="block">Reviewer name<input className={inputClass} value={reviewer} onChange={(e) => setReviewer(e.target.value)} /></label>
      {deciding && <>
        <label className="block">Decision<select className={inputClass} value={decision}
          onChange={(e) => setDecision(e.target.value as Decision)}>
          {(Object.keys(choices) as Decision[]).map((d) => <option key={d} value={d}>{choices[d]}</option>)}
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
          ...(decision === "APPROVED" ? { payment: paymentBody } : {}) })}>{choices[decision]}</button>}
      {workflow.needs_confirmation && <button className={buttonClass} disabled={disabled}
        onClick={() => submit("/payment-confirmation", { payment: paymentBody })}>Record verified payment details</button>}
    </fieldset>}
    {busy && <p role="status">Saving and checking stored outcomes…</p>}
    {error && <p role="alert" className="text-bad">{error}</p>}
  </section>;
}
