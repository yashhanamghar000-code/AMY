# One-command setup and check of AMY's two local AI models (Windows).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File AMY-Deployment\scripts\windows\setup_local_ai.ps1
#
# What it does (nothing is installed system-wide):
#   1. checks Ollama and pulls the content model if missing
#   2. downloads the SDXL-Lightning checkpoint into ComfyUI (resumes if interrupted)
#   3. checks that ComfyUI's PyTorch can use the GPU (else: update the NVIDIA
#      driver; an older PyTorch build makes current ComfyUI produce noise images)
#   4. starts ComfyUI in its own window and waits until it answers
#   5. sets AMY-backend\.env to the local models (backup: .env.before-local-ai)
#   6. runs the real inference check for both models
#
# Re-run it any time; finished steps are skipped.

param(
    [string]$ComfyDir = "$HOME\Desktop\AMI\ComfyUI_windows_portable",
    [string]$OllamaModel = "qwen3:8b",
    [string]$Checkpoint = "sdxl_lightning_4step.safetensors",
    [string]$CheckpointUrl = "https://huggingface.co/ByteDance/SDXL-Lightning/resolve/main/sdxl_lightning_4step.safetensors"
)

# "Continue": tools print warnings on stderr; every step checks its own result.
$ErrorActionPreference = "Continue"
$Backend = (Resolve-Path "$PSScriptRoot\..\..\..\AMY-backend" -ErrorAction Stop).Path

function Step($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "    OK  $text" -ForegroundColor Green }
function Fail($text) { Write-Host "    !!  $text" -ForegroundColor Red; exit 1 }

function Test-Url($url) {
    try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 $url | Out-Null; return $true } catch { return $false }
}

# --------------------------------------------------------------------- 1
Step "Content model (Ollama)"
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Fail "Ollama is not installed. Install it from https://ollama.com/download and run this again."
}
if (-not (Test-Url "http://127.0.0.1:11434/api/version")) {
    Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}
$models = (& ollama list) -join "`n"
if ($models -notmatch [regex]::Escape($OllamaModel)) {
    & ollama pull $OllamaModel
    if ($LASTEXITCODE -ne 0) { Fail "Could not download $OllamaModel." }
}
Ok "$OllamaModel is installed"

# --------------------------------------------------------------------- 2
Step "Image model file"
$python = Join-Path $ComfyDir "python_embeded\python.exe"
if (-not (Test-Path $python)) {
    Fail "ComfyUI not found in $ComfyDir. Pass -ComfyDir <folder> if it is somewhere else."
}
$ckptDir = Join-Path $ComfyDir "ComfyUI\models\checkpoints"
$ckptPath = Join-Path $ckptDir $Checkpoint
New-Item -ItemType Directory -Force $ckptDir | Out-Null
$size = 0
if (Test-Path $ckptPath) { $size = (Get-Item $ckptPath).Length }
if ($size -lt 6000000000) {
    Write-Host "    Downloading $Checkpoint (~6.9 GB). This takes a while; it resumes if interrupted."
    & curl.exe -L -C - --retry 5 -o $ckptPath $CheckpointUrl
    if ($LASTEXITCODE -ne 0) { Fail "Download failed. Run this script again to resume." }
    $size = (Get-Item $ckptPath).Length
    if ($size -lt 6000000000) { Fail "The file is only $size bytes. Run this script again to resume." }
}
Ok ("{0} ({1:N1} GB)" -f $Checkpoint, ($size / 1GB))

# --------------------------------------------------------------------- 3
Step "GPU support inside ComfyUI"
$cudaOk = (& $python -c "import torch; print(torch.cuda.is_available())" 2>$null | Select-Object -Last 1)
if ($cudaOk -ne "True") {
    # Do NOT swap ComfyUI's PyTorch for an older CUDA build: current ComfyUI
    # then runs without errors but produces pure noise images.
    Fail ("ComfyUI's PyTorch cannot use the GPU: the NVIDIA driver is too old. " +
          "Update it (nvidia.com/drivers, then restart Windows) and run this again.")
}
$cudaVersion = (& $python -c "import torch; print(torch.version.cuda or '')" 2>$null | Select-Object -Last 1)
if ($cudaVersion -and [int]($cudaVersion.Split(".")[0]) -lt 13) {
    Write-Host "    PyTorch uses CUDA $cudaVersion; this ComfyUI needs CUDA 13 (images come out as noise)." -ForegroundColor Yellow
    Write-Host "    Update the NVIDIA driver, close ComfyUI, then restore the matching PyTorch with:" -ForegroundColor Yellow
    Write-Host "    `"$python`" -m pip install --force-reinstall --no-deps torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu130"
    Fail "Wrong PyTorch build for this ComfyUI."
}
$gpu = (& $python -c "import torch; print(torch.cuda.get_device_name(0))" 2>$null | Select-Object -Last 1)
Ok "PyTorch sees $gpu"

# --------------------------------------------------------------------- 4
Step "Start ComfyUI"
if (-not (Test-Url "http://127.0.0.1:8188/system_stats")) {
    Start-Process -FilePath (Join-Path $ComfyDir "run_nvidia_gpu.bat") -WorkingDirectory $ComfyDir
    Write-Host "    Waiting for ComfyUI (a new window opened; keep it open)..."
    $deadline = (Get-Date).AddMinutes(4)
    while (-not (Test-Url "http://127.0.0.1:8188/system_stats")) {
        if ((Get-Date) -gt $deadline) { Fail "ComfyUI did not start. Look at its window for the error." }
        Start-Sleep -Seconds 3
    }
}
Ok "ComfyUI is running on 127.0.0.1:8188"

# --------------------------------------------------------------------- 5
Step "Point AMY at the local models"
$envFile = Join-Path $Backend ".env"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $Backend ".env.example") $envFile }
$backup = "$envFile.before-local-ai"
if (-not (Test-Path $backup)) { Copy-Item $envFile $backup }
$wanted = [ordered]@{
    "MOCK_MODE" = "false"; "AI_PROVIDER" = "ollama"; "AI_IMAGE_PROVIDER" = "comfyui"
    "OLLAMA_MODEL" = $OllamaModel; "COMFYUI_CHECKPOINT" = $Checkpoint
}
$lines = [System.Collections.Generic.List[string]](Get-Content $envFile)
foreach ($key in $wanted.Keys) {
    $line = "$key=$($wanted[$key])"
    $index = -1
    for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match "^\s*$key\s*=") { $index = $i; break } }
    if ($index -ge 0) { $lines[$index] = $line } else { $lines.Add($line) }
}
# UTF-8 without BOM (a BOM would hide the first setting from the backend)
[System.IO.File]::WriteAllLines($envFile, $lines, (New-Object System.Text.UTF8Encoding($false)))
Ok ".env updated (old copy: .env.before-local-ai)"

# --------------------------------------------------------------------- 6
Step "Real inference check (both models)"
Push-Location $Backend
try {
    & ".venv\Scripts\python.exe" -m scripts.check_local_ai
    $code = $LASTEXITCODE
} finally { Pop-Location }
if ($code -ne 0) { Fail "A model check failed (see above). Noise or blank images are rejected automatically: update the NVIDIA driver and keep ComfyUI's own PyTorch." }

Write-Host ""
Write-Host "All done. Test poster: $Backend\storage\model-check\poster.png" -ForegroundColor Green
Write-Host "The image passed the automatic noise/blank check; still open it once and look at it."
Write-Host "Start AMY with AMY-Deployment\scripts\windows\start_amy.bat and open http://127.0.0.1:5173/create"
