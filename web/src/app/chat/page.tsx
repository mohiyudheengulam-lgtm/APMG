"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Bot, CheckCircle2, MessageSquare, Send, User, X, XCircle } from "lucide-react";
import { api, Audit, Job, useApi } from "@/lib/api";
import { eur, num, secs } from "@/lib/format";
import { useWorkflowRole } from "@/components/shell";
import { Card, FlagChips, PageHeader, PathBadge, Spinner } from "@/components/ui";
import { Findings, StepList } from "@/components/evidence";
import { DecisionForm } from "@/components/decision";

type Action =
  | { type: "job"; job_id: string }
  | { type: "verification"; verification_id: string }
  | { type: "decision"; verification_id: string; decision?: "APPROVED" | "REJECTED" | "OVERRIDDEN" }
  | { type: "list"; items: { id: string; package_id: string; path: "A" | "B"; recommendation: string | null; flags: string[]; impact_eur: number }[] };
type Reply = { intent: string; reply: string; actions: Action[]; verification_id: string | null;
  grounding?: { report: boolean; seconds: number; prompt_tokens: number } };
type Message = { id: number; role: "user" | "assistant"; text: string; actions?: Action[]; grounding?: Reply["grounding"]; busy?: boolean };
type Detail = { row: { id: string; package_id: string; path: string }; audit: Audit };

const STORE = "aod-chat";
const SUGGESTIONS = ["Verify PKG-003 with OKF", "What is pending?", "Why was it flagged?", "What does the report say?",
  "Reject it", "Draft the supplier email"];
const WELCOME: Message = { id: 0, role: "assistant", text:
  "Hi! I run on this laptop and work with the same agent as the rest of the app. Ask me to verify a package, show what " +
  "is pending, or explain a finished verification. I answer from the saved record and report; I never approve, " +
  "reject, pay or send email myself." };

function load(): { messages: Message[]; vid: string | null } {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE) ?? "null");
    if (saved?.messages?.length) return saved;
  } catch {}
  return { messages: [WELCOME], vid: null };
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([WELCOME]);
  const [vid, setVid] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const saved = load();
    setMessages(saved.messages.map((m) => ({ ...m, busy: false })));
    setVid(saved.vid);
  }, []);
  useEffect(() => {
    try {
      sessionStorage.setItem(STORE, JSON.stringify({ messages: messages.slice(-60), vid }));
    } catch {}
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, vid]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    const history = messages.filter((m) => m.id !== 0 && !m.busy).slice(-6).map((m) => ({ role: m.role, content: m.text }));
    const id = Date.now();
    setMessages((ms) => [...ms, { id, role: "user", text: message }, { id: id + 1, role: "assistant", text: "", busy: true }]);
    setInput("");
    setBusy(true);
    try {
      const r = await api<Reply>("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, verification_id: vid, history }) });
      if (r.verification_id) setVid(r.verification_id);
      setMessages((ms) => ms.map((m) => m.id === id + 1 ? { ...m, busy: false, text: r.reply, actions: r.actions, grounding: r.grounding } : m));
    } catch (e) {
      setMessages((ms) => ms.map((m) => m.id === id + 1 ? { ...m, busy: false,
        text: `Cannot reach the local API (${e instanceof Error ? e.message : e}). Start it with scripts/dev.sh.` } : m));
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setMessages([WELCOME]);
    setVid(null);
  }

  return (
    <>
      <PageHeader title="Chat" sub="Talk to the agent. Commands run the same workflow as the other pages; decisions stay with a manager."
        right={<button onClick={reset} className="rounded-full bg-tile px-4 py-2 text-sm font-semibold text-ink-2 hover:text-ink">New chat</button>} />
      <div className="mx-auto flex max-w-4xl flex-col gap-4">
        {messages.map((m) => <Bubble key={m.id} message={m} onPick={(v) => send(`open ${v}`)} onJobDone={setVid} />)}
        <div ref={bottom} />
      </div>
      <div className="sticky bottom-0 mx-auto mt-6 max-w-4xl bg-canvas/90 pt-3 pb-2 backdrop-blur">
        {vid && <Context vid={vid} onClear={() => setVid(null)} />}
        <div className="mb-2 flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button key={s} onClick={() => send(s)} disabled={busy}
              className="rounded-full border border-line bg-tile px-3 py-1 text-xs font-medium text-ink-2 hover:border-primary-deep hover:text-ink disabled:opacity-50">
              {s}
            </button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(input); }} className="flex gap-2">
          <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about an invoice, or say “verify PKG-008”…"
            aria-label="Chat message" maxLength={2000}
            className="flex-1 rounded-full border border-line bg-white px-5 py-3 text-[15px] outline-none focus:ring-2 focus:ring-primary" />
          <button type="submit" disabled={busy || !input.trim()} aria-label="Send"
            className="btn-primary inline-flex items-center gap-2 px-5 py-3 text-sm font-semibold disabled:opacity-50">
            <Send size={16} /> Send
          </button>
        </form>
      </div>
    </>
  );
}

function Context({ vid, onClear }: { vid: string; onClear: () => void }) {
  const { data } = useApi<Detail>(`/api/verifications/${vid}`);
  return (
    <div className="mb-2 flex items-center gap-2 text-xs text-ink-2">
      <MessageSquare size={13} /> Talking about
      <span className="inline-flex items-center gap-1.5 rounded-full bg-tile px-2.5 py-1 font-semibold text-ink">
        {data ? <>{data.row.package_id} <PathBadge path={data.row.path} /></> : vid}
        <button onClick={onClear} aria-label="Stop talking about this verification" className="text-ink-2 hover:text-ink"><X size={13} /></button>
      </span>
    </div>
  );
}

