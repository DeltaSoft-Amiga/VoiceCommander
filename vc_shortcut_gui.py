#!/usr/bin/env python3
"""VoiceCommander — παράθυρο ρύθμισης του πλήκτρου συντόμευσης (GTK 3).

Πατάτε το πλήκτρο ή τον συνδυασμό που θέλετε και το παράθυρο τον ορίζει στην επιφάνεια εργασίας
μέσω του vc_shortcut.sh. Με --ask δεν ορίζει τίποτα: τυπώνει τον συνδυασμό (για τον installer)
και επιστρέφει 1 αν ο χρήστης ακυρώσει."""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vc_shortcut.sh")
TITLE = "VoiceCommander — Πλήκτρο συντόμευσης"
PRESETS = [("F9", "F9"), ("F8", "F8"), ("Pause", "Pause"), ("ScrollLock", "Scroll Lock"),
           ("Ctrl+Alt+V", "Ctrl+Alt+V")]
# όνομα keyval του GDK → όνομα που καταλαβαίνει το vc_shortcut.sh
KEYNAMES = {"space": "Space", "Scroll_Lock": "ScrollLock", "Prior": "PageUp", "Page_Up": "PageUp",
            "Next": "PageDown", "Page_Down": "PageDown", "Break": "Pause", "KP_Insert": "Insert"}
MODIFIER_KEYS = {"Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R", "Super_L",
                 "Super_R", "Meta_L", "Meta_R", "Hyper_L", "Hyper_R", "ISO_Level3_Shift",
                 "ISO_Next_Group", "ISO_Prev_Group", "Caps_Lock", "Num_Lock"}


def script(*args):
    try:
        p = subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True, timeout=60)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def mods_of(state):
    m = []
    if state & Gdk.ModifierType.CONTROL_MASK:
        m.append("Ctrl")
    if state & Gdk.ModifierType.MOD1_MASK:
        m.append("Alt")
    if state & Gdk.ModifierType.SHIFT_MASK:
        m.append("Shift")
    if state & (Gdk.ModifierType.SUPER_MASK | Gdk.ModifierType.MOD4_MASK):
        m.append("Super")
    return m


