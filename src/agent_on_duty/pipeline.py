"""End-to-end pipeline per retrieval path: raw PDFs → (own extraction + index/bundle) → agent → PENDING_REVIEW.

Contracts (MSA, purchasing guideline) come from the contract library when the package does not contain them;
their indexes are built once per contract and reused by every package that links to them.
"""

import hashlib
import json
import time
from pathlib import Path

from agent_on_duty import contracts as library
from agent_on_duty.agent.react import AgentRun, PathATools, PathBTools, Verifier
from agent_on_duty.audit.store import WORKSTATION, RecommendationWriter
from agent_on_duty.evidence import assess_evidence
from agent_on_duty.extraction.check import check_completeness, check_package
from agent_on_duty.extraction.extract import (
    DocType, ExtractedPackage, extract_document, extract_package, merge_ocr_reports, ocr_report,
)
from agent_on_duty.retrieval import path_b
from agent_on_duty.retrieval.path_a import MultiIndex, PathAIndex
from agent_on_duty.retrieval.path_b import PathBBundle

CONTRACT_TYPES = {"msa": DocType.MSA, "guideline": DocType.GUIDELINE}
BUILD_CACHE_VERSION = 2


def _fingerprint(paths) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.name.encode())
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def contract_library_fingerprint(lib: Path = library.LIBRARY) -> str:
    digest = hashlib.sha256(_fingerprint(lib.glob("**/*.pdf")).encode())
    for path in sorted(lib.glob("**/contract.json")):
        metadata = json.loads(path.read_text())
        metadata.pop("build", None)
        digest.update(path.name.encode())
        digest.update(json.dumps(metadata, sort_keys=True).encode())
    return digest.hexdigest()


def linked_contracts(pkg: ExtractedPackage, lib: Path = library.LIBRARY) -> list[library.Contract]:
    """Library contracts referenced on the invoice / PO, for the contract kinds the package does not contain itself."""
    texts = [p.text for d in pkg.documents if d.doc_type in (DocType.INVOICE, DocType.PURCHASE_ORDER) for p in d.pages]
    return [c for c in library.matching(texts, lib) if pkg.get(CONTRACT_TYPES[c.kind]) is None]


def contract_index(c: library.Contract, path: str, index_root: Path, lib: Path = library.LIBRARY) -> Path:
    """Build (once) and return the contract's Path A index / Path B concept folder."""
    out = index_root / path / "contracts" / c.id
    source_fingerprint = _fingerprint([c.pdf(lib)])
    build_path = out / "build.json"
    cached = json.loads(build_path.read_text()) if build_path.exists() else {}
    if (cached.get("build_cache_version") != BUILD_CACHE_VERSION
            or cached.get("source_fingerprint") != source_fingerprint or "ocr_metrics" not in cached):
        t0 = time.perf_counter()
        doc = extract_document(c.pdf(lib))
        t_extract = time.perf_counter() - t0
        pkg = ExtractedPackage(package_id=c.id, documents=[doc])
        stats = PathAIndex.build_docs(pkg, out, name=c.id) if path == "A" else path_b.convert_contract(doc, out)
        if path == "A":
            for source in stats["ocr_metrics"]["documents"]:
                source["source_type"] = "contract"
        stats["extract_seconds"] = round(t_extract, 3)
        stats["build_seconds"] = round(stats["build_seconds"] + t_extract, 3)
        stats["source_fingerprint"] = source_fingerprint
        stats["build_cache_version"] = BUILD_CACHE_VERSION
        (out / "build.json").write_text(json.dumps(stats, indent=1))
        c.build[path] = stats
        library.save(c, lib)
    return out


def _mounts(cs: list[library.Contract], index_root: Path, lib: Path) -> dict[str, Path]:
    mounts = {}
    for c in cs:
        root = contract_index(c, "B", index_root, lib)
        if c.kind == "msa":
            mounts["msa"] = root / "msa"
        else:
            mounts["guideline.md"] = root / "guideline.md"
    return mounts


def workstation_index(index_root: Path) -> Path:
    return index_root / "workstation-evidence"


