"""Path B — OKF v0.2 concept navigation (Exposé §5.2).

Bundle per package:
    index.md                      package overview, links to every concept
    invoice.md / purchase_order.md / delivery_note.md / goods_receipt.md   one concept per document
    guideline.md                  the buyer's purchasing guideline (full text)
    msa/index.md                  list of MSA sections with their pages
    msa/<section>.md              one concept per MSA section / annex, with "[page N]" markers
Each concept has YAML frontmatter (type, source_document, page, pages[, clause_id]) and Markdown links.
The agent navigates with read(path) only — no embeddings.
"""

import json
import re
import time
from pathlib import Path

import yaml

from agent_on_duty.schemas import Surcharge

from agent_on_duty.extraction.extract import DocType, ExtractedDocument, extract_package, ocr_report

NUMBERED_RE = re.compile(r"^(\d{1,2})\.\s+([A-Z][A-Z0-9 ,&/\-–’'()]{3,})$")   # "27.  SURCHARGES AND ..."
PARAGRAPH_RE = re.compile(r"^§\s*(\d{1,2})$")                                     # "§ 28" + title on next line
ANNEX_RE = re.compile(r"^(ANNEX|Annex|Schedule|SCHEDULE)\s+(\d+)(\s*[–-]\s*(.+))?$")
PREAMBLE_RE = re.compile(r"^(PREAMBLE|Preamble|RECITALS|Recitals)$")
TITLES = {DocType.INVOICE: "Invoice", DocType.PURCHASE_ORDER: "Purchase Order", DocType.GOODS_RECEIPT: "Goods Receipt",
          DocType.DELIVERY_NOTE: "Delivery Note"}


def _frontmatter(meta: dict) -> str:
    return "---\n" + yaml.safe_dump(meta, sort_keys=False).strip() + "\n---\n\n"


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")


ACRONYMS = {"po": "PO", "vat": "VAT", "msa": "MSA", "esd": "ESD", "id": "ID"}


def _label(field: str) -> str:
    """'po_number' -> 'PO Number' (str.title() would give 'Po Number')."""
    return " ".join(ACRONYMS.get(w, w.capitalize()) for w in field.split("_"))


def _title(text: str) -> str:
    """Title-case an ALL-CAPS clause heading without the str.title() apostrophe bug (Buyer'S -> Buyer's)."""
    return re.sub(r"(?<=[’'])S\b", "s", text.title())


def _ocr_page_metadata(doc: ExtractedDocument, pages: list[int]) -> list[dict]:
    return [
        {"page": p.page, "triggered": p.ocr, "status": p.ocr_status.value, "error": p.ocr_error,
         "blank": p.blank, "image_only": p.image_only}
        for p in doc.pages if p.page in pages
    ]


def _remove_generated_concepts(out_dir: Path) -> None:
    for concept in out_dir.rglob("*.md"):
        concept.unlink()


def structured_citation(row, page: int) -> str:
    if isinstance(row, Surcharge):
        return f"- Charge {row.label} ({row.amount}): page {page}"
    return (f"- Item {row.item_no} (qty {row.quantity}, unit price {row.unit_price}, "
            f"line total {row.line_total}): page {page}")


def _record_concept(doc: ExtractedDocument, links: list[tuple[str, str]], *, source_pages=False) -> str:
    rec = doc.record
    if rec is None:
        return _text_concept(doc, doc.filename)
    priced = doc.doc_type in (DocType.INVOICE, DocType.PURCHASE_ORDER)
    pages = [p.page for p in doc.pages] or [1]
    meta = {"type": doc.doc_type.value, "title": f"{TITLES[doc.doc_type]} {doc.filename.removesuffix('.pdf')}",
            "source_document": doc.filename, "page": pages[0], "pages": pages,
            "ocr_pages": _ocr_page_metadata(doc, pages)}
    body = [f"# {meta['title']}", "", f"**Source file (use as `document` field):** {doc.filename}", ""]
    header = {k: v for k, v in rec.model_dump(exclude={"lines", "surcharges", "source"}).items() if v not in (None, "")}
    body += [f"- **{_label(k)}:** {v}" for k, v in header.items()] + [""]
    if priced:
        body += ["| Item | Description | Qty | Unit Price | Line Total |", "|---|---|---|---|---|"]
        body += [f"| {ln.item_no} | {ln.description} | {ln.quantity} | {ln.unit_price} | {ln.line_total} |" for ln in rec.lines]
    else:
        label = "Qty Received" if doc.doc_type == DocType.GOODS_RECEIPT else "Qty Delivered"
        body += [f"| Item | {label} |", "|---|---|"]
        body += [f"| {ln.item_no} | {ln.quantity} |" for ln in rec.lines]
    if getattr(rec, "surcharges", None):
        body += ["", "## Additional Charges", ""] + [f"- {s.label}: {s.amount}" for s in rec.surcharges]
    if source_pages:
        meta["structured_pages"] = sorted({
            row.source.page for row in [*rec.lines, *getattr(rec, "surcharges", ())]
            if row.source.document == doc.filename and row.source.page in pages
        })
        body += ["", "## Structured source pages", ""]
        body += [structured_citation(line, line.source.page) for line in rec.lines
                 if line.source.document == doc.filename]
        body += [structured_citation(charge, charge.source.page) for charge in getattr(rec, "surcharges", ())
                 if charge.source.document == doc.filename]
    ocr_pages = [p for p in doc.pages if p.ocr and p.text.strip()]
    if ocr_pages:
        body += ["", "## OCR Evidence", ""]
        body += [f"[page {p.page}]\n{p.text.strip()}" for p in ocr_pages]
    if links:
        body += ["", "## Related", ""] + [f"- [{label}]({target})" for label, target in links]
    return _frontmatter(meta) + "\n".join(body) + "\n"


