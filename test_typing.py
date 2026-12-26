#!/usr/bin/env python3
"""Verify X11 clipboard ownership + serving, and XTEST key injection."""

import sys
import threading
import time

import numpy as np  # noqa: F401  (ensure site path is on PYTHONPATH implicitly)

from Xlib import X, XK, display
from Xlib import Xatom
from Xlib.ext import xtest

TARGET_TEXT = "測試簡體字 t2s 123"


def main():
    d = display.Display()
    root = d.screen().root

    CLIPBOARD = d.intern_atom("CLIPBOARD")
    UTF8 = d.intern_atom("UTF8_STRING")
    STRING = d.intern_atom("STRING")
    TEXT = d.intern_atom("TEXT")
    TARGETS = d.intern_atom("TARGETS")
    XA_PROP = d.intern_atom("test_prop")

    # --- owner window (this process acts as the dictation daemon) ---
    owner = root.create_window(0, 0, 1, 1, 0, d.screen().root_depth,
                               X.InputOutput, X.CopyFromParent)
    owner.set_selection_owner(CLIPBOARD, X.CurrentTime)
    d.flush()

    owner_text = TARGET_TEXT

    def owner_loop(stop):
        while not stop.is_set():
            if d.pending_events():
                e = d.next_event()
                if e.type == X.SelectionRequest:
                    req = e
                    tname = d.get_atom_name(req.target)
                    prop = req.property if req.property != 0 else req.target
                    if tname == "TARGETS":
                        atoms = [UTF8, STRING, TEXT, TARGETS]
                        req.requestor.change_property(prop, Xatom.ATOM, 32,
                                                      b"".join(a.to_bytes(4, "little") for a in atoms))
                    elif tname in ("UTF8_STRING", "STRING", "TEXT") and owner_text:
                        req.requestor.change_property(prop, req.target, 8,
                                                      owner_text.encode("utf-8"))
                    else:
                        prop = 0
                    from Xlib import protocol
                    ev = protocol.event.SelectionNotify(
                        time=X.CurrentTime, requestor=req.requestor,
                        selection=req.selection, target=req.target, property=prop)
                    req.requestor.send_event(ev, event_mask=0, propagate=0)
                    d.flush()
            time.sleep(0.005)

    stop = threading.Event()
    t = threading.Thread(target=owner_loop, args=(stop,), daemon=True)
    t.start()

    # --- client connection (simulates the app receiving the paste) ---
    c = display.Display()
    croot = c.screen().root
    cwin = croot.create_window(0, 0, 1, 1, 0, c.screen().root_depth,
                               X.InputOutput, X.CopyFromParent)
    cCLIP = c.intern_atom("CLIPBOARD")
    cUTF8 = c.intern_atom("UTF8_STRING")
    cXAPROP = c.intern_atom("test_prop")

    cwin.convert_selection(cCLIP, cUTF8, cXAPROP, X.CurrentTime)
    c.flush()

    got = None
    for _ in range(2000):
        if c.pending_events():
            e = c.next_event()
            if e.type == X.SelectionNotify:
                prop = cwin.get_full_property(cXAPROP, cUTF8)
                # Xlib can return bytes or a polytext list
                val = prop.value
                if isinstance(val, bytes):
                    got = val.decode("utf-8")
                else:
                    got = bytes(val).decode("utf-8")
                break
        time.sleep(0.005)

    stop.set()

    ok = (got == TARGET_TEXT)
    print(f"clipboard roundtrip: {'OK' if ok else 'FAIL'}  got={got!r}")
    if not ok:
        sys.exit(1)

    # --- XTEST smoke test: press+release Control (harmless) ---
    kc_ctrl = d.keysym_to_keycode(XK.string_to_keysym("Control_L"))
    xtest.fake_input(d, X.KeyPress, kc_ctrl)
    xtest.fake_input(d, X.KeyRelease, kc_ctrl)
    d.flush()
    print("xtest fake_input: OK")

    # --- verify Ctrl+V keycode resolves (used by the daemon) ---
    kc_v = d.keysym_to_keycode(XK.string_to_keysym("v"))
    print(f"keysym v -> keycode {kc_v}, ctrl -> {kc_ctrl}")
    print("ALL OK")


if __name__ == "__main__":
    main()