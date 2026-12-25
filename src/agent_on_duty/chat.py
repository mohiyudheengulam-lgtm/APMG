"""Chat mode: a conversational front door to the existing workflow.

The chat never decides anything itself. Commands are recognised deterministically and mapped onto the same
endpoints the other pages use (queue a verification, show the decision controls, list pending work). Questions
about a finished verification are answered by the local model from the saved record and report only — the
checks are not re-run.
"""

import json
import re
from dataclasses import dataclass

import ollama

from agent_on_duty.agent.react import MODEL

PACKAGE_RE = re.compile(r"\b(PKG-\d{3})\b", re.I)
VERIFICATION_RE = re.compile(r"\b([0-9a-f]{12})\b")
VERIFY_RE = re.compile(r"\b(verify|check|run|start)\b", re.I)
PATH_A_RE = re.compile(r"\b(path\s*a|rag|vector)\b", re.I)
ASSISTED_RE = re.compile(r"\b(assisted|fast)\b", re.I)
PENDING_RE = re.compile(r"\b(pending|attention|approvals?|to\s*do|waiting|open\s+cases?)\b", re.I)
DECIDE_RE = re.compile(r"\b(approve|reject|override|decide|decision|block)\b", re.I)
EMAIL_RE = re.compile(r"\b(e-?mail|supplier\s+communication|send|dispatch)\b", re.I)
SHOW_RE = re.compile(r"\b(show|open|view|look\s+at|switch\s+to)\b", re.I)
HELP_RE = re.compile(r"^\s*(help|hi|hello|hey|what can you do)\b", re.I)
QUESTION_RE = re.compile(r"(\?\s*$)|^\s*(why|what|which|how|who|when|where|did|does|do|is|was|were|should|can|could)\b", re.I)

ANSWER_OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 512}
MAX_HISTORY = 6

SYSTEM_PROMPT = """You are the assistant of Agent On Duty, a local accounts-payable verification system.
Answer questions about ONE finished verification using only the case file below. The checks are already done:
never recalculate, never guess, never invent documents, clauses or amounts. If the case file does not contain
the answer, say so. Cite documents as "file.pdf page N" when the case file names them. Keep answers short
(at most 5 sentences or a short list). You cannot approve, reject, pay or send email; if asked, say that a
manager does this in the decision controls shown in the chat."""

HELP = ("I can start a verification (\"verify PKG-003 with OKF\"), list what needs attention (\"what is pending?\"), "
        "and answer questions about a finished verification from its saved record and report "
        "(\"why was it flagged?\", \"which clause was cited?\"). Decisions and supplier emails stay with a manager: "
        "say \"reject it\" or \"draft the email\" and I will open the controls.")


@dataclass
class Intent:
    kind: str                      # verify | pending | decide | email | show | question | help
    package: str | None = None
    decision: str | None = None    # decide: the control to preselect (the manager still submits it)
    path: str = "B"
    assisted: bool = False
    verification_id: str | None = None


def parse(message: str) -> Intent:
    """Map a chat message to an intent with plain rules; the language model is only used to answer questions."""
    package = (m.group(1).upper() if (m := PACKAGE_RE.search(message)) else None)
    vid = m.group(1) if (m := VERIFICATION_RE.search(message)) else None
    if package and VERIFY_RE.search(message):
        return Intent("verify", package=package, path="A" if PATH_A_RE.search(message) else "B",
                      assisted=bool(ASSISTED_RE.search(message)))
    if HELP_RE.search(message):
        return Intent("help")
    if PENDING_RE.search(message) and not (package or vid) and not DECIDE_RE.search(message):
        return Intent("pending")
    if QUESTION_RE.search(message):  # "what did the manager decide?" asks about the record; it is not a command
        return Intent("question", package=package, verification_id=vid)
    if m := DECIDE_RE.search(message):
        word = m.group(1).lower()
        decision = {"approve": "APPROVED", "reject": "REJECTED", "block": "REJECTED", "override": "OVERRIDDEN"}.get(word)
        return Intent("decide", package=package, verification_id=vid, decision=decision)
    if EMAIL_RE.search(message):
        return Intent("email", package=package, verification_id=vid)
    if (package or vid) and (SHOW_RE.search(message) or len(message.split()) <= 3):
        return Intent("show", package=package, verification_id=vid)
    return Intent("question", package=package, verification_id=vid)


