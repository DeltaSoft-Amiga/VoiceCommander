#!/usr/bin/env python3
"""Εικονίδιο tray για το VoiceCommander. Τρέχει με την Python του συστήματος
(python3-gi / GTK3) και επικοινωνεί με την υπηρεσία μέσω Unix socket.
Χρησιμοποιεί AppIndicator (KDE, GNOME με επέκταση, Ubuntu, Cinnamon, XFCE, MATE)
ή, αν δεν υπάρχει, το κλασικό Gtk.StatusIcon (XFCE, MATE, Cinnamon, LXDE)."""
import json
import os
import socket
import subprocess
import sys
import threading
import warnings

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vc_languages as L  # noqa: E402

SOCK = sys.argv[1]
SHORTCUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vc_shortcut.sh")
ICONS = {"idle": "audio-input-microphone", "recording": "media-record",
         "processing": "emblem-synchronizing", "loading": "emblem-downloads", "error": "dialog-error"}
LABELS = {"idle": "σε αναμονή", "recording": "ηχογράφηση…", "processing": "επεξεργασία…",
          "loading": "φόρτωση μοντέλου…", "error": "σφάλμα μοντέλου"}


def send(cmd):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(3)
        s.connect(SOCK)
        s.sendall(cmd.encode())
        r = s.recv(4096).decode().strip()
        s.close()
        return r
    except OSError:
        return None


def send_async(cmd):
    threading.Thread(target=send, args=(cmd,), daemon=True).start()


