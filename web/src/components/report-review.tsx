"use client";

import { useEffect, useState } from "react";
import { api, apiResponse } from "@/lib/api";
import { when } from "@/lib/format";
import { ReportRevision } from "./report-revision";
import { ReportCommunication } from "./report-communication";

type Report = {
  report_id: string;
  version: number;
  sha256: string;
  approval: { reviewer: string; approved_at: string } | null;
  revision_pending: boolean;
  dispatched: boolean;
  communication_eligible: boolean;
};

type Props = {
  base: string;
  workflowStatus: string | null;
  onWorkflowChanged: () => void;
  role: string;
  reviewer: string;
  setReviewer: (name: string) => void;
};

const errorText = (error: unknown) => error instanceof Error ? error.message : "The report request was interrupted.";

export function ReportReview({ base, role, reviewer, setReviewer, workflowStatus, onWorkflowChanged }: Props) {
  const [report, setReport] = useState<Report>();
  const [refresh, setRefresh] = useState(0);
  const [showPdf, setShowPdf] = useState(false);
  const [previewUrl, setPreviewUrl] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const target = report && { report_id: report.report_id, version: report.version, sha256: report.sha256 };
  const query = target && new URLSearchParams({ ...target, version: String(target.version) }).toString();

  useEffect(() => {
    const request = new AbortController();
    api<Report>(base + "/report", { signal: request.signal }).then(
      (metadata) => { if (!request.signal.aborted) setReport(metadata); },
      (failure) => { if (!request.signal.aborted) setError(errorText(failure)); },
    );
    return () => request.abort();
  }, [base, refresh]);

  useEffect(() => {
    if (!showPdf || !query) return;
    const request = new AbortController();
    let url = "";
    async function loadPreview() {
      try {
        const response = await apiResponse(base + "/report/preview?" + query, { signal: request.signal });
        const pdf = await response.blob();
        if (request.signal.aborted) return;
        if (pdf.type !== "application/pdf" || pdf.size === 0) throw new Error("The report preview did not return a PDF.");
        url = URL.createObjectURL(pdf);
        setPreviewUrl(url);
      } catch (failure) {
        if (request.signal.aborted) return;
        setShowPdf(false);
        setError(errorText(failure));
      }
    }
    void loadPreview();
    return () => {
      request.abort();
      if (url) URL.revokeObjectURL(url);
    };
  }, [base, query, showPdf]);

  function closePreview() {
    setShowPdf(false);
    setPreviewUrl("");
  }

  function reloadReport() {
    closePreview();
    setReport(undefined);
    onWorkflowChanged();
    setRefresh((previous) => previous + 1);
  }

  async function approve() {
    if (saving || role !== "manager" || !target || report?.revision_pending || !previewUrl || !reviewer.trim()) return;
    setSaving(true);
    setError("");
    try {
      setReport(await api<Report>(base + "/report/approval", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...target, reviewer: reviewer.trim(), role }),
      }));
    } catch (failure) {
      reloadReport();
      setError(errorText(failure));
    } finally {
      onWorkflowChanged();
      setSaving(false);
    }
  }

  return <section aria-label="Discrepancy report review" className="space-y-3 rounded-xl border border-line bg-white p-3">
    <h3 className="font-semibold">Discrepancy report review</h3>
    {!report && !error && <p role="status">Loading report details…</p>}
    {report && <>
      <p className="break-all text-ink-2">{report.report_id} · Version {report.version}</p>
      {report.approval
        ? <p>Approved by {report.approval.reviewer} · <time dateTime={report.approval.approved_at}>{when(report.approval.approved_at)}</time></p>
        : <p>Awaiting report approval</p>}
      {report.revision_pending && <p className="text-warn">Revision pending. Supplier communication is blocked.</p>}
      {showPdf
        ? <button className="text-link underline" disabled={saving} onClick={closePreview}>Close PDF preview</button>
        : <button className="text-link underline" disabled={saving} onClick={() => { setError(""); setShowPdf(true); }}>Preview PDF</button>}
      {showPdf && !previewUrl && <p role="status">Checking and loading the PDF…</p>}
      {previewUrl && <iframe title={`Discrepancy report PDF, version ${report.version}`} src={previewUrl}
        className="h-[65vh] min-h-80 w-full rounded-lg border border-line bg-surface" />}
      {role === "manager" && workflowStatus === "REPORT_AWAITING_APPROVAL" && !report.approval && !report.revision_pending && <fieldset disabled={saving} className="space-y-2">
        <legend className="font-medium">Manager report approval</legend>
        <label className="block">Report approver name<input value={reviewer} onChange={(event) => setReviewer(event.target.value)}
          className="block w-full rounded-xl border border-line px-3 py-2" /></label>
        <button className="btn-primary px-4 py-2 text-sm disabled:opacity-50" disabled={!previewUrl || !reviewer.trim()}
          onClick={approve}>Approve previewed version</button>
      </fieldset>}
      {target && (report.dispatched || report.revision_pending || workflowStatus === "REPORT_AWAITING_APPROVAL" || workflowStatus === "REPORT_APPROVED_AWAITING_DISPATCH") && <ReportRevision base={base} target={target} role={role} reviewer={reviewer}
        setReviewer={setReviewer} pending={report.revision_pending} dispatched={report.dispatched}
        disabled={saving} onReportChanged={reloadReport} />}
      {target && (report.communication_eligible || report.dispatched) &&
        <ReportCommunication base={base} target={target} role={role} reviewer={reviewer}
          setReviewer={setReviewer} onDispatched={reloadReport} onWorkflowChanged={onWorkflowChanged} />}
    </>}
    {saving && <p role="status">Saving report approval…</p>}
    {error && <p role="alert" className="text-bad">{error}</p>}
    <button className="text-link underline" disabled={saving} onClick={() => { setError(""); reloadReport(); }}>Refresh report details</button>
  </section>;
}
