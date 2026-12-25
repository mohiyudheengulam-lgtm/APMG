"use client";

import { useState } from "react";
import { api, apiResponse, useApi } from "@/lib/api";
import { when } from "@/lib/format";

type Target = { report_id: string; version: number; sha256: string };
type Actor = { reviewer: string; role: string; created_at: string };
type Communication = Target & {
  eligible: boolean;
  recipient: (Actor & { recipient: string }) | null;
  export: (Actor & { export_sha256: string }) | null;
  dispatch: (Actor & { recipient: string; dispatch_reference: string | null }) | null;
  transmission?: { status: string; detail: string; message_id: string } | null;
};
type Props = {
  base: string;
  target: Target;
  role: string;
  reviewer: string;
  setReviewer: (name: string) => void;
  onWorkflowChanged: () => void;
  onDispatched: () => void;
};

const input = "block w-full rounded-lg border border-line bg-white px-2 py-1.5";
const button = "btn-primary px-3 py-2 text-sm disabled:opacity-50";

export function ReportCommunication({ base, target, role, reviewer, setReviewer, onDispatched, onWorkflowChanged }: Props) {
  const path = base + "/report/communication";
  const { data, error: loadError, reload } = useApi<Communication>(path);
  const [saved, setSaved] = useState<Communication>();
  const [recipientInput, setRecipientInput] = useState("");
  const [verified, setVerified] = useState(false);
  const [sent, setSent] = useState(false);
  const [reference, setReference] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [managerToken, setManagerToken] = useState("");
  const [reconcileOutcome, setReconcileOutcome] = useState<"ACCEPTED" | "NOT_ACCEPTED">("NOT_ACCEPTED");
  const [reconcileEvidence, setReconcileEvidence] = useState("");
  const state = saved ?? data;
  const current = state && state.report_id === target.report_id && state.version === target.version &&
    state.sha256 === target.sha256;
  const canAct = current && state.eligible && (role === "manager" || role === "procurement");
  const recipient = state?.recipient;
  const exported = state?.export;
  const dispatched = current ? state.dispatch : null;

  async function submit(action: string, fields: Record<string, unknown>) {
    if (busy || !canAct || !reviewer.trim()) return;
    setBusy(true);
    setFailure("");
    try {
      const request: RequestInit = {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(action === "reconcile"
          ? { reviewer: reviewer.trim(), ...fields }
          : { ...target, role, reviewer: reviewer.trim(), ...fields }),
      };
      if (action === "send" || action === "reconcile") request.headers = { "Content-Type": "application/json", Authorization: `Bearer ${managerToken}` };
      if (action === "download") {
        const response = await apiResponse(path + "/download", request);
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement("a");
        link.href = url;
        link.download = `${target.report_id}-v${target.version}.eml`;
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      } else {
        const result = action === "send" || action === "reconcile"
          ? await api<unknown>(path + (action === "send" ? "/send" : "/reconcile"), request).then(() => api<Communication>(path))
          : await api<Communication>(path + "/" + action, request);
        setSaved(result);
        if (action === "send" || action === "reconcile") setManagerToken("");
        if (result.dispatch) onDispatched();
      }
    } catch (error) {
      setSaved(undefined);
      setFailure(error instanceof Error ? error.message : "The communication request was interrupted.");
      if (action === "dispatch" || action === "send" || action === "reconcile") {
        try {
          const currentState = await api<Communication>(path);
          setSaved(currentState);
          if (currentState.dispatch) onDispatched();
        } catch {
          reload();
        }
      } else {
        reload();
      }
    } finally {
      if (action !== "download") onWorkflowChanged();
      setBusy(false);
    }
  }

  return <section aria-label="Supplier communication" className="space-y-2 border-t border-line pt-3">
    <h4 className="font-medium">Supplier communication</h4>
    {!state && !loadError && <p role="status">Loading supplier communication…</p>}
    {state && !current && <p role="alert">The report changed. Refresh report details.</p>}
    {current && recipient && <p>Recipient <strong className="break-all">{recipient.recipient}</strong> · Confirmed by {recipient.reviewer}</p>}
    {dispatched && <p>External dispatch confirmed by {dispatched.reviewer} · <time dateTime={dispatched.created_at}>
      {when(dispatched.created_at)}</time>{dispatched.dispatch_reference && <> · Reference {dispatched.dispatch_reference}</>}</p>}
    {canAct && <fieldset disabled={busy} className="space-y-2">
      <label className="block">Communication reviewer name<input className={input} value={reviewer}
        onChange={(event) => setReviewer(event.target.value)} /></label>
      {!recipient && <>
        <label className="block">Supplier email address<input className={input} type="email" maxLength={254}
          value={recipientInput} onChange={(event) => { setRecipientInput(event.target.value); setVerified(false); }} /></label>
        <label className="flex items-start gap-2"><input type="checkbox" checked={verified}
          onChange={(event) => setVerified(event.target.checked)} />I verified this supplier recipient.</label>
        <button className={button} disabled={!verified || !recipientInput.trim() || !reviewer.trim()}
          onClick={() => submit("recipient", { recipient: recipientInput.trim(), confirmed: verified })}>Confirm recipient</button>
      </>}
      {recipient && role === "manager" && <div className="space-y-2 border-t border-line pt-2">
        <label className="block">Protected manager authorization<input className={input} type="password" autoComplete="off"
          value={managerToken} onChange={(event) => setManagerToken(event.target.value)} /></label>
        <button className={button} disabled={!managerToken || !reviewer.trim()}
          onClick={() => submit("send", { recipient: recipient.recipient })}>
          {state.transmission?.status === "FAILED" ? "Retry Email" : "Send Email"}
        </button>
        <p>SMTP acceptance is recorded separately; it does not confirm recipient delivery.</p>
      </div>}
      {recipient && !exported && !dispatched && <>
        <p>Export creates an unsent local email draft with the approved PDF.</p>
        <button className={button} disabled={!reviewer.trim()}
          onClick={() => submit("export", { recipient: recipient.recipient })}>Export local email draft</button>
      </>}
      {recipient && exported && !dispatched && <>
        <p>Local email draft exported by {exported.reviewer}. Send it separately using your mail application.</p>
        <button className="text-link underline disabled:opacity-50" disabled={!reviewer.trim()}
          onClick={() => submit("download", { recipient: recipient.recipient, export_sha256: exported.export_sha256 })}>
          Download .eml
        </button>
        <div className="space-y-2 border-t border-line pt-2">
          <label className="flex items-start gap-2"><input type="checkbox" checked={sent}
            onChange={(event) => setSent(event.target.checked)} />
            I already sent this report to the confirmed recipient outside the app.
          </label>
          <label className="block">Dispatch reference (optional)<input className={input} maxLength={240}
            value={reference} onChange={(event) => setReference(event.target.value)} /></label>
          <button className={button} disabled={!sent || !reviewer.trim()}
            onClick={() => submit("dispatch", { recipient: recipient.recipient, export_sha256: exported.export_sha256,
              confirmed: sent, dispatch_reference: reference.trim() || null })}>Record actual dispatch</button>
        </div>
      </>}
    </fieldset>}
    {current && state.transmission && <div role="status" className="space-y-2">
      <p>Email transmission {state.transmission.status}: {state.transmission.detail}</p>
      {(state.transmission.status === "RESERVED" || state.transmission.status === "UNCERTAIN") &&
        role === "manager" && <fieldset disabled={busy} className="space-y-2">
          <label className="block">Protected manager authorization<input className={input} type="password" autoComplete="off"
            value={managerToken} onChange={(event) => setManagerToken(event.target.value)} /></label>
          <label className="block">Evidence based relay outcome<select className={input} value={reconcileOutcome}
            onChange={(event) => setReconcileOutcome(event.target.value as "ACCEPTED" | "NOT_ACCEPTED")}>
            <option value="NOT_ACCEPTED">Relay evidence confirms not accepted</option>
            <option value="ACCEPTED">Relay evidence confirms accepted</option>
          </select></label>
          <label className="block">Relay log or evidence reference<textarea className={input} minLength={12} maxLength={1000}
            value={reconcileEvidence} onChange={(event) => setReconcileEvidence(event.target.value)} /></label>
          <button className={button} disabled={!managerToken || !reviewer.trim() || reconcileEvidence.trim().length < 12}
            onClick={() => submit("reconcile", { reviewer: reviewer.trim(), outcome: reconcileOutcome, evidence: reconcileEvidence.trim() })}>
            Record reconciliation
          </button>
          <p>Never retry unless relay evidence confirms the prior transmission was not accepted.</p>
        </fieldset>}
    </div>}
    {busy && <p role="status">Checking supplier communication…</p>}
    {(failure || loadError) && <p role="alert" className="text-bad">{failure || loadError}</p>}
  </section>;
}
