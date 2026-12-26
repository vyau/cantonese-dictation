#!/usr/bin/env python3
"""
Cantonese dictation -> types Simplified Chinese at the cursor (X11).

Listens to the microphone. While "armed" (toggled by a global hotkey, default
Ctrl+Alt+D), it detects speech, transcribes Cantonese with SenseVoice (fast,
CPU-only), normalizes Traditional -> Simplified via OpenCC, and pastes the
result at the current cursor position (CLIPBOARD + Ctrl+V through XTEST).

Only needs pure-python X11 (python-xlib) + a running X11 display: no sudo,
xdotool or xclip.

Usage:
    PYTHONPATH=site python3 dictate.py [options]

Options:
    --language LANG   SenseVoice language: auto | yue | zh | en | ja | ko
                      (default auto)
    --sensevoice DIR  dir containing model.int8.onnx + tokens.txt
    --hotkey KEY      global toggle hotkey "mod+key" (default ctrl+alt+d)
    --energy THRESH   RMS energy threshold 0..1 (default 0.012)
    --silence SEC     seconds of silence to close an utterance (default 0.9)
    --min SEC         minimum speech length to transcribe (default 0.4)
    --max SEC         hard cap per utterance (default 25)
    --mic N           sounddevice input device index (default: system default)
    --threads N       onnxruntime threads (default 4)
"""

import argparse
import os
import queue
import threading
import time

import numpy as np

# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
SAMPLE_RATE = 16000

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dictate.state")


def log(msg):
    print(f"[dictate] {msg}", flush=True)


def set_state(state):
    try:
        with open(STATE_FILE, "w") as f:
            f.write(state)
    except OSError:
        pass


# --------------------------------------------------------------------------
# SenseVoice transcriber (sherpa-onnx) -> Traditional/Simplified via OpenCC
# --------------------------------------------------------------------------
class Transcriber:
    def __init__(self, model_dir, language, threads):
        import sherpa_onnx
        from opencc import OpenCC
        self._cc = OpenCC("t2s")
        self._rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
            model=os.path.join(model_dir, "model.int8.onnx"),
            tokens=os.path.join(model_dir, "tokens.txt"),
            num_threads=threads,
            use_itn=True,
            language=language,
            debug=False,
        )

    def transcribe(self, audio):
        """audio: float32 numpy array, 16 kHz mono. Returns simplified text."""
        samples = audio.astype(np.float32)
        stream = self._rec.create_stream()
        stream.accept_waveform(SAMPLE_RATE, samples)
        self._rec.decode_stream(stream)
        raw = stream.result.text.strip()
        if not raw:
            return ""
        # normalize: strip any language tags, convert traditional -> simplified
        return self._cc.convert(raw)


