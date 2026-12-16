"""Agent loop with a scripted model (no LLM): recommendation, guards, context compaction, assisted mode."""

import json

from ollama import ChatResponse, Message

from agent_on_duty import pipeline
from agent_on_duty.agent.react import ReadArgs, RunStatus, Verifier
from agent_on_duty.extraction.extract import OCRStatus, extract_package


class ScriptedModel:
    """Plays back one list of tool calls per turn and records the messages it was sent."""

    def __init__(self, turns):
        self.turns, self.seen_messages = list(turns), []

    def chat(self, messages, **_):
        self.seen_messages.append([dict(m) for m in messages])
        turn = self.turns.pop(0)
        if isinstance(turn, str):  # the model wrote text instead of calling a tool
            return ChatResponse(message=Message(role="assistant", content=turn), prompt_eval_count=1, eval_count=1)
        calls = [Message.ToolCall(function=Message.ToolCall.Function(name=n, arguments=a)) for n, a in turn]
        return ChatResponse(message=Message(role="assistant", content="", tool_calls=calls), prompt_eval_count=1, eval_count=1)


def _combined(packages):
    pdir = next(p for p in packages if json.loads((p / "ground_truth.json").read_text())["case_type"] == "combined")
    return pdir, json.loads((pdir / "ground_truth.json").read_text())


def _submit(gt, doc_type):
    f = gt["fields"][doc_type]
    args = {"doc_type": doc_type, "document": gt["documents"][doc_type], "lines": f["lines"]}
    if doc_type == "invoice":
        args["surcharges"] = f["surcharges"]
    return ("submit_document", args)


def _bundle(pdir, tmp_path, library):
    """Path B through the real pipeline: package bundle + MSA/guideline mounted from the contract library."""
    pipeline.prepare(pdir, "B", tmp_path / "index", lib=library)
    return pipeline.retrieval_for(pdir, "B", tmp_path / "index", lib=library)


def _surcharge_file(tools):
    return next(f.name for f in tools.bundle.mounts["msa"].iterdir() if "surcharge" in f.name)


