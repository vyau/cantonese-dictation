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
| Script             | `./run.sh`                        | `./gpu/run.sh`                      |

The CPU variant works on any Linux machine.  The GPU variant lives in `gpu/` —
deploy it on a machine with an NVIDIA GPU for best Cantonese accuracy.

## Requirements

- Linux with X11 (Xorg) — Wayland needs a different injection method
- Python 3.9+
- A working microphone (ALSA/PipeWire/PulseAudio)

## Install (CPU variant)

```bash
cd CANTONESE
python3 -m pip install --target ./site -r requirements-cpu.txt
```

No sudo, no system changes — everything lives in `site/`.

### Download the SenseVoice model

The ONNX model (~237 MB) is too large for GitHub, but the sherpa-onnx project
already publishes a pre-converted SenseVoice model with Cantonese support.
Download it from HuggingFace (no login required):

```bash
pip install huggingface-hub
huggingface-cli download csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09 \
    --local-dir models/sensevoice/
```

This fetches `model.int8.onnx` and `tokens.txt`.  Both files must live in
`models/sensevoice/`.

## Install (GPU variant)

```bash
cd CANTONESE
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-gpu.txt
```

Then log in to HuggingFace and accept the model license (the model is gated):

```bash
huggingface-cli login
# Open https://huggingface.co/deepdml/faster-whisper-large-v3-turbo and accept.
```

See [gpu/README.md](gpu/README.md) for full GPU setup details.

## Run (CPU)

```bash
cd CANTONESE
./run.sh                    # default hotkey Ctrl+Alt+D
```

- Press **Ctrl+Alt+D** to arm / disarm.
- Speak Cantonese.  After ~0.9 s of silence it transcribes and types.
- Output is Simplified Chinese (Traditional forms like 飲/點/唔該 are
  converted, Cantonese words like 唔/嘅/呢 remain, as written Cantonese).
- Ctrl+C to quit.

## Options (both variants)

```bash
./run.sh --hotkey ctrl+alt+g       # change the toggle hotkey
./run.sh --language yue            # force Cantonese (default: auto-detect)
./run.sh --language zh             # force Mandarin
./run.sh --sensevoice /path/model  # custom SenseVoice model directory (CPU)
./run.sh --threads 2               # onnxruntime threads, default 4 (CPU)
./run.sh --energy 0.015            # raise threshold if it triggers on noise
./run.sh --energy 0.008            # lower if it misses your speech
./run.sh --silence 1.2             # longer pause before committing
./run.sh --min 0.6                 # minimum speech length (seconds)
./run.sh --mic N                   # pick a specific input device
```

GPU-only extras:
```bash
./gpu/run.sh --compute int8        # half VRAM, slightly lower accuracy
./gpu/run.sh --device cpu          # force CPU (slow, for testing)
```

List input devices:
```bash
cd CANTONESE && PYTHONPATH=./site python3 -c "import sounddevice as sd; print(sd.query_devices())"
```

## Troubleshooting (CPU)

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

## Troubleshooting (GPU)

See [gpu/README.md](gpu/README.md).

## Files

```
CANTONESE/
  dictate.py              CPU daemon (SenseVoice + VAD + OpenCC + X11 typing)
  run.sh                  CPU launcher
  test_typing.py          X11 clipboard + XTEST verification
  requirements-cpu.txt    pip dependencies for CPU variant
  requirements-gpu.txt    pip dependencies for GPU variant
  README.md               this file
  SETUP.md                detailed setup guide
  LICENSE                 MIT license
  THIRD_PARTY_NOTICES.md  open source dependency listing
  .gitignore

  models/sensevoice/
    tokens.txt            SenseVoice tokenizer (downloaded with the model)
    model.int8.onnx       SenseVoice int8 model (downloaded, ~237 MB — see install)

  gpu/
    dictate.py            GPU daemon (faster-whisper CUDA)
    run.sh                GPU launcher
    README.md             GPU-specific notes
```

## How it works (both variants)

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

## License

MIT — see [LICENSE](LICENSE).  Open source dependencies are listed in
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
