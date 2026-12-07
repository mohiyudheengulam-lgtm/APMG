"use client";

import { type FormEvent, useState } from "react";
import { api, useApi } from "@/lib/api";
import { when } from "@/lib/format";

const labels = {
  supplier_name: "Supplier name",
  invoice_number: "Invoice number",
  po_number: "Purchase order number",
  currency: "Report currency",
  notes: "Supplier-facing notes",
  corrective_actions: "Requested corrective actions",
};
type Field = keyof typeof labels;
const fields = Object.keys(labels) as Field[];
const factual = new Set<Field>(["supplier_name", "invoice_number", "po_number", "currency"]);
type Citation = { document: string; page: number };
type Edit = { value: string | null; evidence: Citation[] };
type Edits = Partial<Record<Field, Edit>>;
type Target = { report_id: string; version: number; sha256: string };
type Revision = Target & {
  fields: Edits;
  citations: Citation[];
  request: { reason: string; requested_by: string; requested_at: string } | null;
  proposal: { id: number; editor: string; role: string; prepared_at: string; changes: Edits } | null;
};
type Props = {
  base: string;
  target: Target;
  role: string;
  reviewer: string;
  setReviewer: (name: string) => void;
  pending: boolean;
  dispatched: boolean;
  disabled: boolean;
  onReportChanged: () => void;
};

const input = "block w-full rounded-lg border border-line bg-white px-2 py-1.5";
const button = "btn-primary px-3 py-2 text-sm disabled:opacity-50";
const citationKey = (citation: Citation) => JSON.stringify([citation.document, citation.page]);

export function ReportRevision({ base, target, role, reviewer, setReviewer, pending, dispatched, disabled,
  onReportChanged }: Props) {
  const manager = role === "manager";
  const canEdit = role === "procurement" || manager;
  const path = base + "/report/revision";
  const { data: current, error: loadError, reload } = useApi<Revision>(pending && !dispatched ? path : null);
  const [saved, setSaved] = useState<Revision>();
  const [dirty, setDirty] = useState(false);
  const [formKey, setFormKey] = useState(0);
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const [reason, setReason] = useState("");
  const state = saved ?? current;
  const proposal = state?.proposal;
  const blocked = busy || disabled;

  async function submit(operation: string, values: Record<string, unknown>) {
    if (blocked || !reviewer.trim()) return;
    setBusy(true);
    setFailure("");
    try {
      const result = await api<Revision>(path + "/" + operation, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...target, reviewer: reviewer.trim(), role, ...values }),
      });
      if (operation === "proposal") {
        setSaved(result);
        setDirty(false);
        setFormKey((key) => key + 1);
      } else {
        onReportChanged();
      }
    } catch (error) {
      if (operation !== "proposal") onReportChanged();
      setFailure(error instanceof Error ? error.message : "The revision request was interrupted.");
      if (pending) {
        setSaved(undefined);
        reload();
      }
    } finally {
      setBusy(false);
    }
  }

  function prepare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!state?.request) return;
    const form = new FormData(event.currentTarget);
    const edits: Edits = {};
    for (const field of fields) {
      const value = String(form.get(field) ?? "").trim() || null;
      const citation = state.citations.find((item) => citationKey(item) === form.get(field + "-citation"));
      const prior = proposal?.changes[field] ?? state.fields[field];
      const evidence = value && citation
        ? (prior?.evidence[0] && citationKey(prior.evidence[0]) === citationKey(citation) ? prior.evidence : [citation])
        : [];
      const published = state.fields[field];
      if (value !== (published?.value ?? null) || (value && JSON.stringify(evidence) !== JSON.stringify(published?.evidence ?? []))) {
        edits[field] = { value, evidence };
      }
    }
    void submit("proposal", { proposal_id: proposal?.id ?? null, edits });
  }

  if (dispatched) return <p>Supplier dispatch is confirmed. Revisions are closed.</p>;
  if (!pending && !manager) return null;
  const stale = state && (state.report_id !== target.report_id || state.version !== target.version ||
    state.sha256 !== target.sha256 || !state.request);
  return <section aria-label="Report revision" className="space-y-2 border-t border-line pt-3">
    <h4 className="font-medium">Report revision</h4>
    {canEdit && <label className="block">Revision reviewer name<input className={input} value={reviewer}
      disabled={blocked} onChange={(event) => setReviewer(event.target.value)} /></label>}
    {!pending && manager && <fieldset disabled={blocked} className="space-y-2">
      <label className="block">Revision reason<textarea className={input} maxLength={2000}
        value={reason} onChange={(event) => setReason(event.target.value)} /></label>
      <button className={button} disabled={!reason.trim() || !reviewer.trim()}
        onClick={() => submit("request", { reason: reason.trim() })}>Request revision</button>
    </fieldset>}
    {pending && !state && !loadError && <p role="status">Loading revision details…</p>}
    {stale && <p role="alert">The report changed. Refresh report details.</p>}
    {state?.request && !stale && <>
      <p>Requested by {state.request.requested_by} · {state.request.reason}</p>
      {proposal && <p>Proposed by {proposal.editor} ({proposal.role}) · <time dateTime={proposal.prepared_at}>{when(proposal.prepared_at)}</time></p>}
      {canEdit && <form key={String(proposal?.id) + ":" + formKey} onSubmit={prepare} onChange={() => setDirty(true)}>
        <fieldset disabled={blocked} className="space-y-2">
          <p>Use saved citations you checked against the original evidence for factual changes.</p>
          {fields.map((field) => {
            const existing = proposal?.changes[field] ?? state.fields[field];
            const first = existing?.evidence[0];
            return <div key={field} className="space-y-1">
              <label className="block">{labels[field]}
                {factual.has(field)
                  ? <input className={input} name={field} defaultValue={existing?.value ?? ""} maxLength={field === "currency" ? 3 : 200} />
                  : <textarea className={input} name={field} defaultValue={existing?.value ?? ""} maxLength={4000} />}
              </label>
              {factual.has(field) && <label className="block">Evidence for {labels[field]}
                <select name={field + "-citation"} className={input} defaultValue={first ? citationKey(first) : ""}>
                  <option value="">Select a saved citation</option>
                  {state.citations.map((citation) => <option key={citationKey(citation)} value={citationKey(citation)}>
                    {citation.document} · page {citation.page}
                  </option>)}
                </select>
              </label>}
            </div>;
          })}
          <button className={button} type="submit" disabled={!dirty || !reviewer.trim()}>Save proposed edits</button>
        </fieldset>
      </form>}
      {manager && proposal && <button className={button} disabled={blocked || dirty || !reviewer.trim()}
        onClick={() => submit("publish", { proposal_id: proposal.id })}>Publish new draft version</button>}
    </>}
    {busy && <p role="status">Saving report revision…</p>}
    {(failure || loadError) && <p role="alert" className="text-bad">{failure || loadError}</p>}
  </section>;
}