def test_research_mode_finds_all_flags_and_compacts(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    tools = _bundle(pdir, tmp_path, library)
    clause = gt["msa_clauses"]["surcharges"]
    sc = gt["fields"]["invoice"]["surcharges"][0]
    model = ScriptedModel([
        [("read", {"path": ["invoice.md", "purchase_order.md", "goods_receipt.md"]})],
        [_submit(gt, "invoice"), _submit(gt, "purchase_order"), _submit(gt, "goods_receipt"), ("run_checks", {})],
        [("read", {"paths": [f"msa/{_surcharge_file(tools)}"]})],
        [("check_surcharge", {"label": sc["label"], "amount": sc["amount"], "allowed": False,
                              "clause_document": clause["document"], "clause_page": clause["page"], "reason": "not pre-approved"})],
        [("finish", {})],
    ])
    run = Verifier(pdir.name, tools).verify(client=model)
    assert run.status == RunStatus.FINISHED and run.invalid_tool_calls == 0
    assert run.recommendation.label == gt["expected_recommendation"]
    # after submission the first read result (invoice/PO/GR) is replaced by a note in later turns
    assert run.compactions >= 1
    later = model.seen_messages[2]
    first_read = next(m for m in later if m.get("role") == "tool")
    assert first_read["content"].startswith("[Earlier read result")


def test_unretrieved_values_are_rejected(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    model = ScriptedModel([[_submit(gt, "invoice")], [("finish", {})]] + [[("finish", {})]] * 8)
    run = Verifier(pdir.name, _bundle(pdir, tmp_path, library)).verify(client=model)
    assert run.invalid_tool_calls >= 2 and run.recommendation is None


def test_document_named_with_its_source_label_is_accepted(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    labelled = []
    for doc_type, form in (("invoice", "source: {}"), ("purchase_order", "[source: {} page 1]"),
                           ("goods_receipt", "SOURCE: {}")):
        name, args = _submit(gt, doc_type)
        labelled.append((name, args | {"document": form.format(args["document"])}))
    model = ScriptedModel([
        [("read", {"path": ["invoice.md", "purchase_order.md", "goods_receipt.md"]})],
        labelled + [("run_checks", {})],
    ] + [[("finish", {})]] * 8)
    run = Verifier(pdir.name, _bundle(pdir, tmp_path, library)).verify(client=model)
    assert {v["document"] for v in run.submitted.values()} == {
        gt["documents"][t] for t in ("invoice", "purchase_order", "goods_receipt")}


def test_assisted_mode_only_needs_the_msa(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    tools = _bundle(pdir, tmp_path, library)
    clause = gt["msa_clauses"]["surcharges"]
    sc = gt["fields"]["invoice"]["surcharges"][0]
    model = ScriptedModel([
        [("read", {"path": f"msa/{_surcharge_file(tools)}"})],
        [("check_surcharge", {"label": sc["label"], "amount": sc["amount"], "allowed": False,
                              "clause_document": clause["document"], "clause_page": clause["page"], "reason": "x"})],
        [("finish", {})],
    ])
    run = Verifier(pdir.name, tools, assisted=extract_package(pdir)).verify(client=model)
    assert run.mode == "assisted" and run.status == RunStatus.FINISHED
    assert run.recommendation.label == gt["expected_recommendation"]
    assert "were already extracted" in model.seen_messages[0][1]["content"]


def test_tool_call_written_as_text_is_executed(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    tools = _bundle(pdir, tmp_path, library)
    clause = gt["msa_clauses"]["surcharges"]
    sc = gt["fields"]["invoice"]["surcharges"][0]
    model = ScriptedModel([
        [("read", {"path": f"msa/{_surcharge_file(tools)}"})],
        [("check_surcharge", {"label": sc["label"], "amount": sc["amount"], "allowed": False,
                              "clause_document": clause["document"], "clause_page": clause["page"], "reason": "x"})],
        '{"name": "finish", "arguments": {}}',
    ])
    run = Verifier(pdir.name, tools, assisted=extract_package(pdir)).verify(client=model)
    assert run.status == RunStatus.FINISHED
    assert run.recommendation.label == gt["expected_recommendation"]


def test_missing_documents_come_from_the_package_listing(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    documents = pipeline.prepare(pdir, "B", tmp_path / "index", lib=library)["documents"]
    verifier = Verifier(pdir.name, _bundle(pdir, tmp_path, library),
                        documents=[d for d in documents if d["type"] != "goods_receipt"])
    assert verifier.missing == {"goods_receipt"}
    assert "Not in this package" in verifier._task()
    assert verifier.dispatch("report_missing", {"doc_type": "invoice"}).startswith("Error")
    assert "no goods receipt" in verifier.dispatch(*_submit(gt, "goods_receipt"))


def test_document_of_another_type_is_rejected(packages, library, tmp_path):
    pdir, gt = _combined(packages)
    documents = pipeline.prepare(pdir, "B", tmp_path / "index", lib=library)["documents"]
    verifier = Verifier(pdir.name, _bundle(pdir, tmp_path, library), documents=documents)
    name, args = _submit(gt, "goods_receipt")
    result = verifier.dispatch(name, args | {"document": gt["documents"]["delivery_note"]})
    assert "is a delivery note, not a goods receipt" in result


def test_ocr_failure_is_visible_on_verification_record(packages, library, tmp_path, monkeypatch):
    pdir = packages[0]
    index_root = tmp_path / "index"
    pipeline.prepare(pdir, "B", index_root, lib=library)
    extracted = extract_package(pdir)
    extracted.documents[0].pages[0].ocr = True
    extracted.documents[0].pages[0].ocr_status = OCRStatus.FAILED
    extracted.documents[0].pages[0].ocr_error = "simulated OCR failure"
    monkeypatch.setattr(pipeline, "extract_package", lambda _: extracted)
    model = ScriptedModel([[("finish", {})] for _ in range(10)])

    run, _ = pipeline.verify(pdir, "B", index_root, lib=library, client=model)

    assert run.ocr_metrics["ocr_failed_pages"] == 1
    assert run.ocr_metrics["documents_affected_by_ocr_failures"] == 1
    assert any("OCR evidence is incomplete" in note for note in run.notes)


def test_read_args_json_array_string_paths():
    args = ReadArgs(paths='["invoice.md", "purchase_order.md"]')
    assert args.all_paths() == ["invoice.md", "purchase_order.md"]


def test_read_args_json_array_string_path():
    args = ReadArgs(path='["invoice.md", "goods_receipt.md"]')
    assert args.all_paths() == ["invoice.md", "goods_receipt.md"]


def test_read_args_scalar_and_list_preserved():
    assert ReadArgs(path="invoice.md").all_paths() == ["invoice.md"]
    assert ReadArgs(
        paths=["invoice.md", "purchase_order.md"]
    ).all_paths() == ["invoice.md", "purchase_order.md"]


def test_read_args_dictionary_normalisation_preserved():
    args = ReadArgs(
        paths={
            "invoice": "invoice.md",
            "other": ["purchase_order.md", "goods_receipt.md"],
        }
    )
    assert args.all_paths() == [
        "invoice.md", "purchase_order.md", "goods_receipt.md"
    ]


def test_read_args_malformed_json_preserved():
    raw = '["invoice.md"'
    args = ReadArgs(paths=raw)
    assert args.paths == raw
    assert args.all_paths() == [raw]


def test_read_args_mixed_type_json_preserved():
    raw = '["invoice.md", 123]'
    args = ReadArgs(path=raw)
    assert args.path == raw
    assert args.all_paths() == [raw]


def test_read_args_combined_five_file_limit():
    args = ReadArgs(
        paths='["a.md", "b.md", "c.md", "d.md"]',
        path='["e.md", "f.md"]',
    )
    assert args.all_paths() == [
        "a.md", "b.md", "c.md", "d.md", "e.md"
    ]


def test_wrong_msa_path_lists_the_section_files(packages, library, tmp_path):
    pdir, _ = _combined(packages)
    tools = _bundle(pdir, tmp_path, library)
    result = Verifier(pdir.name, tools).dispatch("read", {"paths": ["msa/MSA-LFT-PKV-2026-01.pdf"]})
    assert result.startswith("Error") and f"msa/{_surcharge_file(tools)}" in result
