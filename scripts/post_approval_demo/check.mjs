// Adapted from the A35 loopback Chrome lifecycle. Use a fresh demo fixture for each run.
import assert from "node:assert/strict";
import { readFile, mkdir } from "node:fs/promises";
import { createHash } from "node:crypto";
import { spawn } from "node:child_process";
import { join } from "node:path";

const args = process.argv.slice(2);
const decisionChecks = args.includes("--decision-checks");
const decisionPolicyChecks = args.includes("--decision-policy-checks");
const [dir, browserExecutable = "C:/Program Files/Google/Chrome/Application/chrome.exe"] =
  args.filter((arg) => !["--decision-checks", "--decision-policy-checks"].includes(arg));
if (!dir) throw Error("Usage: node check.mjs <run-dir> [Chrome executable]");
const { port, ids } = JSON.parse(await readFile(join(dir, "fixture.json"), "utf8"));
const origin = "http://127.0.0.1:" + port;
const profile = join(dir, "chrome-" + Date.now());
const chrome = spawn(browserExecutable, [
  "--headless=new", "--disable-background-networking", "--window-size=1440,1050", "--no-first-run", "--disable-extensions",
  "--no-default-browser-check", "--remote-debugging-port=0", "--user-data-dir=" + profile, "about:blank",
], { stdio: "ignore", windowsHide: true });
chrome.on("error", (error) => { throw error; });
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function wait(test, label) {
  for (let i = 0; i < 160; i++) {
    try { const result = await test(); if (result) return result; } catch {}
    await pause(100);
  }
  throw Error("Timed out: " + label);
}
let ws;
try {
  const debuggerPort = await wait(async () => (await readFile(join(profile, "DevToolsActivePort"), "utf8")).split(/\r?\n/)[0], "Chrome");
  const targets = await (await fetch("http://127.0.0.1:" + debuggerPort + "/json/list")).json();
  ws = new WebSocket(targets.find((target) => target.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    ws.addEventListener("open", resolve, { once: true });
    ws.addEventListener("error", reject, { once: true });
  });
  let id = 0;
  const pending = new Map();
  ws.addEventListener("message", (event) => {
    const message = JSON.parse(event.data);
    const resolve = pending.get(message.id);
    if (resolve) { pending.delete(message.id); resolve(message); }
  });
  function send(method, params = {}) {
    const sequence = ++id;
    return new Promise((resolve) => {
      pending.set(sequence, resolve);
      ws.send(JSON.stringify({ id: sequence, method, params }));
    });
  }
  async function run(fn, ...args) {
    const response = await send("Runtime.evaluate", {
      expression: "(" + fn.toString() + ")(..." + JSON.stringify(args) + ")",
      awaitPromise: true, returnByValue: true,
    });
    if (response.result?.exceptionDetails) throw Error(response.result.exceptionDetails.exception?.description ?? "Browser evaluation failed");
    return response.result?.result?.value;
  }
  const apiReport = (kind) => origin + "/api/verifications/" + ids[kind] + "/report";
  const meta = async (kind) => (await fetch(apiReport(kind))).json();
  async function contains(text) {
    try { await wait(() => run((value) => document.body.innerText.includes(value), text), text); }
    catch (error) { console.error(await run(() => document.body.innerText)); throw error; }
  }
  async function navigate(kind, role) {
    const path = "/verifications/view/?id=" + ids[kind];
    await send("Page.navigate", { url: origin + path });
    await wait(() => run((p) => location.pathname + location.search === p && document.readyState === "complete", path), path);
    await contains("Agent recommendation");
    await wait(() => run((value) => {
      const field = [...document.querySelectorAll("label")].find((label) => label.textContent.startsWith("Simulated role"))?.querySelector("select");
      if (!field) return false;
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(field, value);
      field.dispatchEvent(new Event("change", { bubbles: true }));
      return true;
    }, role), "role selection");
  }
  async function named(name) {
    await wait(() => run((value) => {
      const field = [...document.querySelectorAll("label")].find((label) => label.textContent.startsWith("Report approver name"))?.querySelector("input");
      if (!field) return false;
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(field, value);
      field.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    }, name), "approver name");
  }
  async function click(label, repeat = false) {
    await wait(() => run((text, twice) => {
      const button = [...document.querySelectorAll("button")].find((item) => item.textContent.trim() === text);
      if (!button || button.disabled) return false;
      button.click();
      if (twice) button.click();
      return true;
    }, label, repeat), label);
  }
  const selector = 'iframe[title^="Discrepancy report PDF, version "]';
  const approvalLabel = "Approve previewed version";
  const canApprove = () => run((label) => [...document.querySelectorAll("button")].some((item) => item.textContent.trim() === label && !item.disabled), approvalLabel);
  async function preview(report) {
    await click("Preview PDF");
    await wait(() => run((sel) => document.querySelector(sel)?.src.startsWith("blob:"), selector), "report iframe");
    const result = await run(async (sel) => {
      const iframe = document.querySelector(sel);
      const content = await (await fetch(iframe.src)).arrayBuffer();
      const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", content));
      return { title: iframe.title, sha: [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("") };
    }, selector);
    assert.deepEqual(result, { title: "Discrepancy report PDF, version " + report.version, sha: report.sha256 });
  }

  const recipient = "synthetic.supplier@example.test";
  const communication = (kind) => apiReport(kind) + "/communication";
  const state = async (kind) => (await fetch(communication(kind))).json();
  const target = (report) => ({ report_id: report.report_id, version: report.version, sha256: report.sha256 });
  async function fill(label, value) {
    await wait(() => run((name, text) => {
      const field = [...document.querySelectorAll("label")].find((item) => item.textContent.startsWith(name))?.querySelector("input,textarea");
      if (!field) return false;
      const prototype = field instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(prototype, "value").set.call(field, text);
      field.dispatchEvent(new Event("input", { bubbles: true }));
      return true;
    }, label, value), label);
  }
  async function check(label) {
    await wait(() => run((text) => {
      const field = [...document.querySelectorAll("label")].find((item) => item.textContent.trim().startsWith(text))?.querySelector('input[type="checkbox"]');
      if (!field) return false;
      if (!field.checked) field.click();
      return true;
    }, label), label);
  }
  const enabled = (text) => run((label) => [...document.querySelectorAll("button")]
    .some((button) => button.textContent.trim() === label && !button.disabled), text);
  const visible = (text) => run((label) => [...document.querySelectorAll("button")]
    .some((button) => button.textContent.trim() === label), text);
  async function choose(label, value) {
    await wait(() => run((name, option) => {
      const field = [...document.querySelectorAll("label")].find((item) => item.textContent.startsWith(name))?.querySelector("select");
      if (!field || ![...field.options].some((item) => item.value === option)) return false;
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set.call(field, option);
      field.dispatchEvent(new Event("change", { bubbles: true }));
      return true;
    }, label, value), label + ": " + value);
  }

  async function readWorkflow(kind, suffix = "") {
    const response = await fetch(origin + "/api/workflows/" + ids[kind] + suffix);
    assert.equal(response.status, 200);
    return response.json();
  }
  const workflow = (kind) => readWorkflow(kind);
  const history = (kind) => readWorkflow(kind, "/history");
  const showHistory = () => run(() => {
    const panel = [...document.querySelectorAll("details")].find((item) => item.querySelector("summary")?.textContent === "Workflow history");
    if (panel) panel.open = true;
  });

  assert.equal((await workflow("clean")).evidence_verdict.status, "RELIABLE");
  await navigate("clean", "manager");
  await contains("Manager financial controls");
  await fill("Reviewer name", "Demo approving manager");
  await fill("Confirmed supplier", "Demo Supplier");
  await fill("Confirmed invoice number", "A38-CLEAN-001");
  await fill("Payable amount", "102.3000");
  await fill("Currency (3-letter code)", "EUR");
  await fill("Evidence reference", "Invoice.pdf page 1");
  await check("I checked these payment details against the cited evidence.");
  await click("Approve — authorize payment");
  await contains("Ledger · payment authorized · 102.3000 EUR");
  await contains("Local payment authorized");
  const clean = await workflow("clean");
  assert.equal(clean.status, "RESOLVED");
  assert.equal(clean.actions.length, 1);
  const [authorization] = clean.actions;
  assert.equal(authorization.type, "AUTHORIZE_PAYMENT");
  assert.equal(authorization.status, "DONE");
  assert.equal(authorization.attempt_count, 1);
  assert.equal(authorization.ledger.outcome, "PAYMENT_AUTHORIZED");
  assert.equal(authorization.ledger.amount, "102.3000");
  await showHistory();
  await contains("decision recorded · Demo approving manager");
  const cleanHistory = await history("clean");
  assert.deepEqual(cleanHistory.map(event => event.new_status), ["PAYMENT_AUTHORIZATION_PENDING", "RESOLVED"]);
  console.log("PASS clean RELIABLE fixture, one local authorization, persisted RESOLVED and history");

  if (decisionPolicyChecks) {
    const reject = "Reject \u2014 block payment and route to internal review";
    const override = "Override \u2014 hold for internal review";
    for (const [kind, button, decision, payment] of [
      ["failed", reject, "REJECTED", "blocked"],
      ["limited", override, "OVERRIDDEN", "on hold"],
    ]) {
      await navigate(kind, "manager");
      await contains("Verification did not finish");
      const options = await run(() => [...document.querySelectorAll("fieldset select option")].map((option) => option.value));
      assert.deepEqual(options, ["REJECTED", "OVERRIDDEN"]);
      await fill("Reviewer name", "Synthetic review manager");
      await choose("Decision", decision);
      assert.equal(await enabled(button), false);
      assert.equal(await run(() => document.body.innerText.includes("Confirmed supplier")), false);
      await fill("Written justification", "Verification did not finish");
      await click(button, true);
      await contains("Ledger \u00b7 payment " + payment);
      const result = await workflow(kind);
      assert.equal(result.status, "INTERNAL_REVIEW");
      assert.equal(result.decision, decision);
      assert.equal(result.actions.length, 1);
      assert.equal(result.actions[0].attempt_count, 1);
      assert.equal(result.report, null);
      console.log("PASS " + kind + " verification " + decision + " with required reason and no supplier report");
    }
    await navigate("noFindings", "manager");
    await contains("Manager financial controls");
    await fill("Reviewer name", "Synthetic finished rejection manager");
    await choose("Decision", "REJECTED");
    await click(reject);
    await contains("No supplier report was generated.");
    await contains("Ledger \u00b7 payment blocked");
    const result = await workflow("noFindings");
    assert.equal(result.status, "INTERNAL_REVIEW");
    assert.equal(result.decision, "REJECTED");
    assert.equal(result.report, null);
    assert.equal(await visible("Preview PDF"), false);
    await send("Page.reload");
    await contains("No supplier report was generated.");
    console.log("PASS finished rejection with no findings, durable block and no report controls");

    await send("Page.navigate", { url: origin + "/approvals/" });
    await contains("Manager approvals");
    await wait(() => run((id) => [...document.querySelectorAll("a[href]")].some((link) =>
      new URL(link.href).searchParams.get("id") === id), ids.unreliable), "unflagged unreliable run in default Approvals");
    await navigate("unreliable", "manager");
    await contains("Evidence reliability: unreliable");
    await contains("OCR could not read required evidence.");
    await contains("PO.pdf page 2");
    const approvalAvailable = await run(() => !!document.querySelector('fieldset option[value="APPROVED"]'));
    assert.equal(approvalAvailable, false);
    await fill("Reviewer name", "Synthetic evidence manager");
    assert.equal(await enabled(reject), false);
    await fill("Written justification", "The purchase order could not be read");
    await click(reject);
    await contains("No supplier report was generated.");
    await send("Page.reload");
    await contains("Evidence reliability: unreliable");
    assert.equal((await workflow("unreliable")).status, "INTERNAL_REVIEW");
    console.log("PASS finished evidence warning, reasoned rejection and persistence after reload");
  } else if (decisionChecks) {
    await send("Page.navigate", { url: origin + "/approvals/" });
    await contains("Manager approvals");
    await choose("Simulated role", "manager");
    await contains("Manager financial controls");
    await fill("Reviewer name", "Lifecycle rejecting manager");
    await choose("Decision", "REJECTED");
    const reject = "Reject \u2014 block payment and request a report";
    await run(() => {
      const original = window.fetch;
      window.fetch = (url, init) => {
        if (!String(url).endsWith("/decision")) return original(url, init);
        window.fetch = original;
        const body = { ...JSON.parse(init.body), decision: "APPROVED" };
        return original(url, { ...init, body: JSON.stringify(body) });
      };
    });
    await click(reject);
    await contains("an approval comment is required");
    assert.equal(await run(() => location.pathname), "/approvals/");
    assert.equal((await workflow("lifecycle")).decision, null);
    console.log("PASS HTTP 409 remains visible on Approvals");

    await fill("Reviewer name", "Synthetic failing manager");
    await click(reject);
    await contains("Database operation interrupted.");
    assert.equal(await run(() => location.pathname), "/approvals/");
    assert.equal((await workflow("lifecycle")).decision, null);
    console.log("PASS genuine HTTP 503 remains visible on Approvals");

    await fill("Reviewer name", "Lifecycle rejecting manager");
    await run((id) => {
      const original = window.fetch;
      window.decisionRequests = 0;
      let committed = false;
      window.fetch = async (...args) => {
        const path = new URL(String(args[0]), location.origin).pathname;
        if (path === "/api/verifications/" + id + "/decision") {
          window.decisionRequests++;
          const response = await original(...args);
          committed = response.ok;
          return response;
        }
        if (committed && path === "/api/workflows/" + id) {
          throw Error("Synthetic outcome reload failure");
        }
        return original(...args);
      };
    }, ids.lifecycle);
    await click(reject, true);
    const refreshWarning = "The operation was recorded. Refresh to see the stored outcomes before continuing.";
    await contains(refreshWarning);
    assert.equal(await run(() => location.pathname), "/approvals/");
    assert.equal(await visible(reject), false);
    const committed = await workflow("lifecycle");
    assert.equal(committed.decision, "REJECTED");
    assert.deepEqual(committed.actions.map((action) => action.status), ["DONE", "DONE"]);
    await contains("View verification"); // The queue poll removed the reviewed card.
    await contains(refreshWarning);
    assert.equal(await run(() => location.pathname), "/approvals/");
    assert.equal(await run(() => window.decisionRequests), 1);
    console.log("PASS committed decision reload failure keeps warning on Approvals after queue refresh");

    await send("Page.navigate", { url: origin + "/approvals/" });
    await contains("Manager approvals");
    await choose("Simulated role", "manager");
    await click("All pending");
    await fill("Reviewer name", "Warning case manager");
    await choose("Decision", "OVERRIDDEN");
    await fill("Written justification", "Synthetic review");
    await click("Override \u2014 hold for internal review");
    await wait(() => run((id) => new URLSearchParams(location.search).get("id") === id, ids.warning), "warning destination");
    const warning = "Its audit JSON still needs synchronization.";
    await contains(warning);
    await send("Page.reload");
    await contains(warning);
    assert.equal((await workflow("warning")).decision, "OVERRIDDEN");
    console.log("PASS successful outcome reload navigates from Approvals and preserves the audit warning");
  } else {
    await navigate("lifecycle", "manager");
    await contains("Manager financial controls");
    await fill("Reviewer name", "Lifecycle rejecting manager");
    await choose("Decision", "REJECTED");
    await run(() => {
      const original = window.fetch;
      window.fetch = async (...args) => {
        const result = await original(...args);
        if (String(args[0]).endsWith("/decision") && result.ok) {
          window.fetch = original;
          throw Error("Synthetic lost decision response");
        }
        return result;
      };
    });
    await click("Reject — block payment and request a report");
    await contains("recorded decision was recovered");
    await contains("Report awaiting approval");
    await contains("Ledger · payment blocked");
    await contains("Discrepancy report draft · DONE");
    await contains("Version 1");
    const original = await meta("lifecycle");
    assert.equal((await workflow("lifecycle")).status, "REPORT_AWAITING_APPROVAL");
    assert.equal(original.version, 1);
    assert.equal(original.approval, null);
    await named("Lifecycle first approver");
    assert.equal(await canApprove(), false);
    await preview(original);
    await click(approvalLabel);
    await contains("Approved by Lifecycle first approver");
    assert.equal((await meta("lifecycle")).approval.reviewer, "Lifecycle first approver");
    console.log("PASS pending verification is rejected, payment is blocked and the automatic v1 PDF is previewed and approved");

    await fill("Revision reviewer name", "Lifecycle requesting manager");
    await fill("Revision reason", "Add the checked synthetic invoice identifier");
    await click("Request revision");
    await contains("Revision pending. Supplier communication is blocked.");
    await choose("Simulated role", "procurement");
    await contains("Requested by Lifecycle requesting manager");
    await fill("Revision reviewer name", "Lifecycle buyer");
    await fill("Invoice number", "SYN-INV-204");
    await choose("Evidence for Invoice number", JSON.stringify(["Receipt.pdf", 12]));
    await fill("Requested corrective actions", "Please review the listed discrepancies.");
    await click("Save proposed edits");
    await contains("Proposed by Lifecycle buyer");
    assert.equal(await visible("Publish new draft version"), false);
    await choose("Simulated role", "manager");
    await contains("Proposed by Lifecycle buyer");
    await fill("Revision reviewer name", "Lifecycle publisher");
    await click("Publish new draft version");
    await contains("Version 2");
    await contains("Awaiting report approval");
    const revised = await meta("lifecycle");
    assert.equal(revised.version, 2);
    assert.equal(revised.approval, null);
    assert.notEqual(revised.sha256, original.sha256);
    const oldPreview = await fetch(apiReport("lifecycle") + "/preview?" + new URLSearchParams(target(original)));
    assert.equal(oldPreview.status, 409);
    await named("Lifecycle fresh approver");
    assert.equal(await canApprove(), false);
    await preview(revised);
    await click(approvalLabel);
    await contains("Approved by Lifecycle fresh approver");
    console.log("PASS procurement proposal becomes an immutable revision and a manager approves the freshly previewed v2");

    await choose("Simulated role", "procurement");
    await contains("Supplier communication");
    await fill("Communication reviewer name", "Lifecycle dispatch buyer");
    await fill("Supplier email address", recipient);
    assert.equal(await enabled("Confirm recipient"), false);
    await check("I verified this supplier recipient.");
    await click("Confirm recipient");
    await contains("Confirmed by Lifecycle dispatch buyer");
    await click("Export local email draft");
    await contains("Local email draft exported by Lifecycle dispatch buyer");
    const exported = await state("lifecycle");
    assert.equal(exported.version, 2);
    assert.equal(exported.sha256, revised.sha256);
    assert.equal(exported.dispatch, null);
    assert.equal(await enabled("Record actual dispatch"), false);
    const downloads = join(dir, "downloads");
    await mkdir(downloads, { recursive: true });
    const result = await send("Browser.setDownloadBehavior", { behavior: "allow", downloadPath: downloads });
    if (result.error) {
      const fallback = await send("Page.setDownloadBehavior", { behavior: "allow", downloadPath: downloads });
      assert.equal(fallback.error, undefined);
    }
    await click("Download .eml");
    const name = exported.report_id + "-v2.eml";
    const draft = await wait(() => readFile(join(downloads, name)), "downloaded version 2 email");
    assert.equal(createHash("sha256").update(draft).digest("hex"), exported.export.export_sha256);
    const message = draft.toString("ascii");
    assert.match(message, /X-Unsent: 1/);
    const attachment = message.match(/Content-Type: application\/pdf\r\n[\s\S]*?\r\n\r\n([A-Za-z0-9+/=\r\n]+)\r\n--aod-/);
    assert.ok(attachment, "Expected the generated draft to contain a base64 PDF part");
    assert.equal(createHash("sha256").update(Buffer.from(attachment[1], "base64")).digest("hex"), revised.sha256);
    assert.equal((await workflow("lifecycle")).status, "REPORT_APPROVED_AWAITING_DISPATCH");
    console.log("PASS confirmed recipient and local v2 email download match the export hash before dispatch is recorded");

    await fill("Dispatch reference (optional)", "Synthetic A38 attestation");
    await check("I already sent this report to the confirmed recipient outside the app.");
    await contains("Send the draft externally");
    await contains("Report approved, awaiting dispatch");
    await run(() => {
      const original = window.fetch;
      window.fetch = async (...args) => {
        const result = await original(...args);
        if (String(args[0]).endsWith("/communication/dispatch") && result.ok) {
          window.fetch = original;
          throw Error("Synthetic lost dispatch response");
        }
        return result;
      };
    });
    await click("Record actual dispatch");
    await contains("Awaiting corrected invoice");
    await showHistory();
    await contains("supplier dispatch confirmed");
    console.log("PASS persisted status and history refresh after a lost dispatch response");
    await contains("External dispatch confirmed by Lifecycle dispatch buyer");
    await contains("Revisions are closed");
    await navigate("lifecycle", "manager");
    await contains("External dispatch confirmed by Lifecycle dispatch buyer");
    assert.equal(await visible("Request revision"), false);
    const denied = await fetch(apiReport("lifecycle") + "/revision/request", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...target(revised), reviewer: "Lifecycle manager", role: "manager", reason: "Synthetic" }),
    });
    assert.equal(denied.status, 409);
    const confirmed = await state("lifecycle");
    assert.equal(confirmed.dispatch.dispatch_reference, "Synthetic A38 attestation");
    assert.equal(confirmed.dispatch.export_sha256, exported.export.export_sha256);
    assert.equal((await workflow("lifecycle")).status, "AWAITING_CORRECTED_INVOICE");
    const events = await history("lifecycle");
    assert.deepEqual(events.map(event => event.new_status).filter(Boolean), [
      "REPORT_DRAFT_PENDING", "REPORT_AWAITING_APPROVAL", "REPORT_APPROVED_AWAITING_DISPATCH",
      "REPORT_DRAFT_PENDING", "REPORT_AWAITING_APPROVAL", "REPORT_APPROVED_AWAITING_DISPATCH",
      "AWAITING_CORRECTED_INVOICE",
    ]);
    assert.equal(events.filter(event => event.event_type === "SUPPLIER_DISPATCH_CONFIRMED").length, 1);
    console.log("PASS separate synthetic dispatch attestation persists with all seven history transitions");
  }
} finally {
  ws?.close();
  chrome.kill();
}
