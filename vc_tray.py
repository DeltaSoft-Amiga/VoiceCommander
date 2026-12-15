#!/usr/bin/env python3
"""Εικονίδιο tray για το VoiceCommander. Τρέχει με την Python του συστήματος
(python3-gi / GTK3) και επικοινωνεί με την υπηρεσία μέσω Unix socket.
Χρησιμοποιεί AppIndicator (KDE, GNOME με επέκταση, Ubuntu, Cinnamon, XFCE, MATE)
ή, αν δεν υπάρχει, το κλασικό Gtk.StatusIcon (XFCE, MATE, Cinnamon, LXDE)."""
import json
import socket
import sys
import threading
import warnings

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

SOCK = sys.argv[1]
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
        GLib.timeout_add(400, self.poll)

    def build_menu(self):
        m = Gtk.Menu()
        self.toggle_item = Gtk.MenuItem(label="▶ Έναρξη υπαγόρευσης")
        self.toggle_item.connect("activate", lambda *_: send_async("toggle"))
        m.append(self.toggle_item)
        m.append(Gtk.SeparatorMenuItem())
        group, self.lang_items = None, {}
        for code, label in (("auto", "Αυτόματα (Ελληνικά/English)"), ("el", "Ελληνικά"), ("en", "English")):
            it = Gtk.RadioMenuItem.new_with_label_from_widget(group, label)
            group = group or it
            it.connect("toggled", self.on_lang, code)
            self.lang_items[code] = it
            m.append(it)
        m.append(Gtk.SeparatorMenuItem())
        self.live_item = Gtk.CheckMenuItem(label="Ζωντανή γραφή (γράφει σε κάθε παύση)")
        self.live_item.connect("toggled", self.on_live)
        m.append(self.live_item)
        m.append(Gtk.SeparatorMenuItem())
        self.info_item = Gtk.MenuItem(label="…")
        self.info_item.set_sensitive(False)
        m.append(self.info_item)
        q = Gtk.MenuItem(label="Έξοδος")
        q.connect("activate", lambda *_: (send("quit"), Gtk.main_quit()))
        m.append(q)
        m.show_all()
        return m

    def on_lang(self, item, code):
        if item.get_active() and not self.updating:
            send_async("lang " + code)

    def on_live(self, item):
        if not self.updating:
            send_async("live " + ("on" if item.get_active() else "off"))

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
        key = (state, s["language"], s.get("model_info"), s.get("live"))
        if key != self.shown:
            self.shown = key
            self.updating = True
            self.lang_items[s["language"]].set_active(True)
            self.live_item.set_active(bool(s.get("live")))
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