class Window(Gtk.Window):
    def __init__(self, ask):
        super().__init__(title=TITLE)
        self.ask = ask
        self.result = None
        self.capturing = False
        self.grab = None
        self.set_default_size(480, -1)
        self.set_border_width(16)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_icon_name("input-keyboard")
        self.connect("key-press-event", self.on_key)
        self.connect("destroy", lambda *_: Gtk.main_quit())

        _, cur = script("show")
        self.current = cur if cur and cur != "—" else ""
        self.key = self.current or "F9"

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add(box)
        intro = Gtk.Label(xalign=0)
        intro.set_line_wrap(True)
        intro.set_markup("Με ποιο πλήκτρο θα <b>ξεκινά και θα σταματά</b> η υπαγόρευση;\n"
                         f"Τώρα: <b>{GLib.markup_escape_text(self.current or 'καμία συντόμευση')}</b>")
        box.pack_start(intro, False, False, 0)

        self.capture_btn = Gtk.Button()
        self.capture_lbl = Gtk.Label()
        self.capture_btn.add(self.capture_lbl)
        self.capture_btn.set_size_request(-1, 72)
        self.capture_btn.connect("clicked", lambda *_: self.start_capture())
        box.pack_start(self.capture_btn, False, False, 0)

        box.pack_start(Gtk.Label(label="ή διαλέξτε γρήγορα:", xalign=0), False, False, 0)
        flow = Gtk.Box(spacing=6, homogeneous=True)
        for key, label in PRESETS:
            b = Gtk.Button(label=label + (" ★" if key == "F9" else ""))
            b.set_tooltip_text("Προτείνεται: ένα πλήκτρο, εύκολο να το βρίσκετε" if key == "F9" else None)
            b.connect("clicked", lambda _b, k=key: self.choose(k))
            flow.pack_start(b, True, True, 0)
        box.pack_start(flow, False, False, 0)

        self.msg = Gtk.Label(xalign=0)
        self.msg.set_line_wrap(True)
        self.msg.set_selectable(True)
        box.pack_start(self.msg, False, False, 0)

        hint = Gtk.Label(xalign=0)
        hint.set_line_wrap(True)
        hint.set_markup("<small>Ένα πλήκτρο μόνο του (π.χ. F9) δεν θα φτάνει πια στις εφαρμογές "
                        "(π.χ. στο mc ή στο htop). Γράμματα και αριθμοί θέλουν Ctrl, Alt ή Super.</small>")
        box.pack_start(hint, False, False, 0)

        btns = Gtk.Box(spacing=6)
        if not ask and self.current:
            rm = Gtk.Button(label="Χωρίς συντόμευση")
            rm.connect("clicked", lambda *_: self.remove())
            btns.pack_start(rm, False, False, 0)
        close = Gtk.Button(label="Άκυρο" if ask else "Κλείσιμο")
        close.connect("clicked", lambda *_: self.destroy())
        btns.pack_end(close, False, False, 0)
        self.ok = Gtk.Button(label="Επιλογή" if ask else "Εφαρμογή")
        self.ok.get_style_context().add_class("suggested-action")
        self.ok.connect("clicked", lambda *_: self.apply())
        btns.pack_end(self.ok, False, False, 0)
        box.pack_end(btns, False, False, 0)

        self.show_key()
        self.show_all()
        self.ok.grab_focus()

    # ---------------------------------------------------------------- εμφάνιση
    def show_key(self, live=None):
        if self.capturing:
            text = live or "…"
            self.capture_lbl.set_markup(f"<big><b>{GLib.markup_escape_text(text)}</b></big>\n"
                                        "<small>Πατήστε τώρα το πλήκτρο ή τον συνδυασμό · Esc = άκυρο</small>")
        else:
            self.capture_lbl.set_markup(f"<big><b>{GLib.markup_escape_text(self.key)}</b></big>\n"
                                        "<small>Κάντε κλικ εδώ και πατήστε το πλήκτρο που θέλετε</small>")
        self.capture_lbl.set_justify(Gtk.Justification.CENTER)

    def say(self, text, error=False):
        esc = GLib.markup_escape_text(text)
        self.msg.set_markup(f"<span foreground='#c01c28'>{esc}</span>" if error else esc)

    # ---------------------------------------------------------------- σύλληψη πλήκτρου
    def start_capture(self):
        self.capturing = True
        self.say("")
        self.show_key()
        # Ενεργή κατάληψη του πληκτρολογίου: έτσι φτάνει εδώ ακόμη και πλήκτρο που ήδη χρησιμοποιεί
        # η επιφάνεια εργασίας (π.χ. η τωρινή συντόμευση). Σε Wayland μπορεί να μην επιτραπεί.
        seat = Gdk.Display.get_default().get_default_seat()
        win = self.get_window()
        if seat and win and seat.grab(win, Gdk.SeatCapabilities.KEYBOARD, False, None, None,
                                      None, None) == Gdk.GrabStatus.SUCCESS:
            self.grab = seat

    def stop_capture(self):
        self.capturing = False
        if self.grab:
            self.grab.ungrab()
            self.grab = None
        self.show_key()

    def on_key(self, _w, ev):
        if not self.capturing:
            return False
        # Το πλήκτρο στη βασική (λατινική) διάταξη, ώστε με ελληνικά το «α» να γίνει A.
        km = Gdk.Keymap.get_for_display(Gdk.Display.get_default())
        ok, keyval, *_ = km.translate_keyboard_state(ev.hardware_keycode, 0, 0)
        name = Gdk.keyval_name(keyval if ok else ev.keyval) or ""
        mods = mods_of(ev.state)
        if name in MODIFIER_KEYS:
            self.show_key("+".join(mods + ["…"]))
            return True
        if name == "Escape" and not mods:
            self.stop_capture()
            return True
        name = KEYNAMES.get(name, name)
        if len(name) == 1:
            name = name.upper()
        self.stop_capture()
        self.choose("+".join(mods + [name]))
        return True

    # ---------------------------------------------------------------- ενέργειες
    def choose(self, spec):
        rc, out = script("check", spec)
        if rc == 0:
            self.key = out.splitlines()[-1]
            self.say("")
        elif rc == 2:
            self.say(f"Το «{spec}» θα έπιανε απλή πληκτρολόγηση. Προσθέστε Ctrl, Alt ή Super, "
                     "ή διαλέξτε πλήκτρο F1–F24 / Pause.", True)
        else:
            self.say(f"Το «{spec}» δεν υποστηρίζεται. Δοκιμάστε F1–F24, Pause, Scroll Lock, Insert ή "
                     "συνδυασμό με Ctrl/Alt/Super και γράμμα ή αριθμό.", True)
        self.show_key()

    def apply(self):
        if self.ask:
            self.result = self.key
            self.destroy()
            return
        self.ok.set_sensitive(False)
        rc, out = script("set", self.key)
        self.ok.set_sensitive(True)
        manual = [ln[len("MANUAL: "):] for ln in out.splitlines() if ln.startswith("MANUAL: ")]
        if rc == 0:
            text = f"✔ Η υπαγόρευση ξεκινά/σταματά πλέον με {self.key}."
            if "RELOGIN" in out:
                text += "\nΣτο KDE ενεργοποιείται μετά από αποσύνδεση/σύνδεση."
            self.current = self.key
            self.say(text)
        elif manual:
            self.say("Η επιφάνεια εργασίας δεν επιτρέπει αυτόματη ρύθμιση. Ορίστε την από τις "
                     "ρυθμίσεις πληκτρολογίου:\n" + "\n".join(manual), True)
        else:
            self.say(out or "Η ρύθμιση απέτυχε.", True)

    def remove(self):
        rc, out = script("remove")
        if rc == 0:
            self.current = ""
            self.say("Η συντόμευση αφαιρέθηκε. Η υπαγόρευση ξεκινά από το εικονίδιο ή με "
                     "«voicecommander toggle».")
        else:
            self.say(out or "Η αφαίρεση απέτυχε.", True)


def main():
    ask = "--ask" in sys.argv[1:]
    w = Window(ask)
    Gtk.main()
    if ask:
        if not w.result:
            return 1
        print(w.result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
