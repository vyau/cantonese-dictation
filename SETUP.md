# Cantonese Dictation → Simplified Chinese at Cursor (Linux/X11)

Real-time Cantonese voice dictation that types Simplified Chinese wherever your
cursor is.  Press a hotkey to arm, speak, and each utterance is transcribed and
pasted at the cursor.  Two variants:

|                    | CPU (SenseVoice)                  | GPU (faster-whisper)                |
|--------------------|-----------------------------------|-------------------------------------|
| Engine             | sherpa-onnx (non-autoregressive)  | CTranslate2 + CUDA                  |
| Model              | SenseVoice int8 (237 MB)          | Whisper large-v3-turbo (~1.6 GB)    |
| Latency per 5s     | ~0.3 s                            | ~0.5–2 s                            |
| Accuracy           | Good                              | Excellent                           |
| GPU required       | No                                | NVIDIA, 4+ GB VRAM                  |

The CPU variant works on any Linux machine.  The GPU variant
is in `gpu/` — deploy it on a machine with an NVIDIA GPU for the best
Cantonese accuracy.

---

# CPU variant (SenseVoice)

## Install (one time)

No sudo, no system changes.  Everything lives in `site/`.

```bash
cd CANTONESE
python3 -m pip install --target ./site -r requirements-cpu.txt
```

### Download the SenseVoice model

The ONNX model (~237 MB) is too large for GitHub, but the sherpa-onnx project
already publishes a pre-converted SenseVoice model with Cantonese support.
Download it from HuggingFace (no login required):

```bash
pip install huggingface-hub
huggingface-cli download csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09 \
    --local-dir models/sensevoice/
```

This fetches `model.int8.onnx` and `tokens.txt`, which must both live in
`models/sensevoice/`.

## Run

```bash
cd CANTONESE
./run.sh
```

- Press **Ctrl+Alt+D** to arm / disarm.
- Speak Cantonese.  After ~0.9 s of silence it transcribes and types.
- Ctrl+C to quit.

## Options

```bash
./run.sh --hotkey ctrl+alt+g       # change the toggle hotkey
./run.sh --language yue            # force Cantonese (default: auto-detect)
./run.sh --language zh             # force Mandarin
./run.sh --sensevoice /path/model  # custom SenseVoice model directory
./run.sh --threads 2               # onnxruntime threads (default 4)
./run.sh --energy 0.015            # raise threshold if it triggers on noise
./run.sh --energy 0.008            # lower if it misses your speech
./run.sh --silence 1.2             # longer pause before committing
./run.sh --min 0.6                 # minimum speech length (seconds)
./run.sh --mic N                   # pick a specific input device
```

List input devices:
```bash
cd CANTONESE && PYTHONPATH=./site python3 -c "import sounddevice as sd; print(sd.query_devices())"
```

## Troubleshooting CPU

**No characters appear after arming**

Check mic, VAD, and typing independently:

```bash
# 1. Mic test — record 3s and play it back
arecord -d 3 -f S16_LE -r 16000 -c 1 /tmp/test.wav && aplay /tmp/test.wav

# 2. VAD sensitivity test (speak and watch for "would trigger" lines)
cd CANTONESE && PYTHONPATH=./site python3 -c "
import sounddevice as sd, numpy as np
def cb(d,f,t,s):
    rms=float(np.sqrt(np.mean(d[:,0]**2)))
    print(f' rms={rms:.6f}',end='\r')
    if rms>0.012: print(f'\n>>> would trigger VAD (rms={rms:.4f})')
print('Speak now — Ctrl+C to quit')
with sd.InputStream(samplerate=16000,channels=1,callback=cb): input()
"

# 3. Typing test (focus a text editor first, then run)
cd CANTONESE && DISPLAY=:0 PYTHONPATH=./site python3 test_typing.py
```

If the RMS never clears 0.012, re-run with `--energy 0.006`.

**Hotkey not working**: another app may already own Ctrl+Alt+D.  Use
`--hotkey ctrl+alt+g` or another free combo.  (If the daemon prints
"hotkey armed: ..." without error, the grab succeeded.)

**Mic not capturing**: check levels in `pavucontrol` or `alsamixer`.


# GPU variant (faster-whisper)