def _msa_sections(doc: ExtractedDocument) -> list[dict]:
    """Split the contract at clause / annex headings; text keeps "[page N]" markers for citation."""
    sections: list[dict] = []
    cur = {"clause_id": "front", "title": "Cover and contents", "lines": [], "pages": []}

    def add_line(page: int, line: str):
        if page not in cur["pages"]:
            cur["pages"].append(page)
            cur["lines"].append(f"[page {page}]")
        cur["lines"].append(line)

    def heading_count(lines: list[str]) -> int:
        return sum(bool(NUMBERED_RE.match(ln) or PARAGRAPH_RE.match(ln)) for ln in lines)

    for p in doc.pages:
        lines = [ln.strip() for ln in p.text.splitlines()]
        toc = heading_count(lines) > 8  # a table of contents, not clause text: keep it in the front matter
        i = 0
        while i < len(lines):
            ln = lines[i]
            head = None
            if toc:
                pass
            elif m := NUMBERED_RE.match(ln):
                head = (m.group(1), _title(m.group(2)))
            elif (m := PARAGRAPH_RE.match(ln)) and i + 1 < len(lines) and lines[i + 1]:
                head = (f"§ {m.group(1)}", lines[i + 1])
                i += 1
            elif (m := ANNEX_RE.match(ln)) and ";" not in ln:
                title = m.group(4) or (lines[i + 1] if i + 1 < len(lines) else "")
                if m.group(4) is None:
                    i += 1
                head = (f"Annex {m.group(2)}", title)
            elif PREAMBLE_RE.match(ln):
                head = ("Preamble", "Preamble")
            if head:
                sections.append(cur)
                cur = {"clause_id": head[0], "title": head[1].strip(), "lines": [], "pages": []}
                add_line(p.page, f"{head[0]} {head[1]}".strip())
            elif ln:
                add_line(p.page, ln)
            i += 1
    sections.append(cur)
    return [s for s in sections if any(not l.startswith("[page") for l in s["lines"])]


def _msa_concepts(doc: ExtractedDocument) -> dict[str, str]:
    files, index_lines, used = {}, [], set()
    for sec in _msa_sections(doc):
        name = f"{_slug(sec['clause_id'] + ' ' + sec['title'])[:60]}.md"
        while name in used:
            name = name.replace(".md", "_2.md")
        used.add(name)
        meta = {"type": "msa_section", "title": sec["title"], "clause_id": sec["clause_id"],
                "source_document": doc.filename, "page": sec["pages"][0], "pages": sec["pages"],
                "ocr_pages": _ocr_page_metadata(doc, sec["pages"])}
        pages = f"page {sec['pages'][0]}" if len(sec["pages"]) == 1 else f"pages {sec['pages'][0]}–{sec['pages'][-1]}"
        files[f"msa/{name}"] = _frontmatter(meta) + f"# {sec['clause_id']} {sec['title']}\n\n" + "\n".join(sec["lines"]) \
            + "\n\n[MSA index](index.md)\n"
        index_lines.append(f"- [{sec['clause_id']} {sec['title']}]({name}) — {pages}")
    files["msa/index.md"] = _frontmatter({"type": "index", "title": f"MSA {doc.filename}", "source_document": doc.filename}) \
        + f"# Master agreement ({doc.filename}) — sections\n\n" + "\n".join(index_lines) + "\n\n[Package index](../index.md)\n"
    return files


