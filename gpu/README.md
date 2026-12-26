# GPU Cantonese dictation (NVIDIA, faster-whisper)

Same hotkey / VAD / typing as the CPU variant, but the transcription engine is
faster-whisper + large-v3-turbo on CUDA — the best Cantonese accuracy you can
get locally.

Requirements:
  - NVIDIA GPU with 4+ GB VRAM (RTX 3050 is plenty).
  - CUDA toolkit (the pip wheel bundles runtime libs, so `nvidia-smi` working
    is enough — no manual CUDA install needed).
  - Python 3.x with pip.

## Install (one time)

    python3 -m venv .venv && source .venv/bin/activate
    pip install faster-whisper sounddevice python-xlib opencc-python-reimplemented numpy

    # The model is gated on HuggingFace — log in and accept the license:
    pip install huggingface-hub
    huggingface-cli login
    # Open https://huggingface.co/deepdml/faster-whisper-large-v3-turbo in
    # a browser and accept the repository license.

## Run

    ./gpu/run.sh                    # default: Ctrl+Alt+D toggle, auto language
    ./gpu/run.sh --language yue     # force Cantonese
    ./gpu/run.sh --compute int8     # faster, slightly lower accuracy
    ./gpu/run.sh --model deepdml/faster-whisper-large-v3-turbo
    ./gpu/run.sh --hotkey ctrl+alt+g

## First run

The model (~1.6 GB for float16, ~800 MB for int8) downloads from HuggingFace
into ~/.cache/huggingface on first use.  Subsequent starts are instant.

## Differences from the CPU SenseVoice variant

|                    | CPU (SenseVoice)              | GPU (faster-whisper)                |
|--------------------|-------------------------------|-------------------------------------|
| Engine             | sherpa-onnx (non-autoregressive) | CTranslate2 + CUDA (autoregressive) |
| Model              | SenseVoice int8 (237 MB)      | Whisper large-v3-turbo (~1.6 GB fp16) |
| Latency per 5s     | ~0.3 s                        | ~0.5–2 s                           |
| Cantonese accuracy | Good (decent Cantonese)       | Excellent (best Whisper can do)    |

## Troubleshooting

**"Invalid username or password" at startup**: you haven't logged in with
`huggingface-cli login` and/or haven't accepted the model license at
https://huggingface.co/deepdml/faster-whisper-large-v3-turbo.

**CUDA out of memory**: the fp16 model needs ~3 GB for inference.  If your
GPU is tight try `--compute int8` (half the VRAM).

**No GPU detected**: `--device cpu` to fall back — will be very slow on CPU
(expect 5–20 s latency).