class Tray:
    def __init__(self):
        self.misses = 0
        self.shown = None
        self.updating = False
        self.menu = self.build_menu()
        self.indicator = self.icon = None
        AI = None
        for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
            try:
                gi.require_version(ns, "0.1")
                AI = __import__("gi.repository." + ns, fromlist=[ns])
                break
            except (ValueError, ImportError):
                continue
        if AI:
            self.indicator = AI.Indicator.new("voicecommander", ICONS["idle"],
                                              AI.IndicatorCategory.APPLICATION_STATUS)
            self.indicator.set_status(AI.IndicatorStatus.ACTIVE)
            self.indicator.set_menu(self.menu)
            self.indicator.set_title("VoiceCommander")
            self.indicator.set_secondary_activate_target(self.toggle_item)  # μεσαίο κλικ
        else:
            warnings.filterwarnings("ignore", category=DeprecationWarning)
            self.icon = Gtk.StatusIcon.new_from_icon_name(ICONS["idle"])
            self.icon.set_title("VoiceCommander")
            self.icon.connect("activate", lambda *_: send_async("toggle"))
            self.icon.connect("popup-menu", lambda i, b, t: self.menu.popup(
                None, None, Gtk.StatusIcon.position_menu, i, b, t))
        self.shortcut_label()
        GLib.timeout_add(400, self.poll)

    def build_menu(self):
        m = Gtk.Menu()
        self.toggle_item = Gtk.MenuItem(label="▶ Έναρξη υπαγόρευσης")
        self.toggle_item.connect("activate", lambda *_: send_async("toggle"))
        m.append(self.toggle_item)
        m.append(Gtk.SeparatorMenuItem())
        self.lang_items, self.lang_key = {}, None
        self.lang_sep = Gtk.SeparatorMenuItem()  # οι γλώσσες μπαίνουν πριν από αυτό (set_langs)
        m.append(self.lang_sep)
        self.live_item = Gtk.CheckMenuItem(label="Ζωντανή γραφή (γράφει σε κάθε παύση)")
        self.live_item.connect("toggled", self.on_live)
        m.append(self.live_item)
        m.append(Gtk.SeparatorMenuItem())
        rn = Gtk.MenuItem(label="🔊 Διάβασε την έξοδο της επόμενης εντολής")
        rn.connect("activate", lambda *_: send_async("read next"))
        m.append(rn)
        self.read_item = Gtk.CheckMenuItem(label="Ανάγνωση εξόδου κάθε εντολής")
        self.read_item.connect("toggled", self.on_read)
        m.append(self.read_item)
        self.hush_item = Gtk.MenuItem(label="🔇 Σταμάτα την ανάγνωση")
        self.hush_item.connect("activate", lambda *_: send_async("hush"))
        self.hush_item.set_sensitive(False)
        m.append(self.hush_item)
        m.append(Gtk.SeparatorMenuItem())
        self.key_item = Gtk.MenuItem(label="⌨ Πλήκτρο συντόμευσης…")
        self.key_item.connect("activate", self.on_shortcut)
        m.append(self.key_item)
        self.info_item = Gtk.MenuItem(label="…")
        self.info_item.set_sensitive(False)
        m.append(self.info_item)
        q = Gtk.MenuItem(label="Έξοδος")
        q.connect("activate", lambda *_: (send("quit"), Gtk.main_quit()))
        m.append(q)
        m.show_all()
        return m

    def set_langs(self, langs: list, current: str):
        """Επιλογές γλώσσας: «Αυτόματα» + οι ρυθμισμένες (+ η τρέχουσα, αν είναι εκτός λίστας)."""
        codes = ["auto"] + list(langs) + ([current] if current not in langs and current != "auto" else [])
        if codes == self.lang_key:
            return
        self.lang_key = codes
        for it in self.lang_items.values():
            self.menu.remove(it)
        self.lang_items = {}
        pos = self.menu.get_children().index(self.lang_sep)
        group = None
        for code in codes:
            if code == "auto":
                label = "Αυτόματα (" + ("/".join(L.name(c) for c in langs) if langs else "όλες οι γλώσσες") + ")"
            else:
                label = L.name(code) + ("" if code in L.LANGS else f" ({code})")
            it = Gtk.RadioMenuItem.new_with_label_from_widget(group, label)
            group = group or it
            it.connect("toggled", self.on_lang, code)
            it.show()
            self.lang_items[code] = it
            self.menu.insert(it, pos)
            pos += 1

    def on_lang(self, item, code):
        if item.get_active() and not self.updating:
            send_async("lang " + code)

    def on_live(self, item):
        if not self.updating:
            send_async("live " + ("on" if item.get_active() else "off"))

    def shortcut_label(self):
        try:
            key = subprocess.run(["bash", SHORTCUT, "show"], capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            key = ""
        self.key_item.set_label(f"⌨ Πλήκτρο συντόμευσης: {key or '—'} (αλλαγή…)")

    def on_shortcut(self, *_):
        def run():
            subprocess.run(["bash", SHORTCUT, "choose"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            GLib.idle_add(self.shortcut_label)
        threading.Thread(target=run, daemon=True).start()

    def on_read(self, item):
        if not self.updating:
            send_async("read " + ("on" if item.get_active() else "off"))

    def poll(self):
        r = send("status-json")
        if r is None:
            self.misses += 1
            if self.misses >= 5:  # η υπηρεσία τερματίστηκε
                Gtk.main_quit()
                return False
            return True
        self.misses = 0
        try:
            s = json.loads(r)
        except ValueError:
            return True
        state = s["state"]
        if state == "idle" and s["model"] in ("loading", "error"):
            state = s["model"]
        langs = s.get("languages", L.DEFAULT_LANGS)
        key = (state, s["language"], tuple(langs), s.get("model_info"), s.get("live"), s.get("read_output"),
               s.get("speaking"))
        if key != self.shown:
            self.shown = key
            self.updating = True
            self.set_langs(langs, s["language"])
            self.lang_items[s["language"]].set_active(True)
            self.live_item.set_active(bool(s.get("live")))
            self.read_item.set_active(bool(s.get("read_output")))
            self.hush_item.set_sensitive(bool(s.get("speaking")))
            self.updating = False
            self.toggle_item.set_label("■ Τέλος υπαγόρευσης" if state == "recording" else "▶ Έναρξη υπαγόρευσης")
            self.info_item.set_label(f"Μοντέλο: {s.get('model_info') or LABELS[state]}")
            tip = f"VoiceCommander — {LABELS[state]} [{s['language']}]"
            if self.indicator:
                self.indicator.set_icon_full(ICONS[state], tip)
            else:
                self.icon.set_from_icon_name(ICONS[state])
                self.icon.set_tooltip_text(tip)
        return True


if __name__ == "__main__":
    import signal
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    Tray()
    Gtk.main()
