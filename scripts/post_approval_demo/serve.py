"""Serve the existing synthetic workflow fixtures and a static frontend on loopback."""

import argparse
import json
import os
import socket
import sys
from contextlib import closing
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True, help="New directory for this demo run")
    parser.add_argument("--web-out", type=Path, required=True, help="Next.js static export directory")
    parser.add_argument("--decision-checks", action="store_true", help="Add a damaged audit fixture")
    parser.add_argument("--decision-policy-checks", action="store_true", help="Add incomplete and clean rejection fixtures")
    args = parser.parse_args()
    web_out = args.web_out.resolve()
    if not (web_out / "verifications" / "view" / "index.html").is_file():
        parser.error("--web-out must contain the exported verification page")

    run_dir = args.run_dir.resolve()
    run_dir.mkdir(exist_ok=False)
    os.environ["AOD_HOME"] = str(run_dir / "home")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))

    import pymupdf
    import uvicorn
    from agent_on_duty import paths

    paths.WEB_BUILD = web_out
    from agent_on_duty import api
    from test_discrepancy_reports import fixture_recommendation, save_report_evidence
    from test_post_decision_actions import save

    db = api.APP_DIR / "aod.sqlite"
    if db.resolve() != run_dir / "home" / "results" / "app" / "aod.sqlite":
        raise RuntimeError("Demo database escaped the fresh run directory")

    ids = {
        "clean": save(db),
        "lifecycle": save_report_evidence(db, fixture_recommendation(source="Receipt.pdf")),
    }
    if args.decision_checks:
        from agent_on_duty.audit import store

        with closing(store.connect(db)) as con, con:
            con.execute("""CREATE TRIGGER synthetic_decision_failure BEFORE INSERT ON decisions
                           WHEN NEW.reviewer = 'Synthetic failing manager'
                           BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END""")
        ids["warning"] = save(db)
        (db.parent / "audit" / f"{ids['warning']}.json").write_bytes(b"synthetic damaged audit")
    if args.decision_policy_checks:
        from agent_on_duty.agent.react import RunStatus
        from agent_on_duty.evidence import EvidenceReason, EvidenceVerdict

        ids.update(failed=save(db, flagged=True, status=RunStatus.ERROR),
                   limited=save(db, status=RunStatus.STEP_LIMIT), noFindings=save(db))
        ids["unreliable"] = save(db, evidence=EvidenceVerdict(
            status="UNRELIABLE", reasons=[EvidenceReason(code="REQUIRED_OCR_LOSS", document="PO.pdf", page=2)],
        ))
    sources = api.UPLOADS / "SYN"
    sources.mkdir(parents=True)
    for name, pages in (("Invoice.pdf", 1), ("Receipt.pdf", 12), ("Eintrag.pdf", 2), ("Contrat.pdf", 9)):
        with pymupdf.open() as pdf:
            for number in range(1, pages + 1):
                page = pdf.new_page()
                page.insert_text((48, 48), f"Synthetic A38 source, page {number}")
                if name == "Invoice.pdf":
                    page.insert_text((48, 72), "Demo Supplier | A38-CLEAN-001 | EUR 102.3000")
                if name == "Receipt.pdf" and number == 12:
                    page.insert_text((48, 72), "Fixture invoice number: SYN-INV-204")
            pdf.save(sources / name)

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        port = sock.getsockname()[1]
        (run_dir / "fixture.json").write_text(json.dumps({"port": port, "ids": ids}), encoding="utf-8")
        for kind, vid in ids.items():
            print(f"{kind}: http://127.0.0.1:{port}/verifications/view/?id={vid}", flush=True)
        uvicorn.Server(uvicorn.Config(api.app, log_level="warning")).run(sockets=[sock])


if __name__ == "__main__":
    main()