Deploy this on a machine with an NVIDIA GPU (tested target: RTX 3050 4+ GB).

## Setup

### 1. Copy the code

Copy the entire `CANTONESE/` directory to the GPU machine.  At minimum you need:
- `CANTONESE/dictate.py` (the GPU script imports from it)
- `CANTONESE/gpu/` (the GPU daemon and run script)

The `models/` and `site/` directories from the CPU machine are not needed.

### 2. Create a virtual environment and install packages

```bash
cd CANTONESE
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-gpu.txt
```

No CUDA toolkit install needed — the `ctranslate2` wheel bundles CUDA runtime
libraries.  As long as `nvidia-smi` works, inference will use the GPU.

### 3. HuggingFace login (model is gated)

```bash
huggingface-cli login
# Paste your HF token (create one at https://huggingface.co/settings/tokens).
```

Then open this URL in a browser and click **Accept** on the license:
https://huggingface.co/deepdml/faster-whisper-large-v3-turbo

The model will download automatically on first run (~1.6 GB into `~/.cache/huggingface`).

### 4. Run

```bash
cd CANTONESE
chmod +x gpu/run.sh
./gpu/run.sh
```

Same UX as the CPU variant: **Ctrl+Alt+D** to toggle, speak Cantonese, text
appears at the cursor.

## GPU options

```bash
./gpu/run.sh --language yue     # force Cantonese (default: auto)
./gpu/run.sh --language zh      # force Mandarin
./gpu/run.sh --compute int8     # half VRAM, slightly lower accuracy
./gpu/run.sh --device cpu       # force CPU (slow, for testing)
./gpu/run.sh --model deepdml/faster-whisper-large-v3-turbo
./gpu/run.sh --hotkey ctrl+alt+g
./gpu/run.sh --energy 0.008
./gpu/run.sh --threads 4        # CPU threads for data loading
```

## GPU troubleshooting

**"Invalid username or password" at startup**: you have not logged in with
`huggingface-cli login` or have not accepted the model license.  Re-check step 3.

**CUDA out of memory**: the fp16 model needs ~3 GB VRAM for inference.  Use
`--compute int8` to halve it (~1.5 GB).  Close other GPU apps.

**No GPU detected / falls back to CPU**: verify `nvidia-smi` works, and that
you installed `faster-whisper` in the venv (not the CPU `site/` dir).  Check
with:
```bash
python3 -c "import ctranslate2; print(ctranslate2.get_cuda_device_count())"
```
If it prints `0`, the ctranslate2 wheel may not have CUDA support — try
`pip uninstall ctranslate2 && pip install ctranslate2` to force re-download
of the CUDA wheel for your platform.


# Files

```
CANTONESE/
  dictate.py              CPU daemon (SenseVoice + VAD + OpenCC + X11 typing)
  run.sh                  CPU launcher
  test_typing.py          X11 clipboard + XTEST verification
  requirements-cpu.txt    pip dependencies for CPU variant
  requirements-gpu.txt    pip dependencies for GPU variant
  README.md               quick-start guide
  SETUP.md                this file
  LICENSE                 MIT license
  THIRD_PARTY_NOTICES.md  open source dependency listing
  .gitignore

  models/sensevoice/
    tokens.txt            SenseVoice tokenizer (downloaded with the model)
    model.int8.onnx       SenseVoice int8 model (downloaded, ~237 MB — see install above)
    test_wavs/            Cantonese test audio samples

  gpu/
    dictate.py            GPU daemon (faster-whisper CUDA — imports from parent)
    run.sh                GPU launcher
    README.md             GPU-specific notes
```


# How it works (both variants)

```
 Microphone (sounddevice, 16 kHz mono)
      │
      ▼
  RMS-energy VAD ── armed? ──no──▶ discard
      │
     yes
      │
      ▼
  Utterance queue
      │
      ▼
  Transcriber (SenseVoice or faster-whisper)
      │
      ▼
  OpenCC t2s (Traditional → Simplified)
      │
      ▼
  X11 CLIPBOARD owner + Ctrl+V via XTEST
      │
      ▼
  Text appears at cursor
```

The daemon never touches your IME — it owns the CLIPBOARD selection and
emits Ctrl+V, so it types into any app that accepts paste.
