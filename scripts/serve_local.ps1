# Serves the local model with an OpenAI-compatible API on http://127.0.0.1:8090/v1
#
#   powershell -ExecutionPolicy Bypass -File scripts\serve_local.ps1
#
# Needs: .local\llama.cpp (Windows CUDA build b13638 from github.com/ggml-org/llama.cpp/releases)
#        .local\models\UD-IQ3_S (scripts\fetch_model.py)
param(
    [int]$Port = 8090,
    [int]$CpuMoeLayers = 30,  # layers whose expert weights stay in RAM; lower it if VRAM is free
    [int]$Batch = 2048        # tokens per prompt batch; a large one makes reading the prompt much faster
)

$root = Split-Path $PSScriptRoot -Parent
$model = Join-Path $root ".local\models\UD-IQ3_S\Qwen4-35B-A3B-UD-IQ3_S-00001-of-00002.gguf"

$arguments = @(
    "--model", $model,
    "--alias", "qwen4-35b-a3b-ud-iq3_s",
    "--host", "127.0.0.1", "--port", $Port,
    "--ctx-size", 32768, "--parallel", 1,           # one agent at a time, one full context window
    "--n-gpu-layers", 999, "--n-cpu-moe", $CpuMoeLayers,   # attention on the GPU, most experts in RAM
    "--ubatch-size", $Batch, "--cache-ram", 0,      # RAM is scarce, so no second prompt cache in it
    "--load-mode", "mmap", "--lazy-mode", "on",     # the 11 GB n-gram embedding stays on the SSD
    "-ot", "per_layer_token_embd=CPU",
    "--reasoning", "off"                            # same condition for every architecture
)
& (Join-Path $root ".local\llama.cpp\llama-server.exe") @arguments