def prepare(package_dir: Path, path: str, index_root: Path, rebuild: bool = False, lib: Path = library.LIBRARY,
            *, source_pages: bool = False) -> dict:
    """Build the package's Path A index or Path B bundle (each path runs its own extraction) and link library
    contracts. Cached; rebuilt when the set of linked contracts changes."""
    out = index_root / path / package_dir.name
    cached = json.loads((out / "build.json").read_text()) if (out / "build.json").exists() and not rebuild else None
    source_fingerprint = _fingerprint(package_dir.glob("*.pdf"))
    library_fingerprint = contract_library_fingerprint(lib)
    if (cached and cached.get("source_fingerprint") == source_fingerprint
            and cached.get("library_fingerprint") == library_fingerprint
            and cached.get("build_cache_version") == BUILD_CACHE_VERSION and "ocr_metrics" in cached):
        return cached
    t0 = time.perf_counter()
    pkg = extract_package(package_dir, source_pages=True) if source_pages else extract_package(package_dir)
    t_extract = time.perf_counter() - t0
    cs = linked_contracts(pkg, lib)
    ids = sorted(c.id for c in cs)
    if cached and not source_pages and cached.get("contracts", []) == ids:
        return cached
    if path == "A":
        for c in cs:
            contract_index(c, "A", index_root, lib)
        stats = PathAIndex.build(package_dir, out, pkg=pkg, t_extract=t_extract)
    else:
        stats = path_b.convert(package_dir, out, pkg=pkg, t_extract=t_extract,
                               mounts=_mounts(cs, index_root, lib), source_pages=source_pages)
    stats["contracts"] = ids
    stats["source_fingerprint"] = source_fingerprint
    stats["library_fingerprint"] = library_fingerprint
    stats["build_cache_version"] = BUILD_CACHE_VERSION
    stats["documents"] = stats["documents"] + [{"file": c.filename, "type": c.kind, "library": True} for c in cs]
    (out / "build.json").write_text(json.dumps(stats, indent=1))
    return stats


def retrieval_for(package_dir: Path, path: str, index_root: Path, lib: Path = library.LIBRARY, *,
                  workstation: bool = False) -> PathATools | PathBTools:
    out = index_root / path / package_dir.name
    build = json.loads((out / "build.json").read_text())
    cs = [c for c in (library.get(cid, lib) for cid in build.get("contracts", [])) if c]
    if path == "A":
        indexes = [PathAIndex.load(out)] + [PathAIndex.load(contract_index(c, "A", index_root, lib)) for c in cs]
        return PathATools(MultiIndex(indexes))
    return PathBTools(
        PathBBundle(out, mounts=_mounts(cs, index_root, lib)),
        normalize_json_path_arrays=workstation,
    )


def verify(package_dir: Path, path: str, index_root: Path, writer: RecommendationWriter | None = None,
           extra: dict | None = None, on_step=None, assisted: bool = False,
           lib: Path = library.LIBRARY, client=None) -> tuple[AgentRun, str | None]:
    """assisted=True pre-submits the documents from extraction (fast mode for real use; never used by the benchmark).
    Assisted mode is only used when the extraction passes its self-check; otherwise the run falls back to research mode."""
    workstation = writer is not None and writer.kind == WORKSTATION
    if workstation:
        index_root = workstation_index(index_root)
    build = prepare(package_dir, path, index_root, lib=lib, source_pages=workstation)
    pkg = extract_package(package_dir, source_pages=True) if workstation else extract_package(package_dir)
    check = check_package(pkg, package_dir)
    completeness = check_completeness(pkg) if workstation else []
    use_assisted = assisted and check.status == "verified" and all(c.ok for c in completeness)
    verifier = Verifier(
        package_dir.name,
        retrieval_for(package_dir, path, index_root, lib, workstation=workstation),
        documents=build.get("documents"),
        assisted=pkg if use_assisted else None,
    )
    verifier.run.extraction_check = check.model_dump()
    package_report = ocr_report(pkg.documents, source_id=package_dir.name, source_type="package")
    for source in package_report["documents"]:
        source["affected_package_ids"] = [package_dir.name]
    ocr_reports = [package_report]
    for contract_id in build.get("contracts", []):
        contract_build = index_root / path / "contracts" / contract_id / "build.json"
        if contract_build.exists():
            report = json.loads(contract_build.read_text()).get("ocr_metrics", {})
            for source in report.get("documents", []):
                source["affected_package_ids"] = [package_dir.name]
            ocr_reports.append(report)
    verifier.run.ocr_metrics = merge_ocr_reports(ocr_reports)
    if verifier.run.ocr_metrics["evidence_lost_pages"]:
        verifier.run.notes.append(
            "OCR evidence is incomplete on one or more source pages; treat this recommendation as unverified."
        )
    if assisted and not use_assisted:
        problems = check.problems + [c for c in completeness if not c.ok]
        verifier.run.notes.append("Assisted mode fell back to research mode: the extraction could not be verified ("
                                  + "; ".join(f"{c.document}: {c.name} ({c.detail})" for c in problems) + ").")
    if check.status != "verified":
        verifier.run.notes.append("Extraction uncertain — check the values against the documents.")
    run = verifier.verify(client=client, on_step=on_step)
    evidence = None
    if workstation:
        evidence = assess_evidence(run, pkg, check, completeness, linked_contract_ids=build.get("contracts", ()))
    vid = writer.save(run, (extra or {}) | {"build": build}, evidence=evidence) if writer else None
    return run, vid