# --------------------------------------------------------------------------
# Typing / hotkey via Xlib (single-threaded event loop, owns CLIPBOARD)
# --------------------------------------------------------------------------
class XController:
    """Owns the CLIPBOARD selection, serves text on request, pastes at cursor,
    and watches a global hotkey. All Xlib work happens on this object's loop
    thread (Xlib is not thread-safe)."""

    def __init__(self, hotkey, on_toggle):
        from Xlib import X, XK, display
        from Xlib import Xatom
        from Xlib.ext import xtest

        self.X = X
        self.XK = XK
        self.Xatom = Xatom
        self.display = display
        self.xtest = xtest

        self.on_toggle = on_toggle
        self._text = ""
        self._armed = False
        self._mods, self._keysym = self._parse_hotkey(hotkey)

    def _parse_hotkey(self, spec):
        modmap = {
            "ctrl": self.X.ControlMask,
            "control": self.X.ControlMask,
            "alt": self.X.Mod1Mask,
            "mod1": self.X.Mod1Mask,
            "shift": self.X.ShiftMask,
            "super": self.X.Mod4Mask,
            "meta": self.X.Mod4Mask,
            "win": self.X.Mod4Mask,
        }
        parts = spec.replace(" ", "").lower().split("+")
        key = parts[-1]
        mask = 0
        for m in parts[:-1]:
            if m not in modmap:
                raise ValueError(f"unknown modifier: {m}")
            mask |= modmap[m]
        keysym = self.XK.string_to_keysym(key)
        if keysym == 0:
            raise ValueError(f"unknown key: {key}")
        return mask, keysym

    def setup(self):
        d = self.d = self.display.Display()
        self.root = d.screen().root

        # CLIPBOARD owner window (input-only, never mapped)
        self.win = self.root.create_window(
            0, 0, 1, 1, 0, d.screen().root_depth,
            self.X.InputOutput, self.X.CopyFromParent,
        )
        self.atom_clip = d.intern_atom("CLIPBOARD")
        self.atom_utf8 = d.intern_atom("UTF8_STRING")
        self.atom_string = d.intern_atom("STRING")
        self.atom_text = d.intern_atom("TEXT")
        self.atom_targets = d.intern_atom("TARGETS")

        self._claim_clipboard()

        # Grab the global hotkey
        keycode = d.keysym_to_keycode(self._keysym)
        self.root.grab_key(
            keycode, self._mods, 1,
            self.X.GrabModeAsync, self.X.GrabModeAsync,
        )
        d.flush()
        self.ready = True

    def _claim_clipboard(self):
        self.win.set_selection_owner(self.atom_clip, self.X.CurrentTime)
        self.d.flush()

    def _send_selection_notify(self, req, prop):
        from Xlib import protocol
        ev = protocol.event.SelectionNotify(
            time=self.X.CurrentTime,
            requestor=req.requestor,
            selection=req.selection,
            target=req.target,
            property=prop,
        )
        req.requestor.send_event(ev, event_mask=0, propagate=0)
        self.d.flush()

    def _handle_event(self, e):
        X = self.X
        if e.type == X.KeyPress:
            if e.detail == self.d.keysym_to_keycode(self._keysym) and \
               (e.state & self._mods) == self._mods:
                self.armed = not self._armed
                self.on_toggle(self._armed)
        elif e.type == X.SelectionRequest:
            self._handle_selection(e)

    def _handle_selection(self, req):
        target_name = self.d.get_atom_name(req.target)
        prop = req.property if req.property != 0 else req.target

        if target_name == "TARGETS":
            atoms = [self.atom_utf8, self.atom_string, self.atom_text, self.atom_targets]
            req.requestor.change_property(
                prop, self.Xatom.ATOM, 32,
                b"".join(a.to_bytes(4, "little") for a in atoms),
            )
            self._send_selection_notify(req, prop)
            return
        if target_name in ("UTF8_STRING", "STRING", "TEXT", "COMPOUND_TEXT") and self._text:
            req.requestor.change_property(prop, req.target, 8,
                                          self._text.encode("utf-8"))
            self._send_selection_notify(req, prop)
            return
        # Cannot serve: notify with property=0 (refusal)
        self._send_selection_notify(req, 0)

    def type_text(self, text):
        """Put `text` on the CLIPBOARD and emit Ctrl+V."""
        if not text:
            return
        self._text = text
        self._claim_clipboard()

        kc_v = self.d.keysym_to_keycode(self.XK.string_to_keysym("v"))
        kc_ctrl = self.d.keysym_to_keycode(self.XK.string_to_keysym("Control_L"))
        X = self.X
        self.xtest.fake_input(self.d, X.KeyPress, kc_ctrl)
        self.xtest.fake_input(self.d, X.KeyPress, kc_v)
        self.xtest.fake_input(self.d, X.KeyRelease, kc_v)
        self.xtest.fake_input(self.d, X.KeyRelease, kc_ctrl)
        self.d.flush()

    def run(self, typing_q, stop):
        d = self.d
        while not stop.is_set():
            while d.pending_events():
                e = d.next_event()
                self._handle_event(e)
            try:
                text = typing_q.get_nowait()
                self.type_text(text)
                log(f"typed: {text}")
            except queue.Empty:
                pass
            time.sleep(0.01)

    @property
    def armed(self):
        return self._armed

    @armed.setter
    def armed(self, v):
        self._armed = v
        set_state("armed" if v else "idle")


# --------------------------------------------------------------------------
# Audio capture + VAD
# --------------------------------------------------------------------------
class Microphone:
    """Continuously captures 16k mono float32. While armed, segments speech
    via simple RMS-energy VAD and pushes utterances to a queue."""

    def __init__(self, device, energy, silence, min_len, max_len, armed):
        import sounddevice as sd
        self.sd = sd
        self.device = device
        self.energy = energy
        self.silence = silence
        self.min_len = min_len
        self.max_len = max_len
        self._armed = armed  # callable -> bool

        self._buf = []
        self._recording = False
        self._silent = 0.0
        self._len = 0.0
        self._speech_len = 0.0

    def _reset(self):
        self._buf = []
        self._recording = False
        self._silent = 0.0
        self._len = 0.0
        self._speech_len = 0.0

    def _cb(self, indata, frames, t, status):
        mono = indata[:, 0].copy()
        if not self._armed():
            self._reset()
            return
        rms = float(np.sqrt(np.mean(mono ** 2)))
        self._buf.append(mono)
        self._len += frames / SAMPLE_RATE
        if rms >= self.energy:
            self._recording = True
            self._speech_len += frames / SAMPLE_RATE
            self._silent = 0.0
        elif self._recording:
            self._silent += frames / SAMPLE_RATE

        too_long = self._len >= self.max_len
        gap = self._recording and self._silent >= self.silence

        if (gap or too_long) and self._recording:
            audio = np.concatenate(self._buf)
            speech_len = self._speech_len
            self._reset()
            if speech_len >= self.min_len:
                self.utterances.put(audio)

    def run(self, utterances, stop):
        self.utterances = utterances
        with self.sd.InputStream(
            samplerate=SAMPLE_RATE, channels=1, dtype="float32",
            device=self.device, callback=self._cb,
        ):
            while not stop.is_set():
                time.sleep(0.1)


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--language", default="auto")
    ap.add_argument("--sensevoice", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "sensevoice"))
    ap.add_argument("--hotkey", default="ctrl+alt+d")
    ap.add_argument("--energy", type=float, default=0.012)
    ap.add_argument("--silence", type=float, default=0.9)
    ap.add_argument("--min", type=float, default=0.4, dest="min_len")
    ap.add_argument("--max", type=float, default=25.0, dest="max_len")
    ap.add_argument("--mic", type=int, default=None)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()

    set_state("loading")

    armed = threading.Event()

    log(f"loading SenseVoice model from {args.sensevoice} ...")
    tr = Transcriber(args.sensevoice, args.language, args.threads)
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