"""Team bench1 run: preflight checks, the full benchmark (24 packages × 2 paths × 3 runs), the product check
(Path B in assisted mode, 24 packages × 3 runs, a few minutes; not part of the benchmark), and a results ZIP to share.

    uv run python scripts/run_bench1.py --name mohi

Anyone on the team can run it on their own machine; see docs/BENCH1_TEAM_RUN.md. Re-running resumes an
interrupted run of the same commit. Results from a different commit are renamed out of the way first.
"""

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

import ollama

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
BENCH = RESULTS / "bench1"
PRODUCT = RESULTS / "product-check"  # the setup the app uses: Path B, assisted mode
PACKAGES = ROOT / "data" / "packages"
INDEX = ROOT / "data" / "index"
OLLAMA_SETTINGS = {"OLLAMA_NUM_PARALLEL": "1", "OLLAMA_FLASH_ATTENTION": "1", "OLLAMA_KV_CACHE_TYPE": "q8_0"}
MODELS = ("qwen3:1.7b", "nomic-embed-text")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def ollama_env(name: str) -> str | None:
    if sys.platform == "darwin":
        value = subprocess.run(["launchctl", "getenv", name], capture_output=True, text=True).stdout.strip()
        if value:
            return value
    return os.environ.get(name)


def preflight() -> list[str]:
    problems = []
    if git("status", "--porcelain", "--untracked-files=no"):
        problems.append("Uncommitted changes in tracked files: commit or stash them (`git status`).")
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        problems.append("Not on main: run `git checkout main && git pull`.")
    for name, wanted in OLLAMA_SETTINGS.items():
        if ollama_env(name) != wanted:
            problems.append(f"{name} is {ollama_env(name)!r}, needs {wanted!r} (docs/BENCH1_TEAM_RUN.md, step 2).")
    try:
        installed = {m.model for m in ollama.list().models}
    except Exception as exc:  # Ollama not running
        return problems + [f"Ollama is not reachable ({exc}); start the Ollama app."]
    for model in MODELS:
        if not ({model, f"{model}:latest"} & installed):
            problems.append(f"Model {model} missing: run `ollama pull {model}`.")
    return problems


def archive_stale_results(commit: str):
    """A new commit gets fresh indexes (built and timed by this code) and empty result folders."""
    manifest = BENCH / "manifest.json"
    previous = json.loads(manifest.read_text()).get("source_control", {}).get("commit") if manifest.exists() else None
    if previous == commit:
        print(f"Resuming bench1 for commit {commit[:7]}.")
        return
    if INDEX.exists():  # generated cache (gitignored); stale builds can lack fields the runner needs
        shutil.rmtree(INDEX)
        print("Cleared data/index so every package is prepared by this commit.")
    for folder in (BENCH, PRODUCT):
        if folder.exists():
            target = RESULTS / f"{folder.name}-archived-{(previous or 'unknown')[:7]}-{datetime.now():%Y%m%d-%H%M%S}"
            folder.rename(target)
            print(f"Moved previous results/{folder.name} (commit {(previous or 'unknown')[:7]}) to {target.name}.")


def bundle(name: str, commit: str) -> Path:
    host = re.sub(r"[^A-Za-z0-9-]", "-", platform.node().split(".")[0]) or "host"
    out = RESULTS / f"bench1-{name}-{host}-{commit[:7]}"
    with zipfile.ZipFile(out.with_suffix(".zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for folder in (BENCH, PRODUCT):
            for f in sorted(folder.rglob("*")) if folder.exists() else []:
                z.write(f, f.relative_to(RESULTS))
    return out.with_suffix(".zip")


def product_score() -> str:
    """Recommendations of the product check against the ground truth (evaluate.py scores benchmark runs only)."""
    runs = [json.loads(f.read_text()) for f in sorted((PRODUCT / "audit").glob("*.json"))]
    truth = {r["package_id"]: json.loads((PACKAGES / r["package_id"] / "ground_truth.json").read_text())
             for r in runs}
    correct = sum(r["recommendation"] == truth[r["package_id"]]["expected_recommendation"] for r in runs)
    finished = sum(r["run_status"] == "finished" for r in runs)
    return f"{correct}/{len(runs)} correct recommendations, {finished}/{len(runs)} finished"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="your first name, used in the results ZIP filename")
    args = ap.parse_args()
    name = re.sub(r"[^a-z0-9-]", "", args.name.lower())
    if not name:
        ap.error("--name must contain letters or digits")

    problems = preflight()
    if problems:
        print("Not ready to run bench1:\n- " + "\n- ".join(problems))
        sys.exit(1)
    commit = git("rev-parse", "HEAD")
    print(f"Preflight OK: commit {commit[:7]}, Ollama settings and models in place.")
    archive_stale_results(commit)

    env = os.environ | OLLAMA_SETTINGS | {"PYTHONPATH": str(ROOT / "src")}
    env.pop("AOD_MODEL", None), env.pop("AOD_TEMPERATURE", None), env.pop("AOD_HOME", None)
    status = subprocess.run([sys.executable, "scripts/run_benchmark.py", "--tag", "bench1", "--runs", "3"],
                            cwd=ROOT, env=env).returncode
    if status:
        print(f"\nbench1 stopped with an error (exit {status}); send the output above to the team.")
        sys.exit(status)
    manifest = json.loads((BENCH / "manifest.json").read_text()) if (BENCH / "manifest.json").exists() else {}
    print(f"\nbench1 status: {manifest.get('benchmark_status')} "
          f"({manifest.get('completed_verifications')}/{manifest.get('expected_verifications')} verifications)")
    if manifest.get("benchmark_status_reason"):
        print(f"Reason: {manifest['benchmark_status_reason']}")
    if status == 0:
        print("\nProduct check: Path B in assisted mode (what the app uses), 24 packages × 3 runs ...")
        status = subprocess.run([sys.executable, "scripts/run_benchmark.py", "--tag", "product-check", "--paths", "B",
                                 "--runs", "3", "--assisted"], cwd=ROOT, env=env).returncode
        if status:
            print(f"\nProduct check stopped with an error (exit {status}); send the output above to the team.")
        else:
            print(f"Product check: {product_score()}")
    if (BENCH / "audit").exists():
        print(f"Share this file with the team: {bundle(name, commit)}")
    sys.exit(status)


if __name__ == "__main__":
    main()
