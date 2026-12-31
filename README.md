# Luna Koil

Luna Koil is a local AI assistant for Windows, made by Gorilla Works. You can chat with a language model running on your own PC and save short notes to a local database, which Luna can recall in later conversations. From a browser dashboard, you can ask it to read a project and propose code changes for you to review, or preview simple desktop actions in a simulated workspace.

**v0.4** · [MIT License](LICENSE)

> **Status:** Luna currently runs as a local browser dashboard. A proper desktop application is in development and will replace the browser setup below.

## Quick start on Windows

### What you need

- **64-bit Windows with an NVIDIA GPU.** The current launcher starts a CUDA 12 build of `llama-server.exe` and runs the model on the GPU. A GPU is required for this launcher.
- **Python 3.12 or newer.** The launcher expects the Python 3.12.13 installed by [uv](https://docs.astral.sh/uv/). The dashboard uses only the Python standard library, so you don't need to install the packages in `requirements.txt` to run it.
- **LM Studio with its CUDA 12 llama.cpp runtime installed.** Luna doesn't connect to LM Studio's own server. It starts the `llama-server.exe` runtime that LM Studio stores on disk.
- **A GGUF model, already downloaded.** The default path points to `Huihui-Qwen3.5-9B-abliterated.Q4_K_S.gguf`. The launcher runs offline and won't download a model or runtime for you.

Coding tasks also use Git for Windows at `C:\Program Files\Git\cmd\git.exe`. The built-in Flutter practice task additionally uses Flutter at `C:\src\flutter`, and some optional browser and vision checks use Microsoft Edge. Chatting doesn't need these tools.

### Run Luna

1. Clone this repository onto your Windows PC and open PowerShell in the repository folder:

   ```powershell
   git clone https://github.com/koyacuji-hue/Luna-Koil.git
   cd Luna-Koil
   ```

2. Open [`developer/start.ps1`](developer/start.ps1) and check that the configured files exist on your PC. Edit these values if your installation is in a different location, then save the file:

   ```powershell
   $base="$HOME\.lmstudio\extensions\backends"
   $env:Path="$base\vendor\win-llama-cuda12-vendor-v2;$env:Path"
   $server="$base\llama.cpp-win-x86_64-nvidia-cuda12-avx2-2.87.0\llama-server.exe"
   $model="$HOME\.lmstudio\models\mradermacher\Huihui-Qwen3.5-9B-abliterated-GGUF\Huihui-Qwen3.5-9B-abliterated.Q4_K_S.gguf"
   ```

   Further down, `$py` is the path to Python. Change it if you use a different Python installation:

   ```powershell
   $py="$env:APPDATA\uv\python\cpython-3.12.13-windows-x86_64-none\python.exe"
   ```

3. Make sure ports `18181` and `18182` are free, then launch Luna:

   ```powershell
   .\Start-Luna.cmd
   ```

   You can also double-click [`Start-Luna.cmd`](Start-Luna.cmd). It starts the local model server on port `18181`, waits for the model to load, and then starts the dashboard.

4. Use the dashboard at `http://127.0.0.1:18182` in your browser. Luna opens this page automatically and adds a session token after the `#` so the dashboard can connect; a new tab opened without that token won't be authenticated. The dashboard is local-only because it listens on `127.0.0.1`, and it rejects requests that use `localhost` instead of `127.0.0.1`.

Leave the console window open while you use Luna. To unlock approvals and history, enter the owner code printed in that console when the dashboard asks for it; keep this code private. Press **Ctrl+C** in the console to stop Luna. The launcher then shuts down the model server it started.

Chat history, notes, and tasks are stored locally in `%LOCALAPPDATA%\LunaDeveloper`.

<details>
<summary>Optional image input</summary>

Start Luna with `.\Start-Luna.cmd -Vision` to enable descriptions of PNG images up to 512 × 512 pixels. This requires a matching vision projector file next to the model, named by replacing `.Q4_K_S.gguf` in the model filename with `.mmproj-f16.gguf`. The launcher checks for at least 4 GB of free RAM and 6500 MiB of free GPU memory using `nvidia-smi`.

</details>

### If it doesn't start

| Message | What to check |
| --- | --- |
| `Local model or CUDA runtime missing.` | The `$model` and `$server` paths in `developer/start.ps1`. |
| `Luna port already in use.` | Close another running copy of Luna or whatever is using port `18181` or `18182`. The separate [chat-only launcher](Start-Luna-Chat.cmd) uses the same ports. |
| Python can't be found | The `$py` path in `developer/start.ps1`. |

## Safety and limitations

The full Windows runtime is experimental. Try it in a disposable Windows workspace first. Model weights and their terms are separate from this repository; check the terms for the model you download.

- **Desktop actions are denied by default.** The [safety guard](luna_hands/guard.py) allows only a small set of actions and blocks unlisted commands, sensitive text, and out-of-bounds coordinates.
- **Desktop plans are dry runs.** Previews happen on a simulated 800 × 600 screen. Luna Hands doesn't control your mouse or keyboard across Windows. If you confirm it, Luna can place a reviewed line of plain text into its own private text editor.
- **Memory stays on your PC.** The [`luna_memory`](luna_memory/) package stores notes in local SQLite files and makes no network calls.
- **Project work needs your approval.** Luna reads your projects without changing the original files and saves proposed changes separately for your review. Sensitive files are skipped during indexing.

## Architecture

`Start-Luna.cmd` runs `developer/start.ps1`, which starts the local model server and the Python dashboard service.

- [`luna_memory`](luna_memory/) — local SQLite notes, keyword-based recall, workspace path rules, and failure tracking.
- [`luna_hands`](luna_hands/) — parses desktop commands, checks them against the safety guard, and simulates them.
- [`developer/service.py`](developer/service.py) — serves the local dashboard and connects it to tasks.
- [`developer/engine.py`](developer/engine.py) — generates local model responses and manages chat, workspace checks, memory, and task verification.
- [`developer/desktop.py`](developer/desktop.py) — simulates desktop plans and supports confirmed plain-text replay into a private Windows editor.
- [`developer/mind.py`](developer/mind.py) — handles approvals, pause and stop controls, and audit events.

For recorded test results and remaining work, see [Acceptance results](SPRINT05_ACCEPTANCE.md).

The repository also contains a separate, older terminal chat in [`main.py`](main.py). Unlike the dashboard, it uses the cloud-based Groq API. You don't need to run it to use Luna.

## Run the offline tests

These tests use only the Python standard library and work on Linux, macOS, and Windows. They don't need a model, credentials, or desktop access. From the repository root:

```sh
cd developer
python3 -m unittest -v test_luna_hands test_luna_memory test_sprint2_reasoning test_sprint2_experience
```

- `test_luna_hands` — command parsing, bounds checks, safety-guard blocks, dry-run simulation, and desktop previews and plans.
- `test_luna_memory` — local memory persistence and recall, path and sensitivity filtering, privilege checks, and failure recovery.
- `test_sprint2_reasoning` and `test_sprint2_experience` — structured reasoning plans and the tracking of past results.

**Windows-only tests**, such as [`test_sprint2_perception`](developer/test_sprint2_perception.py), [`checks.py`](developer/checks.py), [`verify_desktop.py`](developer/verify_desktop.py), and [`verify_s05.py`](developer/verify_s05.py), require Windows APIs (`user32`, `ProgramFiles(x86)`, Microsoft Edge, and a local model server).

## License

MIT License — Copyright (c) 2026 Gorilla Works. See [LICENSE](LICENSE).
