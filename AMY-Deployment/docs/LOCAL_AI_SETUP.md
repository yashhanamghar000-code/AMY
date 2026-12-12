# Local AI setup: content model + image model

AMY runs on two local models, so there are no API keys and no per-call cost:

| Job | Runs in | Default model | Disk | GPU memory |
|---|---|---|---|---|
| Research analysis, posts, poster text | [Ollama](https://ollama.com) | `qwen3:8b` (Q4) | ~5 GB | ~5–6 GB |
| Poster background images | [ComfyUI](https://github.com/comfyanonymous/ComfyUI) | SDXL-Lightning 4-step | ~7 GB | ~6–7 GB |

Web research (search + reading pages) is plain HTTP from the backend; it
needs no model and no key.

The two models do not fit on an 8 GB card at the same time. AMY loads them
**one after the other** (`GPU_SEQUENTIAL_LOADING=true`): before an image is
made, the content model is unloaded, and the other way round.

Contents: [1 Requirements](#1-requirements) · [2 Content model](#2-content-model-ollama) ·
[3 Image model](#3-image-model-comfyui--sdxl-lightning) · [4 Connect AMY](#4-connect-amy) ·
[5 Check real inference](#5-check-real-inference) · [6 GPU guide](#6-gpu-guide) ·
[7 Docker](#7-docker) · [8 Hosting](#8-hosting-on-a-server) · [9 Troubleshooting](#9-troubleshooting)

---

## 0. Windows: one command

With Ollama installed and the ComfyUI portable folder extracted (default
`Desktop\AMI\ComfyUI_windows_portable`), double-click
`AMY-Deployment\scripts\windows\setup_local_ai.bat`, or run
`powershell -ExecutionPolicy Bypass -File AMY-Deployment\scripts\windows\setup_local_ai.ps1 [-ComfyDir <folder>]`.
It pulls the content model, downloads the checkpoint (resumable), checks that
ComfyUI's PyTorch can use the GPU, starts ComfyUI, sets `.env` (backup kept) and
runs the real inference check. Safe to re-run. **Open
`storage\model-check\background.png` afterwards**: it must be a real picture.

> Current ComfyUI portable builds ship PyTorch for CUDA 13 and need a recent
> NVIDIA driver (`nvidia-smi` shows CUDA 13.0+). Do not replace their PyTorch
> with an older CUDA build: ComfyUI then runs without errors but every image
> is pure coloured noise.
>
> AMY now checks every generated image (`IMAGE_QUALITY_CHECK=true`, default):
> noise, an almost black frame or a single flat colour is retried once with a
> new seed, then the request fails with "The image model returned a broken
> image…". The model check (`python -m scripts.check_local_ai`) prints the
> result as `quality: ok`. It is a sanity check, not a judge of taste: still
> look at the image once.

## 1. Requirements

* NVIDIA GPU with **8 GB VRAM or more** (tested design target: RTX 4060 Laptop, 8 GB)
  and a recent driver (`nvidia-smi` must work).
* 16 GB system RAM recommended (models are staged in RAM while loading).
* ~20 GB free disk space.
* Python 3.12 for the AMY backend (see the root `README.md`).

Without a GPU both tools still run on the CPU, but an image takes minutes.

## 2. Content model (Ollama)

**Windows:** download and run the installer from <https://ollama.com/download>.
Ollama starts in the background (tray icon) and listens on `127.0.0.1:11434`.

**Linux:** `curl -fsSL https://ollama.com/install.sh | sh`

Then, in a terminal:

```powershell
ollama pull qwen3:8b
ollama run qwen3:8b "Say hello in five words"
```

Other models work too: set `OLLAMA_MODEL` (e.g. `qwen2.5:7b-instruct`) and pull
it. Nothing else in AMY names a model.

## 3. Image model (ComfyUI + SDXL-Lightning)

### 3.1 Install ComfyUI

**Windows (easiest):** download the portable NVIDIA build
(`ComfyUI_windows_portable_nvidia.7z`) from the ComfyUI GitHub releases page,
extract it (7-Zip), then start it with `run_nvidia_gpu.bat`. It listens on
`http://127.0.0.1:8188`.

> The separate "ComfyUI Desktop" app uses port **8000** by default, which is
> also the AMY backend's port. Use the portable build, or change one of the ports
> and set `COMFYUI_BASE_URL` accordingly.

**Linux / manual:**

```bash
git clone https://github.com/comfyanonymous/ComfyUI && cd ComfyUI
python3.12 -m venv .venv && . .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
pip install -r requirements.txt
python main.py --listen 127.0.0.1 --port 8188
```

### 3.2 Download the checkpoint

From <https://huggingface.co/ByteDance/SDXL-Lightning> download
**`sdxl_lightning_4step.safetensors`** (the full checkpoint, ~6.9 GB; not the
`_unet` or `_lora` files) into:

```
ComfyUI/models/checkpoints/sdxl_lightning_4step.safetensors
```

(portable build: `ComfyUI_windows_portable\ComfyUI\models\checkpoints\`).
Restart ComfyUI. SDXL-Lightning is released under the OpenRAIL++ licence, which
allows commercial use; read the licence for its use restrictions.

Any other SDXL checkpoint also works with the `sdxl_standard` workflow
(25 steps, slower): set `COMFYUI_CHECKPOINT=<file name>` and
`COMFYUI_WORKFLOW=sdxl_standard`.

### 3.3 Optional: "High quality" images and picture edits

* **High quality** (Create page → Background: AI image → Image quality) runs
  the `sdxl_standard` workflow (25 steps, about 4–6× slower) with
  `COMFYUI_QUALITY_CHECKPOINT` (default `sd_xl_base_1.0.safetensors`, ~6.9 GB,
  from <https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0>, into
  the same `models/checkpoints` folder). SDXL base 1.0 is under the CreativeML
  Open RAIL++-M licence (commercial use allowed, with use restrictions; read it).
  Without the file, choosing High quality reports the model as not installed;
  Fast keeps working. FLUX.1-schnell (Apache-2.0) is **not** supported yet: it
  needs a different workflow and more than 8 GB of VRAM at full precision.
* **Change the picture** uses `COMFYUI_EDIT_WORKFLOW=sdxl_img2img` with the
  normal (Lightning) checkpoint: no extra download. It repaints the whole
  picture a little (strength 0.3–0.8); there are no masks.

## 4. Connect AMY

In `AMY-backend/.env` (copy from `.env.example` if you have none):

```dotenv
MOCK_MODE=false
AI_PROVIDER=ollama
AI_IMAGE_PROVIDER=comfyui
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:8b
COMFYUI_BASE_URL=http://127.0.0.1:8188
COMFYUI_CHECKPOINT=sdxl_lightning_4step.safetensors
COMFYUI_WORKFLOW=sdxl_lightning
GPU_SEQUENTIAL_LOADING=true
SEARCH_PROVIDER=duckduckgo
```

Restart the backend. In the app, **Settings → AI models** shows both models as
*Ready* (admins also see model names and GPU memory). The **Create** page runs
research → post → poster.

Start order: Ollama (already running as a service) → ComfyUI → AMY backend → AMY frontend.

### Voice commands (optional)

The microphone button uses your browser's speech recognition unless the server
has a local speech model. To transcribe on your own machine instead:

```bash
cd AMY-backend && .venv/bin/pip install faster-whisper
```

Then (in `.env`) keep `VOICE_STT=auto`; `VOICE_STT_MODEL=base` runs on the CPU
(`VOICE_STT_DEVICE=cpu`) so it does not compete with Ollama/ComfyUI for the
8 GB card. The model downloads on first use. Recordings are limited to 30 s,
kept only in a temporary folder while being transcribed, and never logged.

## 5. Check real inference

With both services running, from `AMY-backend/`:

```powershell
.venv\Scripts\python -m scripts.check_local_ai
```

It asks the content model for a JSON answer, generates one 1024×1024 image,
composes a poster, prints timings and writes the files to
`storage/model-check/`. `--text-only` / `--image-only` test one model.

The same checks as tests (skipped unless enabled):

```powershell
$env:AMY_LIVE_MODELS="1"; .venv\Scripts\python -m pytest -q tests/live; Remove-Item Env:AMY_LIVE_MODELS
```

Typical timings on an 8 GB laptop GPU (first run is slower while models load
from disk): post 20–60 s, image 5–15 s, model switch 5–20 s.

## 6. GPU guide

| Setting | Default | When to change |
|---|---|---|
| `GPU_SEQUENTIAL_LOADING` | `true` | Keep `true` below ~16 GB VRAM. With 16 GB+ you may set `false` so both stay loaded. |
| `OLLAMA_KEEP_ALIVE` | `5m` | How long the content model stays loaded after a request. |
| `OLLAMA_NUM_CTX` | `8192` | Context size in tokens. 4096 saves memory but long research material may be cut. |
| `OLLAMA_THINK` | `false` | `true` lets Qwen 3 reason first: slower, sometimes better. |
| `IMAGE_RESOLUTION_SCALE` | `1.0` | `0.75` if images run out of memory; posters are still exported at LinkedIn size. |
| `COMFYUI_WORKFLOW` | `sdxl_lightning` | `sdxl_standard` for other SDXL checkpoints. |

* AMY runs **one GPU job at a time per backend process**. Run one worker on a
  one-GPU machine (the default in-process queue already does this).
* If an image runs out of GPU memory, AMY frees ComfyUI's memory and retries
  once at 75 % size; if that also fails the user sees a clear message.
* **Settings → AI models → Free GPU memory** (admins) unloads both models, e.g.
  before gaming or video editing.
* Close other GPU-heavy apps (games, browsers with hardware video) while generating.

## 7. Docker

The compose stack (`AMY-Deployment/docker/docker-compose.yml`) runs AMY in
containers and reaches the models **on the host** through
`host.docker.internal` (`OLLAMA_BASE_URL` / `COMFYUI_BASE_URL` defaults there).
On Linux, Ollama must listen on more than localhost for containers to reach it:
set `OLLAMA_HOST=0.0.0.0` for the Ollama service and start ComfyUI with
`--listen 0.0.0.0`, and firewall those ports from the outside world.

Running the models in containers too is possible (`ollama/ollama` image with
`--gpus all`, a ComfyUI image with the NVIDIA container toolkit); point the two
URLs at those containers. This is not part of the default stack.

## 8. Hosting on a server

Step by step (compose file with the models in containers, HTTPS, backups):
[GPU_SERVER_HOSTING.md](GPU_SERVER_HOSTING.md).

For a hosted AMY, run Ollama and ComfyUI on a GPU server (12–24 GB VRAM lets
both stay loaded: set `GPU_SEQUENTIAL_LOADING=false`) in the same private
network as the AMY backend and worker. **Never expose Ollama or ComfyUI to the
internet**: neither has authentication. Only the AMY frontend (port 8080)
should be public. With several workers on one GPU, keep a single worker for AI
jobs or add a queue per GPU.

## 9. Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| "The content model is not running" | Ollama not started / wrong URL | Start Ollama; check `curl http://127.0.0.1:11434/api/version`; check `OLLAMA_BASE_URL`. |
| "The content model is not installed" | Model not pulled | `ollama pull qwen3:8b` (or the `OLLAMA_MODEL` you set). |
| ComfyUI exits with `cudaErrorNotSupported` / `access violation` | NVIDIA driver older than ComfyUI's PyTorch build | Update the NVIDIA driver and restart Windows. |
| Images are pure coloured noise (static) | ComfyUI's PyTorch is an older CUDA build than it expects (warning "PYTORCH CUDA VERSION BELOW 13.0") | Update the driver, then `python_embeded\python.exe -m pip install --force-reinstall --no-deps torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130`. |
| "The image model is not running" | ComfyUI not started / wrong port | Start ComfyUI (`run_nvidia_gpu.bat`); open `http://127.0.0.1:8188`; check `COMFYUI_BASE_URL`. |
| "checkpoint is not installed" / Models page *Model not installed* | File missing or different name | Put the `.safetensors` in `ComfyUI/models/checkpoints`, restart ComfyUI, match `COMFYUI_CHECKPOINT`. |
| "The graphics card ran out of memory" | Both models or another app on the GPU | Keep `GPU_SEQUENTIAL_LOADING=true`; *Free GPU memory*; close GPU apps; `IMAGE_RESOLUTION_SCALE=0.75`; `OLLAMA_NUM_CTX=4096`. |
| "answer did not have the expected format" | Small model produced bad JSON twice | Retry; set `OLLAMA_JSON_REPAIRS=2`; or use a larger model. |
| "took too long" | First load from a slow disk, or CPU only | Retry once models are loaded; raise `AI_TIMEOUT_SECONDS` / `COMFYUI_TIMEOUT_SECONDS`. |
| Research shows "No web sources" | Search blocked or rate-limited | Retry later; set `SEARCH_PROVIDER=searxng` and `SEARXNG_URL` to your own SearXNG; add page URLs directly. |
| Pages with JavaScript content are empty | Static fetch only | `pip install -r requirements/research.txt`, `playwright install chromium`, `RESEARCH_USE_PLAYWRIGHT=true`. |
| Everything shows *Demo mode* | `MOCK_MODE=true` | Set `MOCK_MODE=false` and restart the backend. |
| Backend fails at start: `AI_PROVIDER` "openai"/"gemini" invalid | Old `.env` | Those providers were removed; set `AI_PROVIDER=ollama` and `AI_IMAGE_PROVIDER=comfyui`. |