def _text_concept(doc: ExtractedDocument, title: str) -> str:
    meta = {"type": doc.doc_type.value, "title": title, "source_document": doc.filename, "page": 1,
            "pages": [p.page for p in doc.pages],
            "ocr_pages": _ocr_page_metadata(doc, [p.page for p in doc.pages])}
    body = "\n".join(f"[page {p.page}]\n{p.text.strip()}" for p in doc.pages)
    return _frontmatter(meta) + f"# {title}\n\n{body}\n\n[Package index](index.md)\n"


def _msa_link(files: dict[str, str], *keywords: str) -> str | None:
    return next((p for p in files if p.startswith("msa/") and p != "msa/index.md" and any(k in p for k in keywords)), None)


def convert_contract(doc: ExtractedDocument, out_dir: Path) -> dict:
    """Concept files for one library contract (msa/...) or guideline (guideline.md); built once, mounted into packages."""
    t0 = time.perf_counter()
    files = _msa_concepts(doc) if doc.doc_type == DocType.MSA else \
        {"guideline.md": _text_concept(doc, f"Purchasing guideline ({doc.filename})")}
    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_generated_concepts(out_dir)
    for rel, content in files.items():
        (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / rel).write_text(content, encoding="utf-8")
    stats = {"path": "B", "concepts": len(files), "build_seconds": round(time.perf_counter() - t0, 3),
             "storage_bytes": sum(f.stat().st_size for f in out_dir.rglob("*.md")),
             "ocr_metrics": ocr_report([doc], source_id=out_dir.name, source_type="contract")}
    (out_dir / "build.json").write_text(json.dumps(stats, indent=1))
    return stats