def _line(finding: dict) -> str:
    parts = [finding.get("flag", "")]
    if finding.get("item_no"):
        parts.append(f"item {finding['item_no']}")
    if finding.get("expected") or finding.get("actual"):
        parts.append(f"expected {finding.get('expected')}, invoiced {finding.get('actual')}")
    if finding.get("amount"):
        parts.append(f"impact {finding['amount']} EUR")
    if finding.get("formula"):
        parts.append(f"({finding['formula']})")
    cites = ", ".join(f"{e['document']} page {e['page']}" for e in finding.get("evidence") or [])
    return " · ".join(p for p in parts if p) + (f" — evidence: {cites}" if cites else "")


def case_file(row: dict, audit: dict, workflow_status: str | None, report: dict | None) -> str:
    """Plain-text summary of everything saved for one verification: the only context the model gets."""
    out = [f"Verification {row['id']} · package {row['package_id']} · retrieval path {row['path']} "
           f"({'OKF concept files' if row['path'] == 'B' else 'vector RAG'}) · run status {row['run_status']}",
           f"Recommendation: {row.get('recommendation') or 'none (the run did not produce a valid result)'}"]
    findings = audit.get("findings") or []
    out += ["Findings:"] + [f"- {_line(f)}" for f in findings] if findings else ["Findings: none"]
    for c in audit.get("cited_clauses") or []:
        verdict = "allowed" if c.get("allowed") else "not allowed"
        out.append(f"Surcharge '{c.get('label')}' judged {verdict} citing {c.get('document')} page {c.get('page')}"
                   + (f": {c['reason']}" if c.get("reason") else ""))
    for doc_type, values in (audit.get("submitted_values") or {}).items():
        lines = values.get("lines") or []
        out.append(f"Submitted {doc_type} ({values.get('document')}): {len(lines)} line(s)"
                   + (f", surcharges {json.dumps(values['surcharges'])}" if values.get("surcharges") else ""))
    for note in audit.get("notes") or []:
        out.append(f"Note: {note}")
    out.append(f"Agent effort: {len(audit.get('steps') or [])} steps, {audit.get('seconds_total', 0):.0f} s, "
               f"{audit.get('prompt_tokens_total', 0)} input tokens, {audit.get('invalid_tool_calls', 0)} rejected tool calls")
    if row.get("decision"):
        out.append(f"Manager decision: {row['decision']} by {row.get('reviewer')}"
                   + (f", reason: {row['override_reason']}" if row.get("override_reason") else ""))
    else:
        out.append("Manager decision: not yet recorded (pending review)")
    if workflow_status:
        out.append(f"Workflow status: {workflow_status}")
    if report:
        approval = report.get("approval")
        out.append(f"Discrepancy report {report['report_id']} version {report['version']}: "
                   + (f"approved by {approval['reviewer']}" if approval else "not yet approved")
                   + ("; supplier dispatch confirmed" if report.get("dispatched") else ""))
        out += ["Report text:", report["text"][:4000]]
    return "\n".join(out)


@dataclass
class Answer:
    text: str
    prompt_tokens: int = 0
    seconds: float = 0.0


def answer(question: str, context: str, history: list[dict] | None = None,
           client: ollama.Client | None = None) -> Answer:
    """One grounded model call: system prompt + case file + the last few chat turns + the question."""
    client = client or ollama.Client()
    messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\nCASE FILE\n" + context}]
    for turn in (history or [])[-MAX_HISTORY:]:
        if turn.get("role") in ("user", "assistant") and isinstance(turn.get("content"), str):
            messages.append({"role": turn["role"], "content": turn["content"][:2000]})
    messages.append({"role": "user", "content": question})
    resp = client.chat(model=MODEL, messages=messages, options=ANSWER_OPTIONS, think=False)
    text = re.sub(r"<think>.*?</think>", "", resp.message.content or "", flags=re.S).strip()
    return Answer(text=text or "I could not find that in the saved record.",
                  prompt_tokens=resp.prompt_eval_count or 0,
                  seconds=round((resp.total_duration or 0) / 1e9, 1))
