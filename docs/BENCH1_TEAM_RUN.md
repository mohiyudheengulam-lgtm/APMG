# Running bench1 (team guide)

Everyone can run the full benchmark on their own laptop. One run is chosen as the **official** bench1
result; the others are **replication runs** that show the Path A vs Path B result holds across hardware.
Results only count when everyone uses the same frozen commit on `main`.

After bench1 it runs the **product check**: Path B in assisted mode, the setup the app uses (code reads the
invoice, PO and goods receipt; the model checks the contract). It takes a few minutes and is not part of the
benchmark comparison.

Takes about 6–8 hours in total (144 verifications plus a warm-up, then the product check). Plug in, disable sleep, and close other heavy apps
(no other Ollama workloads). It is safe to stop and restart: re-running resumes where it stopped.

## 1. Get the frozen code and models

```bash
git checkout main
git pull
uv sync
ollama pull qwen3:1.7b
ollama pull nomic-embed-text
```

## 2. Ollama settings (needed after every reboot)

**macOS**

```bash
launchctl setenv OLLAMA_NUM_PARALLEL 1
launchctl setenv OLLAMA_FLASH_ATTENTION 1
launchctl setenv OLLAMA_KV_CACHE_TYPE q8_0
```

Then quit Ollama from the menu-bar icon and reopen it. If it will not quit:
`pkill -TERM -f /Applications/Ollama.app; open -a Ollama`.

**Windows (PowerShell)**

```powershell
setx OLLAMA_NUM_PARALLEL 1
setx OLLAMA_FLASH_ATTENTION 1
setx OLLAMA_KV_CACHE_TYPE q8_0
```

Then quit Ollama from the system tray, reopen it, and **open a new PowerShell window** before step 3.

## 3. Run

```bash
uv run python scripts/run_bench1.py --name <your-first-name>
```

The script refuses to start and tells you what to fix if the code is not a clean `main`, the Ollama settings
are wrong or a model is missing. Older `results/bench1` and `results/product-check` folders from a different
commit are renamed to `...-archived-...` automatically, never deleted. On a new commit it also clears the generated
`data/index` cache so every package is prepared (and timed) by the frozen code.

## 4. Share

At the end it prints the product-check score (for example `72/72 correct recommendations`) and the path of
`results/bench1-<name>-<machine>-<commit>.zip`, which holds both `bench1/` and `product-check/`. Send that ZIP
to the team.
Also say which machine it ran on (CPU, RAM) if it is not obvious. Do not commit `results/` to Git.

If the status is `incomplete`, send the ZIP anyway together with the printed reason.