def convert(package_dir: Path, out_dir: Path, pkg=None, t_extract: float | None = None,
            mounts: dict[str, Path] | None = None, *, source_pages=False) -> dict:
    """Write the package's OKF bundle. `mounts` = library contract folders ("msa", "guideline.md") linked in.
    Returns preparation stats (criterion 4)."""
    t0 = time.perf_counter()
    if pkg is None:
        pkg = extract_package(package_dir)
        t_extract = time.perf_counter() - t0
    mounts = mounts or {}

    files: dict[str, str] = {}
    msa = pkg.get(DocType.MSA)
    if msa:
        files.update(_msa_concepts(msa))
    elif "msa" in mounts:  # contract from the library: only the file names are needed for the links
        files.update({f"msa/{f.name}": "" for f in (mounts["msa"]).glob("*.md")})
    guideline = pkg.get(DocType.GUIDELINE)
    if guideline:
        files["guideline.md"] = _text_concept(guideline, f"Purchasing guideline ({guideline.filename})")
    present = {d.doc_type: f"{d.doc_type.value}.md" for d in pkg.documents if d.doc_type in TITLES}
    pricing, surcharges = _msa_link(files, "price", "pric"), _msa_link(files, "surcharge", "charge")
    price_list = _msa_link(files, "annex_1")
    for d in pkg.documents:
        if d.doc_type not in TITLES:
            continue
        links = [(TITLES[t], f) for t, f in present.items() if t != d.doc_type]
        if d.doc_type == DocType.INVOICE:
            links += [(label, target) for label, target in
                      (("MSA pricing clause", pricing), ("MSA price list annex", price_list),
                       ("MSA surcharge clause", surcharges)) if target]
        files[present[d.doc_type]] = _record_concept(d, links, source_pages=source_pages)

    missing = [t.value for t in TITLES if t not in present]
    index = [f"# Procurement package {pkg.package_id}", "", "## Documents", ""]
    index += [f"- [{TITLES[t]}]({f})" for t, f in present.items()]
    if msa or "msa" in mounts:
        index += ["- [Master agreement (MSA) — sections](msa/index.md)" + ("" if msa else " · from the contract library")]
    if guideline or "guideline.md" in mounts:
        index += ["- [Purchasing guideline](guideline.md)" + ("" if guideline else " · from the contract library")]
    if missing:
        index += ["", "## Not in package", ""] + [f"- {m}" for m in missing]
    files["index.md"] = _frontmatter({"type": "index", "title": pkg.package_id}) + "\n".join(index) + "\n"

    out_dir.mkdir(parents=True, exist_ok=True)
    _remove_generated_concepts(out_dir)
    for rel, content in files.items():
        if not content:  # mounted from the library
            continue
        (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (out_dir / rel).write_text(content, encoding="utf-8")
    stats = {
        "path": "B", "package_id": pkg.package_id, "concepts": sum(1 for c in files.values() if c),
        "extract_seconds": round(t_extract or 0, 3), "build_seconds": round(time.perf_counter() - t0 + (t_extract or 0), 3),
        "storage_bytes": sum(f.stat().st_size for f in out_dir.rglob("*.md")),
        "documents": [{"file": d.filename, "type": d.doc_type.value} for d in pkg.documents],
        "ocr_metrics": ocr_report(pkg.documents, source_id=pkg.package_id, source_type="package"),
    }
    (out_dir / "build.json").write_text(json.dumps(stats, indent=1))
    return stats


class PathBBundle:
    def __init__(self, root: Path, mounts: dict[str, Path] | None = None):
        """`mounts`: library contract folders shown inside the bundle, e.g. {"msa": .../msa, "guideline.md": ...}."""
        self.root = root.resolve()
        self.mounts = {k: v.resolve() for k, v in (mounts or {}).items()}
        self._pdf_map: dict[str, str] | None = None
        self._file_cache: dict[Path, tuple[int, int, str, dict]] = {}

    def _source_to_concept(self) -> dict[str, str]:
        """Reverse index: source PDF filename -> concept file path (lazy, built once).
        Scans the bundle root and all mounted directories. For multi-section sources
        (e.g. MSA), prefers the index.md entry over individual section files."""
        if self._pdf_map is not None:
            return self._pdf_map
        mapping: dict[str, str] = {}

        def _scan(directory: Path, prefix: str):
            for md in directory.rglob("*.md"):
                _, meta = self._read_file(md)
                src = meta.get("source_document")
                if not src:
                    continue
                rel = (prefix + "/" + str(md.relative_to(directory))).lstrip("/")
                if src not in mapping or rel.endswith("index.md"):
                    mapping[src] = rel

        _scan(self.root, "")
        for key, mount_path in self.mounts.items():
            if mount_path.is_dir():
                _scan(mount_path, key)
            elif mount_path.is_file() and mount_path.suffix == ".md":
                _, meta = self._read_file(mount_path)
                if src := meta.get("source_document"):
                    mapping[src] = key

        self._pdf_map = mapping
        return mapping

    def _resolve(self, path: str) -> tuple[Path, Path]:
        rel = path.strip().lstrip("/")
        head, _, rest = rel.partition("/")
        if head in self.mounts and self.mounts[head].is_dir():
            return self.mounts[head], (self.mounts[head] / rest).resolve()
        if rel in self.mounts:
            return self.mounts[rel].parent, self.mounts[rel]
        return self.root, (self.root / rel).resolve()

    def _read_file(self, target: Path) -> tuple[str, dict]:
        stat = target.stat()
        signature = (stat.st_mtime_ns, stat.st_size)
        cached = self._file_cache.get(target)
        if cached and cached[:2] == signature:
            return cached[2], cached[3]
        text = target.read_text(encoding="utf-8")
        meta = {}
        if text.startswith("---"):
            loaded = yaml.safe_load(text.split("---", 2)[1])
            if loaded is not None and not isinstance(loaded, dict):
                raise ValueError(f"invalid OKF metadata in {target}")
            meta = loaded or {}
        self._file_cache[target] = (*signature, text, meta)
        return text, meta

    def read_with_meta(self, path: str) -> tuple[str, dict]:
        """Open a concept and its metadata once; paths are sandboxed to the bundle or a mount."""
        # Transparently map PDF filenames to their OKF concept equivalents.
        if path.lower().endswith(".pdf"):
            concept = self._source_to_concept().get(path)
            if concept:
                path = concept
        base, target = self._resolve(path)
        if base not in target.parents and target != base:
            raise ValueError("path outside bundle")
        if target.is_dir():
            target = target / "index.md"
        if not target.exists() or target.suffix != ".md":
            available = "index.md, invoice.md, purchase_order.md, delivery_note.md, goods_receipt.md, guideline.md, msa/index.md"
            mount = self.mounts.get(path.split("/", 1)[0]) if "/" in path else None
            if mount is not None:  # a wrong contract path: name the section files that do exist
                available = ", ".join(f"{path.split('/', 1)[0]}/{f.name}" for f in sorted(mount.glob("*.md")))
            raise FileNotFoundError(f"{path} — use concept filenames or start with index.md. Available: {available}")
        return self._read_file(target)

    def read(self, path: str) -> str:
        """Open a concept or index file; paths are relative to the bundle root and sandboxed to it (or a mount)."""
        return self.read_with_meta(path)[0]

    def meta(self, path: str) -> dict:
        return self.read_with_meta(path)[1]
