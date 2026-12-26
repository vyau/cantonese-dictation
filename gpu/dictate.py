#!/usr/bin/env python3
"""
Cantonese dictation GPU variant — uses faster-whisper + CUDA for better
accuracy on machines with an NVIDIA GPU.

Reuses the Microphone (VAD), XController (typing/hotkey), and OpenCC t2s
from the parent module.  Swaps out the SenseVoice Transcriber for
faster-whisper large-v3-turbo on GPU.

Usage:
    pip install faster-whisper sounddevice python-xlib opencc-python-reimplemented
    python3 gpu/dictate.py [options]

Options:
    --model ID      faster-whisper CT2 model id (default deepdml/faster-whisper-large-v3-turbo)
    --device DEV    "cuda" or "cpu" (default cuda)
    --compute TYPE  float16 | int8_float16 | int8 (default float16)
    --language LANG whisper language code: None (auto), "yue", "zh", ...
                    (default None — auto-detect)
    --threads N     CPU threads for data loading (default 4)
    --hotkey KEY    global toggle hotkey "mod+key" (default ctrl+alt+d)
    --energy THRESH RMS energy threshold 0..1 (default 0.012)
    --silence SEC   seconds of silence to close an utterance (default 0.9)
    --min SEC       minimum speech length to transcribe (default 0.4)
    --max SEC       hard cap per utterance (default 25)
    --mic N         sounddevice input device index (default: system default)
"""

import argparse
import os
import queue
import sys
import threading

import numpy as np

# Pull in the shared bits from the parent module
PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PARENT not in sys.path:
    sys.path.insert(0, PARENT)

from dictate import (  # noqa: E402
    log,
    set_state,
    Microphone,
    XController,
    SAMPLE_RATE,
    STATE_FILE,
)

# --------------------------------------------------------------------------
# GPU Transcriber — faster-whisper
# --------------------------------------------------------------------------
class Transcriber:
    def __init__(self, model_id, device, compute_type, language, cpu_threads):
        from faster_whisper import WhisperModel  # noqa: E402
        from opencc import OpenCC  # noqa: E402
        self._cc = OpenCC("t2s")
        self._language = language
        self._model = WhisperModel(
            model_id,
            device=device,
            compute_type=compute_type,
            cpu_threads=cpu_threads,
        )

    def transcribe(self, audio):
        """audio: float32 numpy array, 16 kHz mono. Returns simplified text."""
        segments, _info = self._model.transcribe(
            audio,
            language=self._language,
            beam_size=5,
            best_of=5,
            temperature=0.0,
            condition_on_previous_text=False,
            without_timestamps=True,
        )
        raw = "".join(seg.text for seg in segments).strip()
        if not raw:
            return ""
        return self._cc.convert(raw)


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="deepdml/faster-whisper-large-v3-turbo")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--compute", default="float16")
    ap.add_argument("--language", default=None)  # None = auto-detect
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--hotkey", default="ctrl+alt+d")
    ap.add_argument("--energy", type=float, default=0.012)
    ap.add_argument("--silence", type=float, default=0.9)
    ap.add_argument("--min", type=float, default=0.4, dest="min_len")
    ap.add_argument("--max", type=float, default=25.0, dest="max_len")
    ap.add_argument("--mic", type=int, default=None)
    args = ap.parse_args()

    set_state("loading")

    armed = threading.Event()

    log(f"loading model {args.model} (device={args.device}, compute={args.compute}) ...")
    tr = Transcriber(args.model, args.device, args.compute, args.language, args.threads)
    log("model ready")

    utterances = queue.Queue(maxsize=8)
    typing_q = queue.Queue(maxsize=32)
    stop = threading.Event()

    def on_toggle(state):
        if state:
            armed.set()
            log(">>> ARMED — listening for Cantonese (toggle again to stop)")
        else:
            armed.clear()
            log("<<< disarmed")

    xc = XController(args.hotkey, on_toggle)
    xc.setup()
    log(f"hotkey armed: {args.hotkey}")

    mic = Microphone(args.mic, args.energy, args.silence,
                     args.min_len, args.max_len, armed.is_set)

    audio_t = threading.Thread(target=mic.run, args=(utterances, stop), daemon=True)
    audio_t.start()

    def transcribe_worker():
        while not stop.is_set():
            try:
                audio = utterances.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                text = tr.transcribe(audio)
            except Exception as ex:
                log(f"transcribe error: {ex}")
                continue
            text = "".join(text.split()) if text else ""
            if text:
                typing_q.put(text)

    tr_t = threading.Thread(target=transcribe_worker, daemon=True)
    tr_t.start()

    set_state("idle")
    log("ready — press the hotkey to arm; Ctrl+C to quit.")

    try:
        xc.run(typing_q, stop)
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        set_state("idle")
        log("bye")


if __name__ == "__main__":
    main()