function Bubble({ message, onPick, onJobDone }: { message: Message; onPick: (vid: string) => void; onJobDone: (vid: string) => void }) {
  const mine = message.role === "user";
  return (
    <div className={`flex gap-3 ${mine ? "flex-row-reverse" : ""}`}>
      <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${mine ? "bg-surface-2 text-ink" : "bg-primary text-on-primary"}`}>
        {mine ? <User size={16} /> : <Bot size={16} />}
      </span>
      <div className={`flex min-w-0 flex-1 flex-col gap-2 ${mine ? "items-end" : "items-start"}`}>
        <div className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px] break-words whitespace-pre-wrap ${mine ? "bg-primary-soft text-ink" : "tile"}`}>
          {message.busy ? <Spinner label="Thinking…" /> : message.text}
          {message.grounding && (
            <div className="mt-1.5 text-[11px] text-ink-2">
              Answered from the saved record{message.grounding.report ? " and report" : ""} · {secs(message.grounding.seconds)} · {num(message.grounding.prompt_tokens)} tokens
            </div>
          )}
        </div>
        {message.actions?.map((a, i) => (
          <div key={i} className="w-full">
            {a.type === "job" && <JobCard id={a.job_id} onDone={onJobDone} />}
            {a.type === "verification" && <VerificationCard id={a.verification_id} />}
            {a.type === "decision" && <DecisionCard id={a.verification_id} decision={a.decision} />}
            {a.type === "list" && <ListCard items={a.items} onPick={onPick} />}
          </div>
        ))}
      </div>
    </div>
  );
}

function JobCard({ id, onDone }: { id: string; onDone: (vid: string) => void }) {
  const [job, setJob] = useState<Job>();
  const [error, setError] = useState(false);
  // poll until the run ends; only a run seen in progress switches the chat context (not one restored from history)
  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let sawRunning = false;
    const tick = async () => {
      try {
        const j = await api<Job>(`/api/jobs/${id}`);
        if (!alive) return;
        setJob(j);
        if (j.status !== "done" && j.status !== "error") {
          sawRunning = true;
          timer = setTimeout(tick, 1500);
        } else if (sawRunning && j.verification_id) {
          onDone(j.verification_id);
        }
      } catch {
        if (alive) setError(true);
      }
    };
    tick();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, onDone]);  // onDone is the page's state setter, so it never changes

  if (error) return <p className="text-sm text-ink-2">This run is no longer in the queue (the API was restarted).</p>;
  if (!job) return <Spinner label="Queued…" />;
  const seconds = job.steps.reduce((s, x) => s + x.seconds, 0);
  return (
    <Card title={`${job.package} · agent run`} right={
      job.status === "done" ? <span className="inline-flex items-center gap-1 text-xs font-semibold text-good"><CheckCircle2 size={14} /> Saved for review</span>
        : job.status === "error" ? <span className="inline-flex items-center gap-1 text-xs font-semibold text-bad"><XCircle size={14} /> Failed</span>
        : <Spinner label={`${job.stage} · step ${job.steps.length}/10 · ${secs(seconds)}`} />}>
      {job.error && <p className="mb-2 text-sm text-bad">{job.error}</p>}
      <StepList steps={job.steps} live={job.status !== "done"} />
      {job.status === "done" && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-surface px-3 py-2 text-sm">
          <FlagChips recommendation={job.recommendation ?? null} />
          <span className="text-ink-2">Ask me why, or say “reject it”.</span>
          <Link href={`/verifications/view?id=${job.verification_id}`} className="font-semibold text-link hover:underline">Full evidence</Link>
        </div>
      )}
    </Card>
  );
}

function VerificationCard({ id }: { id: string }) {
  const { data, error } = useApi<Detail>(`/api/verifications/${id}`);
  if (error) return <p className="text-sm text-bad">{error}</p>;
  if (!data) return <Spinner label="Loading…" />;
  return (
    <Card title={`${data.row.package_id} · verification ${id}`}
      right={<span className="flex items-center gap-2"><PathBadge path={data.row.path} /><FlagChips recommendation={data.audit.recommendation ?? null} /></span>}>
      <Findings findings={data.audit.findings} />
      <Link href={`/verifications/view?id=${id}`} className="mt-3 inline-block text-sm font-semibold text-link hover:underline">Full evidence and source documents</Link>
    </Card>
  );
}

function DecisionCard({ id, decision }: { id: string; decision?: "APPROVED" | "REJECTED" | "OVERRIDDEN" }) {
  const role = useWorkflowRole();
  return (
    <div className="flex flex-col gap-2">
      {role !== "manager" && <p className="text-xs text-ink-2">Select <b>Manager</b> as the simulated role (top right) to use these controls.</p>}
      <DecisionForm id={id} source="app" onDone={() => {}} initialDecision={decision} />
    </div>
  );
}

function ListCard({ items, onPick }: { items: Extract<Action, { type: "list" }>["items"]; onPick: (vid: string) => void }) {
  if (!items.length) return null;
  return (
    <ul className="tile divide-y divide-line px-2 py-1 text-sm">
      {items.map((r) => (
        <li key={r.id}>
          <button onClick={() => onPick(r.id)} className="flex w-full items-center justify-between gap-2 rounded-xl px-2 py-2 text-left hover:bg-surface">
            <span className="flex items-center gap-2"><b>{r.package_id}</b> <PathBadge path={r.path} /></span>
            <span className="flex items-center gap-2">
              <FlagChips recommendation={r.recommendation} flags={r.flags.length ? r.flags : undefined} />
              <span className="num w-16 text-right text-ink-2">{eur(r.impact_eur)}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
