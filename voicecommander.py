#!/usr/bin/env python3
"""VoiceCommander - υπαγόρευση (Ελληνικά, English και άλλες γλώσσες) σε οποιαδήποτε εφαρμογή Linux.

Χρήση:
    voicecommander daemon        εκκίνηση υπηρεσίας
    voicecommander toggle        έναρξη/τέλος υπαγόρευσης (για πλήκτρο συντόμευσης)
    voicecommander start|stop    ρητή έναρξη / τέλος
    voicecommander cancel        ακύρωση τρέχουσας ηχογράφησης
    voicecommander lang auto|el|en|de|…   γλώσσα υπαγόρευσης (auto = αυτόματα, από τις παρακάτω)
    voicecommander languages el,en,de    γλώσσες της αυτόματης αναγνώρισης («languages» τις δείχνει,
                                         «languages all» δείχνει όλες τις διαθέσιμες)
    voicecommander live on|off|toggle   ζωντανή γραφή (γράφει σε κάθε παύση ενώ μιλάτε)
    voicecommander read next     διάβασε φωναχτά την έξοδο της επόμενης εντολής στο τερματικό
    voicecommander read on|off|toggle   ανάγνωση της εξόδου κάθε εντολής (προεπιλογή: off)
    voicecommander say [κείμενο] εκφώνηση κειμένου ή της εισόδου (π.χ. ls | voicecommander say)
    voicecommander hush          σταματά την ανάγνωση
    voicecommander get-voices    λήψη φυσικών φωνών piper για τις γλώσσες σας
    voicecommander shortcut      δείχνει το πλήκτρο συντόμευσης
    voicecommander shortcut F9   αλλάζει το πλήκτρο (π.χ. F9, Pause, Ctrl+Alt+V, Super+Z)
    voicecommander shortcut choose      παράθυρο επιλογής πλήκτρου
    voicecommander status | quit
    voicecommander doctor        διάγνωση συστήματος
    voicecommander version       έκδοση
"""
from __future__ import annotations

import fcntl
import glob
import importlib.util
import json
import math
import os
import platform
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import tempfile
import time
import urllib.parse
import urllib.request
import wave

import vc_languages as L

APP = "voicecommander"
HERE = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(HERE, "VERSION"), encoding="utf-8") as _f:
        __version__ = _f.read().strip()
except OSError:
    __version__ = "dev"
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/{APP}-{os.getuid()}"
SOCK_PATH = os.path.join(RUNTIME_DIR, f"{APP}.sock")
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), APP)
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), APP)
VOICES_DIR = os.path.join(CACHE_DIR, "voices")
READ_NEXT = os.path.join(RUNTIME_DIR, f"{APP}.read-next")      # τα ελέγχει το vc_shell.sh
READ_ALWAYS = os.path.join(RUNTIME_DIR, f"{APP}.read-always")
LOG_PATH = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")), APP, "daemon.log")

DEFAULT_CONFIG = {
    "language": "auto",          # auto (μία από τις «languages») | el | en | de | …
    "languages": ["el", "en"],   # γλώσσες της αυτόματης αναγνώρισης ([] = όλες του Whisper)
    "model": "auto",             # auto | tiny | base | small | medium | large-v3 | large-v3-turbo
    "device": "auto",            # auto | cuda | cpu
    "cpu_threads": 0,            # 0 = αυτόματα
    "audio_backend": "auto",     # auto | pw-record | parecord | arecord | ffmpeg
    "typing_method": "auto",     # auto | xdotool | paste | wtype | clipboard
    "type_delay_ms": 4,
    "strip_period_in_terminal": True,
    "trailing_space": True,
    "notifications": True,
    "sounds": True,
    "tray": True,
    "max_seconds": 300,
    "live": True,                # ζωντανή γραφή: γράφει κάθε φράση μόλις κάνετε παύση
    "live_pause_ms": 600,        # πόση παύση κλείνει μια φράση
    "live_max_chunk_s": 15,      # μέγιστη φράση χωρίς παύση
    "live_max_seconds": 1800,
    "read_output": False,        # ανάγνωση της εξόδου ΚΑΘΕ εντολής (αλλιώς μόνο όταν ζητηθεί)
    "read_next_timeout_s": 120,  # πόσο ισχύει το «διάβασε την έξοδο» αν δεν εκτελεστεί εντολή
    "read_max_chars": 1500,      # μέγιστο μήκος που διαβάζεται
    "tts_engine": "auto",        # auto | piper | espeak-ng | spd-say
    # "tts_voice_<γλώσσα>": μοντέλο piper (.onnx), π.χ. "tts_voice_de"· αλλιώς αυτόματα από ~/.cache/voicecommander/voices
    "tts_voice_el": "",
    "tts_voice_en": "",
    "tts_rate": 1.0,             # ταχύτητα ομιλίας (0.5–2.0)
}

# Συνηθισμένες «φανταστικές» φράσεις του Whisper σε θόρυβο/σιωπή (όλων των γλωσσών).
HALLUCINATIONS = L.hallucinations()

TERMINAL_CLASSES = (
    "terminal", "konsole", "xterm", "urxvt", "rxvt", "alacritty", "kitty", "tilix",
    "terminator", "guake", "yakuake", "tilda", "wezterm", "foot", "st-256color", "sakura",
    "qterminal", "lxterminal", "mate-terminal", "ptyxis", "ghostty", "warp", "cool-retro-term",
)

# Φωνητικές εντολές (σε όλες τις γλώσσες του vc_languages): όταν ολόκληρη η φράση ταιριάζει, εκτελείται ενέργεια.
VOICE_COMMANDS = {"tab": "tab", **L.voice_commands()}

# «… διάβασε την έξοδο» στο ΤΕΛΟΣ μιας υπαγόρευσης στο τερματικό: αφαιρείται και ενεργοποιεί την ανάγνωση.
READ_SUFFIXES = L.read_suffixes()

PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"


def log(*a):
    print(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a), flush=True)


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except FileNotFoundError:
        save_config(cfg)
    except Exception as e:  # noqa: BLE001
        log("config error:", e)
    return cfg


def save_config(cfg: dict):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def is_wayland() -> bool:
    return os.environ.get("XDG_SESSION_TYPE") == "wayland" or (
        bool(os.environ.get("WAYLAND_DISPLAY")) and not os.environ.get("DISPLAY"))


def desktop() -> str:
    return (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("DESKTOP_SESSION") or "").lower()


def run(cmd, inp: str | None = None, timeout=10) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, input=inp, text=True, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


# =========================================================================== Hardware
def mem_total_mb() -> int:
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    return int(line.split()[1]) // 1024
    except OSError:
        pass
    return 4096


def nvidia_vram_mb() -> int | None:
    if not shutil.which("nvidia-smi"):
        return None
    r = run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], timeout=5)
    try:
        return int(r.stdout.split()[0])
    except (ValueError, IndexError):
        return None


def nvidia_driver() -> str:
    try:
        with open("/proc/driver/nvidia/version") as f:
            return f.readline().strip()
    except OSError:
        return ""


def cpu_model_for_hw() -> str:
    cores, ram = os.cpu_count() or 2, mem_total_mb()
    if ram < 3000 or cores < 2:
        return "base"
    if cores >= 16 and ram >= 16000:
        return "medium"
    return "small"


def ensure_cuda_libs_and_reexec():
    """Το ctranslate2 χρειάζεται cuBLAS/cuDNN στο LD_LIBRARY_PATH πριν ξεκινήσει η
    διεργασία· αν υπάρχουν ως πακέτα pip (nvidia-*), κάνουμε re-exec."""
    if os.environ.get("VC_REEXEC") == "1":
        return
    dirs = []
    for p in sys.path:
        dirs += glob.glob(os.path.join(p, "nvidia", "*", "lib"))
    dirs = sorted(set(d for d in dirs if os.path.isdir(d)))
    if not dirs:
        return
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = ":".join(dirs + [env.get("LD_LIBRARY_PATH", "")]).rstrip(":")
    env["VC_REEXEC"] = "1"
    os.execve(sys.executable, [sys.executable] + sys.argv, env)


def plan_candidates(cfg) -> list[tuple[str, str, str]]:
    """Λίστα (μοντέλο, συσκευή, compute_type) κατά σειρά προτίμησης."""
    import ctranslate2
    cands = []
    if cfg["device"] in ("auto", "cuda"):
        try:
            ngpu = ctranslate2.get_cuda_device_count()
        except Exception:  # noqa: BLE001
            ngpu = 0
        if ngpu > 0:
            vram = nvidia_vram_mb() or 8000
            sup = ctranslate2.get_supported_compute_types("cuda")
            if cfg["model"] != "auto":
                m = cfg["model"]
            elif vram >= 2000:
                m = "large-v3-turbo"
            else:
                m = "small"
            order = (["float16", "int8_float16", "int8_float32", "float32"] if vram >= 3500
                     else ["int8_float16", "int8_float32", "int8", "float16", "float32"])
            ct = next((c for c in order if c in sup), None)
            if ct:
                cands.append((m, "cuda", ct))
    sup = ctranslate2.get_supported_compute_types("cpu")
    m = cfg["model"] if cfg["model"] != "auto" else cpu_model_for_hw()
    cands.append((m, "cpu", "int8" if "int8" in sup else "float32"))
    return cands


def cuda_probe(model: str, ct: str) -> bool:
    """Δοκιμή CUDA σε ξεχωριστή διεργασία (λείπουσες βιβλιοθήκες cuDNN μπορεί να
    προκαλέσουν abort αντί για exception). Το αποτέλεσμα αποθηκεύεται."""
    import ctranslate2
    key = f"{model}|{ct}|{ctranslate2.__version__}|{nvidia_driver()}"
    path = os.path.join(CACHE_DIR, "cuda_probe.json")
    try:
        with open(path) as f:
            cache = json.load(f)
    except (OSError, ValueError):
        cache = {}
    if key in cache:
        return cache[key]
    log("Έλεγχος CUDA (μία φορά)…")
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_probe", model, ct],
                       capture_output=True, text=True, timeout=3600)
    ok = r.returncode == 0 and "PROBE_OK" in r.stdout
    if not ok:
        log("CUDA probe απέτυχε:", (r.stderr or r.stdout)[-500:])
    cache[key] = ok
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(path, "w") as f:
        json.dump(cache, f)
    return ok


def probe_main(model: str, ct: str):
    import numpy as np
    from faster_whisper import WhisperModel
    m = WhisperModel(model, device="cuda", compute_type=ct)
    segs, _ = m.transcribe(np.zeros(16000, dtype=np.float32), language="en", vad_filter=False)
    list(segs)
    print("PROBE_OK", flush=True)


# =========================================================================== Recorder
class Recorder:
    RATE = 16000
    BACKENDS = {
        "pw-record": ["pw-record", "--raw", "--rate", "16000", "--channels", "1", "--format", "s16", "-"],
        "parecord": ["parecord", "--raw", "--format=s16le", "--rate=16000", "--channels=1"],
        "arecord": ["arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1", "-t", "raw"],
        "ffmpeg": ["ffmpeg", "-loglevel", "quiet", "-f", "pulse", "-i", "default",
                   "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
    }

    def __init__(self, cfg):
        self.cfg = cfg
        self.proc: subprocess.Popen | None = None
        self.buf = bytearray()
        self.thread: threading.Thread | None = None
        self.working: str | None = None
        self.lock = threading.Lock()
        self.base = 0  # δείγματα που έχουν απορριφθεί από την αρχή του buf

    def candidates(self) -> list[str]:
        if self.cfg["audio_backend"] != "auto":
            return [self.cfg["audio_backend"]]
        order = [self.working] if self.working else []
        order += [b for b in self.BACKENDS if b not in order]
        return [b for b in order if shutil.which(self.BACKENDS[b][0])]

    def start(self):
        with self.lock:
            self.buf = bytearray()
            self.base = 0
        errors = []
        for name in self.candidates():
            p = subprocess.Popen(self.BACKENDS[name], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            time.sleep(0.15)
            if p.poll() is None:
                self.proc, self.working = p, name
                self.thread = threading.Thread(target=self._reader, daemon=True)
                self.thread.start()
                return name
            errors.append(name)
        raise RuntimeError("Δεν βρέθηκε λειτουργικό πρόγραμμα ηχογράφησης "
                           f"(δοκιμάστηκαν: {', '.join(errors) or 'κανένα'}). Εγκαταστήστε alsa-utils ή pipewire.")

    def _reader(self):
        assert self.proc and self.proc.stdout
        while True:
            chunk = self.proc.stdout.read(3200)
            if not chunk:
                break
            with self.lock:
                self.buf.extend(chunk)

    def total(self) -> int:
        """Συνολικά δείγματα από την έναρξη (απόλυτος δείκτης)."""
        with self.lock:
            return self.base + len(self.buf) // 2

    def audio(self, start: int | None = None, end: int | None = None):
        import numpy as np
        with self.lock:
            n = len(self.buf) // 2
            a = 0 if start is None else min(max(start - self.base, 0), n)
            b = n if end is None else min(max(end - self.base, a), n)
            data = bytes(self.buf[a * 2: b * 2])
        return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0

    def discard(self, upto: int):
        """Απορρίπτει τον ήχο πριν από το δείγμα upto (για μεγάλες ζωντανές συνεδρίες)."""
        with self.lock:
            k = min(max(upto - self.base, 0), len(self.buf) // 2)
            if k:
                del self.buf[: k * 2]
                self.base += k

    def stop(self):
        if self.proc:
            self.proc.terminate()
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            if self.thread:
                self.thread.join(2)
        self.proc = None
        return self.audio()


# =========================================================================== Transcriber
class Transcriber:
    def __init__(self, cfg):
        self.cfg = cfg
        self.model = None
        self.ready = threading.Event()
        self.error: str | None = None
        self.info = ""

    def load(self):
        try:
            from faster_whisper import WhisperModel
            threads = self.cfg["cpu_threads"] or max(1, (os.cpu_count() or 2) // 2)
            for name, device, ct in plan_candidates(self.cfg):
                if device == "cuda" and not cuda_probe(name, ct):
                    continue
                log(f"Φόρτωση μοντέλου {name} σε {device} ({ct})…")
                try:
                    self.model = WhisperModel(name, device=device, compute_type=ct, cpu_threads=threads)
                    self.info = f"{name}/{device}/{ct}"
                    log("Μοντέλο έτοιμο:", self.info)
                    return
                except Exception as e:  # noqa: BLE001
                    log(f"Αποτυχία {name}/{device}:", e)
                    self.error = str(e)
        except Exception as e:  # noqa: BLE001
            self.error = str(e)
            log("Σφάλμα φόρτωσης μοντέλου:", e)
        finally:
            self.ready.set()

    def transcribe(self, audio, language: str, context="", prev: str | None = None,
                   allowed: list[str] | None = None) -> tuple[str, str]:
        """language: κωδικός ή «auto» (ανίχνευση μόνο ανάμεσα στις allowed· [] = όλες).
        context: κείμενο ή dict {γλώσσα: κείμενο}· χρησιμοποιείται το συμφραζόμενο της γλώσσας που βρέθηκε."""
        self.ready.wait()
        if self.model is None:
            raise RuntimeError(self.error or "το μοντέλο δεν φορτώθηκε")
        allowed = list(allowed or [])
        lang = language if L.valid(language) else (allowed[0] if len(allowed) == 1 else None)
        if lang is None:
            try:  # ανίχνευση περιορισμένη στις γλώσσες του χρήστη
                _, _, probs = self.model.detect_language(audio)
                p = dict(probs)
                lang = L.pick_language(p, allowed, prev)
                top = sorted(allowed or p, key=lambda c: -p.get(c, 0.0))[:4]
                log("γλώσσα: " + " ".join(f"{c}={p.get(c, 0.0):.2f}" for c in top) + f" → {lang}")
            except Exception:  # noqa: BLE001
                lang = None
        prompt = L.prompt(lang)
        if isinstance(context, dict):
            context = context.get(lang, "")
        if context:  # το προηγούμενο κείμενο της ίδιας υπαγόρευσης, για συνέχεια
            prompt = (prompt + " " + context[-200:]).strip()
        segments, info = self.model.transcribe(
            audio, language=lang, beam_size=5, vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
            initial_prompt=prompt or None, condition_on_previous_text=False,
        )
        text = " ".join(s.text.strip() for s in segments).strip()
        return text, (lang or info.language)


# =========================================================================== uinput keyboard
class UInputKeyboard:
    """Εικονικό πληκτρολόγιο μέσω /dev/uinput (καθαρή Python, χωρίς ydotool).
    Δουλεύει σε X11 και σε κάθε Wayland compositor (GNOME, KDE, wlroots…)."""
    EV_SYN, EV_KEY, SYN_REPORT = 0, 1, 0
    UI_SET_EVBIT, UI_SET_KEYBIT = 0x40045564, 0x40045565
    UI_DEV_CREATE, UI_DEV_DESTROY = 0x5501, 0x5502
    KEYS = {"ctrl": 29, "shift": 42, "alt": 56, "v": 47, "insert": 110, "enter": 28, "tab": 15}

    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, self.UI_SET_EVBIT, self.EV_KEY)
        fcntl.ioctl(self.fd, self.UI_SET_EVBIT, self.EV_SYN)
        for k in range(1, 249):
            fcntl.ioctl(self.fd, self.UI_SET_KEYBIT, k)
        # struct uinput_user_dev (παλιό API, συμβατό με όλους τους πυρήνες)
        dev = struct.pack("=80sHHHHi", b"VoiceCommander virtual keyboard", 0x03, 0x1209, 0x5643, 1, 0)
        os.write(self.fd, dev + bytes(4 * 64 * 4))
        fcntl.ioctl(self.fd, self.UI_DEV_CREATE)
        time.sleep(0.6)  # χρόνος για να «δει» ο compositor τη νέα συσκευή

    @staticmethod
    def available() -> bool:
        return os.access("/dev/uinput", os.W_OK)

    def _ev(self, etype, code, value):
        t = time.time()
        os.write(self.fd, struct.pack("@llHHi", int(t), int((t % 1) * 1e6), etype, code, value))

    def combo(self, *names):
        codes = [self.KEYS[n] for n in names]
        for c in codes:
            self._ev(self.EV_KEY, c, 1)
            self._ev(self.EV_SYN, self.SYN_REPORT, 0)
            time.sleep(0.012)
        for c in reversed(codes):
            self._ev(self.EV_KEY, c, 0)
            self._ev(self.EV_SYN, self.SYN_REPORT, 0)
            time.sleep(0.012)

    def close(self):
        try:
            fcntl.ioctl(self.fd, self.UI_DEV_DESTROY)
            os.close(self.fd)
        except OSError:
            pass


# =========================================================================== Typing
class Typer:
    def __init__(self, cfg):
        self.cfg = cfg
        self._kbd: UInputKeyboard | None = None

    def kbd(self) -> UInputKeyboard | None:
        if self._kbd is None and UInputKeyboard.available():
            try:
                self._kbd = UInputKeyboard()
            except OSError as e:
                log("uinput:", e)
        return self._kbd

    def active_window_class(self) -> str:
        if is_wayland() or not shutil.which("xdotool"):
            return ""
        r = run(["xdotool", "getactivewindow", "getwindowclassname"], timeout=2)
        return r.stdout.strip().lower()

    @staticmethod
    def is_terminal(wclass: str) -> bool:
        return any(t in wclass for t in TERMINAL_CLASSES)

    def clipboard_tool(self) -> str | None:
        if is_wayland() and shutil.which("wl-copy"):
            return "wl"
        if os.environ.get("DISPLAY"):
            for t in ("xclip", "xsel"):
                if shutil.which(t):
                    return t
        return None

    def method(self) -> str:
        m = self.cfg["typing_method"]
        if m != "auto":
            return m
        if not is_wayland() and shutil.which("xdotool"):
            return "xdotool"
        if self.clipboard_tool() and (UInputKeyboard.available() or shutil.which("ydotool")
                                      or (shutil.which("wtype") and "gnome" not in desktop())):
            return "paste"
        if shutil.which("wtype") and "gnome" not in desktop():
            return "wtype"
        return "clipboard"

    # -- πλήκτρα
    def press(self, *names) -> bool:
        """Πατάει συνδυασμό (π.χ. 'shift','insert') με τον καλύτερο διαθέσιμο τρόπο."""
        if not is_wayland() and shutil.which("xdotool"):
            xmap = {"ctrl": "ctrl", "shift": "shift", "alt": "alt", "v": "v",
                    "insert": "Insert", "enter": "Return", "tab": "Tab"}
            return run(["xdotool", "key", "--clearmodifiers", "+".join(xmap[n] for n in names)]).returncode == 0
        k = self.kbd()
        if k:
            k.combo(*names)
            return True
        if shutil.which("wtype") and "gnome" not in desktop():
            wmap = {"insert": "Insert", "enter": "Return", "tab": "Tab", "v": "v"}
            mods = [n for n in names if n in ("ctrl", "shift", "alt")]
            keys = [n for n in names if n not in mods]
            cmd = ["wtype"]
            for mo in mods:
                cmd += ["-M", mo]
            for kk in keys:
                cmd += ["-k", wmap[kk]]
            for mo in reversed(mods):
                cmd += ["-m", mo]
            return run(cmd).returncode == 0
        if shutil.which("ydotool"):
            codes = [UInputKeyboard.KEYS[n] for n in names]
            seq = [f"{c}:1" for c in codes] + [f"{c}:0" for c in reversed(codes)]
            if run(["ydotool", "key"] + seq).returncode == 0:
                return True
            return run(["ydotool", "key", "+".join(names)]).returncode == 0
        return False

    def key(self, action: str):
        for _ in range({"newline": 1, "paragraph": 2, "tab": 1}[action]):
            self.press("tab" if action == "tab" else "enter")

    # -- κείμενο
    def type_text(self, text: str, target_class: str = ""):
        if not text:
            return
        m = self.method()
        log("Πληκτρολόγηση με", m)
        if m == "xdotool":
            run(["xdotool", "type", "--clearmodifiers", "--delay", str(self.cfg["type_delay_ms"]), "--", text],
                timeout=120)
        elif m == "wtype":
            run(["wtype", "--", text], timeout=120)
        elif m == "paste":
            self.paste(text, target_class)
        else:
            self._clip_set(text)
            notify("VoiceCommander", "Το κείμενο αντιγράφηκε — πατήστε Ctrl+V για επικόλληση.")

    def _clip_get(self) -> str | None:
        t = self.clipboard_tool()
        cmd = {"wl": ["wl-paste", "-n", "-t", "text/plain"], "xclip": ["xclip", "-o", "-selection", "clipboard"],
               "xsel": ["xsel", "-ob"]}.get(t or "")
        if not cmd:
            return None
        r = run(cmd, timeout=2)
        return r.stdout if r.returncode == 0 else None

    def _clip_set(self, text: str):
        t = self.clipboard_tool()
        if t == "wl":
            for extra in ([], ["--primary"]):
                subprocess.run(["wl-copy"] + extra, input=text, text=True, timeout=5)
        elif t == "xclip":
            for sel in ("clipboard", "primary"):
                subprocess.run(["xclip", "-selection", sel], input=text, text=True, timeout=5)
        elif t == "xsel":
            subprocess.run(["xsel", "-ib"], input=text, text=True, timeout=5)
            subprocess.run(["xsel", "-ip"], input=text, text=True, timeout=5)
        else:
            raise RuntimeError("Χρειάζεται wl-clipboard (Wayland) ή xclip/xsel (X11)")

    def paste(self, text: str, target_class: str = ""):
        old = self._clip_get()
        self._clip_set(text)
        time.sleep(0.1)
        if not is_wayland() and shutil.which("xdotool"):
            ok = self.press("ctrl", "shift", "v") if self.is_terminal(target_class) else self.press("ctrl", "v")
        else:
            # Το Shift+Insert επικολλά σχεδόν παντού (GUI & τερματικά) και δεν
            # εξαρτάται από τη διάταξη πληκτρολογίου (Ελληνικά/Αγγλικά).
            ok = self.press("shift", "insert")
        if not ok:
            notify("VoiceCommander", "Το κείμενο αντιγράφηκε — πατήστε Ctrl+V για επικόλληση.")
            return
        if old is not None:
            time.sleep(0.5)
            try:
                self._clip_set(old)
            except Exception:  # noqa: BLE001
                pass


# =========================================================================== Feedback
_feedback = {"notify": True, "sounds": True}


def notify(title: str, body: str = "", icon: str = "audio-input-microphone", ms: int = 2000):
    if not _feedback["notify"]:
        return
    try:
        if shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "-a", "VoiceCommander", "-i", icon, "-t", str(ms),
                              "-h", "string:x-canonical-private-synchronous:voicecommander",
                              "-h", "string:x-dunst-stack-tag:voicecommander", title, body],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("gdbus"):
            subprocess.Popen(["gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications",
                              "--object-path", "/org/freedesktop/Notifications",
                              "--method", "org.freedesktop.Notifications.Notify",
                              "VoiceCommander", "0", icon, title, body, "[]", "{}", str(ms)],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


SOUNDS = {"start": [(660, .07), (0, .03), (880, .09)], "stop": [(880, .07), (0, .03), (660, .09)],
          "error": [(300, .25)]}


def sound(name: str):
    if not _feedback["sounds"]:
        return
    path = os.path.join(CACHE_DIR, f"{name}.wav")
    try:
        if not os.path.exists(path):
            os.makedirs(CACHE_DIR, exist_ok=True)
            frames = bytearray()
            for freq, dur in SOUNDS[name]:
                n = int(22050 * dur)
                for i in range(n):
                    env = min(1.0, i / 300, (n - i) / 300)
                    v = int(9000 * env * math.sin(2 * math.pi * freq * i / 22050)) if freq else 0
                    frames += struct.pack("<h", v)
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(22050)
                w.writeframes(bytes(frames))
        for player in ("pw-play", "paplay", "aplay"):
            if shutil.which(player):
                args = [player, "-q", path] if player == "aplay" else [player, path]
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
    except OSError:
        pass


# =========================================================================== Ανάγνωση (TTS)
ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")
def clean_for_speech(raw: str) -> list[str]:
    """Αφαιρεί χρώματα/κωδικούς τερματικού, μπάρες προόδου, γραμμές-διακοσμητικά."""
    lines = []
    for line in ANSI_RE.sub("", raw).split("\n"):
        line = line.rstrip("\r").rsplit("\r", 1)[-1]           # μπάρες προόδου: μόνο η τελική μορφή
        line = "".join(c for c in line if c.isprintable())
        line = re.sub(r"[─-▟]+", " ", line)           # γραμμές πλαισίων
        line = re.sub(r"([^\w\s])\1{2,}", " ", line)            # ----, ====, ....
        line = re.sub(r"\s+", " ", line).strip()
        if any(c.isalnum() for c in line):
            lines.append(line)
    return lines


def output_speech(raw: str, rc: int | None, lang: str, limit: int) -> str:
    """Το κείμενο που θα ειπωθεί για την έξοδο μιας εντολής."""
    t = L.say_text(lang)
    lines = clean_for_speech(raw)
    parts, n = [], 0
    if rc not in (None, 0, 130) and lines:     # 130 = Ctrl+C
        parts.append(t["fail"].format(rc))
    for i, line in enumerate(lines):
        if n and n + len(line) > limit:
            parts.append(t["more"].format(len(lines) - i))
            break
        parts.append(line if line[-1] in ".!?;:…" else line + ".")
        n += len(line)
    if not lines and rc is not None:
        parts.append(t["done"] if rc in (0, 130) else t["fail"].format(rc))
    return "\n".join(parts)


class Speaker:
    """Εκφώνηση κειμένου: piper (φυσική φωνή) → espeak-ng → spd-say. Κάθε γραμμή διαβάζεται
    με τη φωνή της γλώσσας της (από τις ρυθμισμένες, με βάση το σύστημα γραφής της)."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.gen = 0
        self.proc: subprocess.Popen | None = None
        self.speaking = False
        self.lock = threading.Lock()
        self.voices: dict = {}
        self._espeak: bool | None = None

    # -- μηχανές
    def piper_model(self, lang: str) -> str | None:
        p = os.path.expanduser(self.cfg.get(f"tts_voice_{lang}") or "")
        if p:
            return p if os.path.exists(p) else None
        found = sorted(glob.glob(os.path.join(VOICES_DIR, f"{lang}_*.onnx")))
        return found[0] if found else None

    @staticmethod
    def piper_module() -> bool:
        return importlib.util.find_spec("piper") is not None

    @staticmethod
    def piper_bin() -> str | None:
        return shutil.which("piper") or next(
            (p for p in (os.path.expanduser("~/.local/bin/piper"),) if os.access(p, os.X_OK)), None)

    def espeak_ok(self) -> bool:
        if self._espeak is None:  # ένα χαλασμένο libespeak-ng (π.χ. στο /usr/local/lib) δίνει σφάλμα εδώ
            self._espeak = bool(shutil.which("espeak-ng")) and run(["espeak-ng", "--version"], timeout=5).returncode == 0
        return self._espeak

    def engine(self, lang: str) -> tuple[str, str | None] | None:
        want = self.cfg["tts_engine"]
        for e in ([want] if want != "auto" else ["piper", "espeak-ng", "spd-say"]):
            if e == "piper" and (self.piper_module() or self.piper_bin()):
                m = self.piper_model(lang)
                if m:
                    return "piper", m
            elif e == "espeak-ng" and self.espeak_ok():
                return "espeak-ng", None
            elif e == "spd-say" and shutil.which("spd-say"):
                return "spd-say", None
        return None

    def describe(self) -> str:
        out = []
        for lang in L.configured(self.cfg) or [L.main_lang(self.cfg)]:
            e = self.engine(lang)
            out.append(f"{lang}={e[0] + (':' + os.path.basename(e[1]) if e[1] else '') if e else '—'}")
        return " ".join(out)

    # -- σύνθεση
    def _piper_wav(self, model: str, text: str, out: str):
        rate = float(self.cfg["tts_rate"] or 1.0)
        if self.piper_module():
            from piper import PiperVoice
            v = self.voices.get(model) or PiperVoice.load(model)
            self.voices[model] = v
            with wave.open(out, "wb") as w:
                if hasattr(v, "synthesize_wav"):          # piper-tts ≥ 1.3
                    try:
                        from piper import SynthesisConfig
                        v.synthesize_wav(text, w, syn_config=SynthesisConfig(length_scale=1 / rate))
                    except ImportError:
                        v.synthesize_wav(text, w)
                else:                                     # piper-tts 1.2
                    v.synthesize(text, w, length_scale=1 / rate)
            return
        cmd = [self.piper_bin(), "-q", "-m", model, "-f", out]
        if rate != 1.0:
            cmd += ["--length_scale", f"{1 / rate:.2f}"]
        r = run(cmd, inp=text.replace("\n", " "), timeout=120)
        if r.returncode != 0:
            raise RuntimeError("piper: " + (r.stderr or "")[-300:])

    def _play(self, cmd, gen) -> None:
        with self.lock:
            if gen != self.gen:
                return
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.proc.wait()

    def _speak_chunk(self, lang: str, text: str, gen: int):
        e = self.engine(lang) or self.engine("en")
        if not e:
            raise RuntimeError("δεν βρέθηκε μηχανή ομιλίας (εκτελέστε: voicecommander get-voices)")
        rate = float(self.cfg["tts_rate"] or 1.0)
        if e[0] == "spd-say":
            r = str(max(-100, min(100, int((rate - 1) * 100))))
            return self._play(["spd-say", "-w", "-l", lang, "-r", r, "--", text], gen)
        fd, wav = tempfile.mkstemp(prefix="vc-tts-", suffix=".wav", dir=RUNTIME_DIR)
        os.close(fd)
        try:
            if e[0] == "piper":
                self._piper_wav(e[1], text, wav)
            else:
                r = run(["espeak-ng", "-v", lang, "-s", str(int(170 * rate)), "-w", wav, "--", text], timeout=60)
                if r.returncode != 0:
                    raise RuntimeError("espeak-ng: " + r.stderr[-300:])
            for player in ("pw-play", "paplay", "aplay"):
                if shutil.which(player):
                    return self._play([player, "-q", wav] if player == "aplay" else [player, wav], gen)
            raise RuntimeError("δεν βρέθηκε πρόγραμμα αναπαραγωγής (pw-play/paplay/aplay)")
        finally:
            try:
                os.unlink(wav)
            except OSError:
                pass

    @staticmethod
    def chunks(text: str, default: str, langs: list[str] | None = None):
        """(γλώσσα, κείμενο) ανά ομάδα διαδοχικών γραμμών της ίδιας γλώσσας, έως ~400 χαρακτήρες."""
        langs = langs if langs is not None else list(L.DEFAULT_LANGS)
        if default not in langs:
            langs = [default] + langs
        cur, buf = None, []
        for line in text.split("\n"):
            lang = L.text_lang(line, langs, default) or cur or default
            if buf and (lang != cur or sum(len(b) for b in buf) + len(line) > 400):
                yield cur, " ".join(buf)
                buf = []
            cur = lang
            buf.append(line)
        if buf:
            yield cur, " ".join(buf)

    def say(self, text: str, default_lang: str = ""):
        self.stop()
        if not text.strip():
            return
        with self.lock:
            gen = self.gen
            self.speaking = True
        threading.Thread(target=self._run, args=(text, default_lang, gen), daemon=True).start()

    def _run(self, text, default_lang, gen):
        try:
            for lang, chunk in self.chunks(text, default_lang or L.main_lang(self.cfg), L.configured(self.cfg)):
                if gen != self.gen:
                    return
                self._speak_chunk(lang, chunk, gen)
        except Exception as e:  # noqa: BLE001
            log("Σφάλμα ανάγνωσης:", e)
            notify("VoiceCommander", f"Ανάγνωση: {e}", "dialog-error", 5000)
        finally:
            with self.lock:
                if gen == self.gen:
                    self.speaking = False

    def stop(self):
        with self.lock:
            self.gen += 1
            self.speaking = False
            p, self.proc = self.proc, None
        if p and p.poll() is None:
            p.terminate()
            if p.args and p.args[0] == "spd-say":
                run(["spd-say", "-S"], timeout=3)


def _download(url: str, dest: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(dest + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(dest + ".part", dest)
        return True
    except OSError as e:
        print(f"Αποτυχία λήψης {os.path.basename(dest)}: {e}", file=sys.stderr)
        try:
            os.unlink(dest + ".part")
        except OSError:
            pass
        return False


def get_voices(langs: list[str] | None = None):
    """Κατεβάζει (μία φορά) μια φωνή piper για κάθε γλώσσα στο ~/.cache/voicecommander/voices.
    Χωρίς ορίσματα: για τις γλώσσες της ρύθμισης."""
    if langs is None:
        cfg = load_config()
        langs = L.configured(cfg)
        if cfg["language"] != "auto" and cfg["language"] not in langs:
            langs.append(cfg["language"])
    os.makedirs(VOICES_DIR, exist_ok=True)
    ok, catalog = True, None
    for lang in langs:
        if glob.glob(os.path.join(VOICES_DIR, f"{lang}_*.onnx")):
            continue
        key = L.LANGS.get(lang, {}).get("voice")
        if not key:
            if catalog is None:
                try:
                    with urllib.request.urlopen(PIPER_URL + "voices.json", timeout=60) as r:
                        catalog = json.load(r)
                except (OSError, ValueError) as e:
                    print(f"Αποτυχία λήψης του καταλόγου φωνών: {e}", file=sys.stderr)
                    catalog, ok = {}, False
            key = L.best_voice(lang, catalog)
            if not key:
                if catalog:
                    print(f"Δεν υπάρχει φωνή piper για «{lang}»· η ανάγνωση θα γίνεται με espeak-ng.")
                continue
        rel = urllib.parse.quote(L.piper_path(key))
        for suffix in (".json", ""):  # πρώτα το μικρό .json: το .onnx σημαίνει «η φωνή είναι έτοιμη»
            dest = os.path.join(VOICES_DIR, key + ".onnx" + suffix)
            if os.path.exists(dest):
                continue
            print(f"Λήψη {os.path.basename(dest)}…", flush=True)
            if not _download(PIPER_URL + rel + suffix, dest):
                ok = False
                break
    if not (Speaker.piper_module() or Speaker.piper_bin()):
        print("Σημείωση: δεν βρέθηκε το piper· εγκαταστήστε το (ή ξανατρέξτε το install.sh) για φυσική φωνή.")
    return ok


# =========================================================================== Daemon
class Daemon:
    def __init__(self):
        self.cfg = load_config()
        _feedback["notify"] = self.cfg["notifications"]
        _feedback["sounds"] = self.cfg["sounds"]
        self.rec = Recorder(self.cfg)
        self.tr = Transcriber(self.cfg)
        self.typer = Typer(self.cfg)
        self.speaker = Speaker(self.cfg)
        self.read_next_at = 0.0
        self.state = "idle"  # idle | recording | processing
        self.lock = threading.Lock()
        self.rec_started = 0.0
        self.target_class = ""
        self.live = False          # η τρέχουσα ηχογράφηση είναι ζωντανή
        self.cancelled = False
        self.sess: dict = {}

    def start(self):
        with self.lock:
            if self.state != "idle":
                return "busy:" + self.state
            self.target_class = self.typer.active_window_class()
            self.speaker.stop()  # να μη «ακούσει» το μικρόφωνο την ανάγνωση
            try:
                self.rec.start()
            except Exception as e:  # noqa: BLE001
                sound("error")
                notify("VoiceCommander", f"Σφάλμα μικροφώνου: {e}", "dialog-error", 5000)
                return f"error: {e}"
            self.rec_started = time.time()
            self.state = "recording"
            self.live = bool(self.cfg["live"])
            self.cancelled = False
            if self.live:
                q: queue.Queue = queue.Queue()
                self.sess = {"lang": None, "context": {}, "typed": False, "after_break": False}
                threading.Thread(target=self._segmenter, args=(self.rec_started, q), daemon=True).start()
                threading.Thread(target=self._live_worker, args=(q,), daemon=True).start()
        sound("start")
        if self.live:
            notify("🎙 Ζωντανή γραφή", "Μιλήστε· γράφω σε κάθε παύση. Πατήστε ξανά για τέλος", "media-record", 2000)
        else:
            notify("🎙 Ακούω…", "Πατήστε ξανά τη συντόμευση για τέλος", "media-record", 1500)
        threading.Thread(target=self._watchdog, args=(self.rec_started,), daemon=True).start()
        return "recording"

    def _watchdog(self, started):
        limit = self.cfg["live_max_seconds"] if self.live else self.cfg["max_seconds"]
        while self.state == "recording" and self.rec_started == started:
            if time.time() - started > limit:
                self.stop()
                return
            time.sleep(0.5)

    def stop(self, cancel=False):
        with self.lock:
            if self.state != "recording":
                return "idle"
            audio = self.rec.stop()
            if self.live:
                # ο segmenter στέλνει το υπόλοιπο και ο worker επιστρέφει σε idle
                self.cancelled = cancel
                self.state = "processing"
            elif cancel:
                self.state = "idle"
            else:
                self.state = "processing"
        if cancel:
            notify("VoiceCommander", "Ακυρώθηκε", "process-stop", 1000)
            return "cancelled"
        sound("stop")
        if not self.live:
            threading.Thread(target=self._process, args=(audio,), daemon=True).start()
        return "processing"

    # -- ζωντανή γραφή
    def _segmenter(self, started, q: queue.Queue):
        """Κόβει τον ήχο σε φράσεις στις παύσεις και τις στέλνει στον worker."""
        import numpy as np
        R, F = Recorder.RATE, 480                        # πλαίσια 30 ms
        pause_frames = max(5, int(self.cfg["live_pause_ms"] / 30))
        max_chunk = int(self.cfg["live_max_chunk_s"] * R)
        preroll = int(0.3 * R)
        cut, noise, peak, warned = 0, None, 0.0, False

        def frames(seg):
            n = len(seg) // F
            return np.sqrt(np.mean(seg[: n * F].reshape(n, F) ** 2, axis=1)) if n else np.zeros(0)

        def thr():
            return max((noise or 0.0) * 3.0, 0.006)

        def emit(a, b):
            seg = self.rec.audio(a, b)
            if len(seg) >= 0.3 * R:
                q.put(seg)

        try:
            while self.state == "recording" and self.rec_started == started:
                time.sleep(0.1)
                total = self.rec.total()
                seg = self.rec.audio(cut, total)
                rms = frames(seg)
                n = len(rms)
                if n < 10:
                    continue
                peak = max(peak, float(np.abs(seg).max(initial=0)))
                if not warned and total > 3 * R and peak < 1e-4:
                    warned = True
                    log(f"Σιωπή (backend={self.rec.working}): μικρόφωνο σε σίγαση ή λάθος συσκευή")
                    sound("error")
                    notify("VoiceCommander", "Το μικρόφωνο δεν δίνει ήχο (σίγαση; λάθος συσκευή;)",
                           "dialog-warning", 4000)
                p10 = float(np.percentile(rms, 10))
                noise = p10 if noise is None else min(p10, noise * 1.02)   # πέφτει γρήγορα, ανεβαίνει αργά
                speech = np.flatnonzero(rms > thr())
                if len(speech) < 5:                      # ακόμη τίποτα (ή μόνο κλικ)
                    if n * F > 3 * R:
                        cut = total - preroll
                        self.rec.discard(cut - R)
                    continue
                first, last = int(speech[0]), int(speech[-1])
                start = max(cut, cut + first * F - preroll)
                if n - 1 - last >= pause_frames:         # τέλος φράσης
                    end = cut + (last + 1 + pause_frames // 2) * F
                elif n * F >= max_chunk:                 # μακριά φράση: κόψε στο πιο ήσυχο σημείο των 3 τελευταίων s
                    lo = max(first + 1, n - 100)
                    end = cut + (lo + int(np.argmin(rms[lo:]))) * F
                else:
                    continue
                emit(start, end)
                cut = end
                self.rec.discard(cut - R)
            # τέλος ηχογράφησης: στείλε ό,τι απέμεινε
            if not self.cancelled:
                seg = self.rec.audio(cut)
                rms = frames(seg)
                if len(rms) and int((rms > thr()).sum()) >= 5:
                    first = int(np.flatnonzero(rms > thr())[0])
                    emit(max(cut, cut + first * F - preroll), None)
        except Exception as e:  # noqa: BLE001
            log("Σφάλμα segmenter:", e)
        finally:
            q.put(None)

    def _live_worker(self, q: queue.Queue):
        try:
            while True:
                audio = q.get()
                if audio is None:
                    break
                if self.cancelled:
                    continue
                try:
                    self._live_chunk(audio)
                except Exception as e:  # noqa: BLE001
                    log("Σφάλμα:", e)
                    sound("error")
                    notify("VoiceCommander", f"Σφάλμα: {e}", "dialog-error", 5000)
        finally:
            self.state = "idle"

    def _live_chunk(self, audio):
        secs = len(audio) / Recorder.RATE
        if not self.tr.ready.is_set():
            notify("VoiceCommander", "Φόρτωση μοντέλου… (μόνο την πρώτη φορά)", "emblem-synchronizing", 3000)
        s = self.sess
        t0 = time.time()
        # Η γλώσσα ανιχνεύεται σε κάθε φράση, ώστε να γίνεται εναλλαγή Ελληνικά/Αγγλικά μέσα στην
        # ίδια υπαγόρευση. Το συμφραζόμενο κρατιέται ανά γλώσσα, για να μην ωθεί σε μετάφραση.
        text, lang = self.tr.transcribe(audio, self.cfg["language"], s["context"], prev=s["lang"],
                                        allowed=L.configured(self.cfg))
        if lang:
            s["lang"] = lang
        log(f"[live {lang}] {secs:.1f}s ήχου σε {time.time()-t0:.2f}s: {text!r}")
        norm = text.lower().strip(" .,!;·?…\"'")
        if not norm or norm in HALLUCINATIONS:
            return
        if norm in VOICE_COMMANDS and self.voice_command(VOICE_COMMANDS[norm]):
            s["after_break"] = True
            return
        text = self.read_suffix(text)
        if not text:
            return
        if self.typer.is_terminal(self.target_class):
            if self.cfg["strip_period_in_terminal"]:
                text = text.rstrip(".")
            if s["typed"] and not s["after_break"]:
                text = " " + text
        elif self.cfg["trailing_space"]:
            text += " "
        self.typer.type_text(text, self.target_class)
        s["typed"], s["after_break"] = True, False
        s["context"][lang] = (s["context"].get(lang, "") + " " + text.strip())[-200:]

    def voice_command(self, action: str) -> bool:
        """Εκτελεί φωνητική εντολή· False = να γραφτεί ως κείμενο."""
        if action == "readnext":
            # Σε γνωστό παράθυρο που δεν είναι τερματικό (X11), η φράση είναι απλό κείμενο.
            if self.target_class and not self.typer.is_terminal(self.target_class):
                return False
            self.set_read("next")
            return True
        self.typer.key(action)
        return True

    def read_suffix(self, text: str) -> str:
        """Αν η υπαγόρευση τελειώνει σε «διάβασε την έξοδο», την αφαιρεί και ενεργοποιεί την ανάγνωση."""
        if self.target_class and not self.typer.is_terminal(self.target_class):
            return text
        t = text.rstrip(" .,!;·?…\"'")
        for suf in READ_SUFFIXES:
            if t.lower().endswith(suf) and len(t) > len(suf):
                self.set_read("next")
                return t[: -len(suf)].rstrip(" ,.;·")
        return text

    # -- ανάγνωση εξόδου εντολών (μέσω vc_shell.sh)
    def _sync_read_flag(self):
        try:
            if self.cfg["read_output"]:
                open(READ_ALWAYS, "w").close()
            else:
                os.unlink(READ_ALWAYS)
        except OSError:
            pass

    def _expire_read_next(self, at):
        time.sleep(max(5, self.cfg["read_next_timeout_s"]))
        if self.read_next_at == at:
            try:
                os.unlink(READ_NEXT)
            except OSError:
                pass

    def set_read(self, arg: str):
        if arg == "next":
            self.read_next_at = at = time.time()
            open(READ_NEXT, "w").close()
            threading.Thread(target=self._expire_read_next, args=(at,), daemon=True).start()
            notify("🔊 Ανάγνωση εξόδου", "Θα διαβαστεί η έξοδος της επόμενης εντολής στο τερματικό",
                   "audio-speakers", 2500)
            return "read=next"
        if arg in ("on", "off", "toggle"):
            self.cfg["read_output"] = (not self.cfg["read_output"]) if arg == "toggle" else arg == "on"
            save_config(self.cfg)
            self._sync_read_flag()
            return "read=" + ("on" if self.cfg["read_output"] else "off")
        return "error: next|on|off|toggle"

    def speak_file(self, rc: str, path: str):
        """Διαβάζει (και σβήνει) αρχείο εξόδου που έγραψε το vc_shell.sh ή το «say»."""
        path = os.path.realpath(path)
        if os.path.dirname(path) != os.path.realpath(RUNTIME_DIR) or not os.path.basename(path).startswith("vc-"):
            return "error: μη έγκυρο αρχείο"
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                raw = f.read(400_000)
        except OSError as e:
            return f"error: {e}"
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        code = int(rc) if rc.lstrip("-").isdigit() else None
        lang = L.main_lang(self.cfg)
        text = output_speech(raw, code, lang, int(self.cfg["read_max_chars"]))
        log(f"Ανάγνωση ({len(text)} χαρακτήρες, κωδικός {rc})")
        self.speaker.say(text, lang)
        return "speaking"

    def set_live(self, arg: str):
        if arg in ("on", "off", "toggle"):
            self.cfg["live"] = (not self.cfg["live"]) if arg == "toggle" else arg == "on"
            save_config(self.cfg)
            return "live=" + ("on" if self.cfg["live"] else "off")
        return "error: on|off|toggle"

    def toggle(self):
        if self.state == "recording":
            return self.stop()
        if self.state == "processing":
            return "busy:processing"
        return self.start()

    def _process(self, audio):
        import numpy as np
        try:
            secs = len(audio) / Recorder.RATE
            if secs < 0.3:
                return
            if float(np.abs(audio).max(initial=0)) < 1e-4:
                log(f"Σιωπή ({secs:.1f}s, backend={self.rec.working}): μικρόφωνο σε σίγαση ή λάθος συσκευή")
                sound("error")
                notify("VoiceCommander", "Το μικρόφωνο δεν δίνει ήχο (σίγαση; λάθος συσκευή;)", "dialog-warning", 4000)
                return
            if not self.tr.ready.is_set():
                notify("VoiceCommander", "Φόρτωση μοντέλου… (μόνο την πρώτη φορά)", "emblem-synchronizing", 3000)
            t0 = time.time()
            text, lang = self.tr.transcribe(audio, self.cfg["language"], allowed=L.configured(self.cfg))
            log(f"[{lang}] {secs:.1f}s ήχου σε {time.time()-t0:.2f}s: {text!r}")
            if not text:
                notify("VoiceCommander", "Δεν αναγνωρίστηκε ομιλία", "dialog-information", 1500)
                return
            norm = text.lower().strip(" .,!;·?…\"'")
            if norm in VOICE_COMMANDS and self.voice_command(VOICE_COMMANDS[norm]):
                return
            text = self.read_suffix(text)
            if not text:
                return
            if self.cfg["strip_period_in_terminal"] and self.typer.is_terminal(self.target_class):
                text = text.rstrip(".")
            elif self.cfg["trailing_space"]:
                text += " "
            self.typer.type_text(text, self.target_class)
        except Exception as e:  # noqa: BLE001
            log("Σφάλμα:", e)
            sound("error")
            notify("VoiceCommander", f"Σφάλμα: {e}", "dialog-error", 5000)
        finally:
            self.state = "idle"

    def set_language(self, lang: str):
        lang = lang.lower()
        if lang == "auto" or L.valid(lang):
            self.cfg["language"] = lang
            save_config(self.cfg)
            return "language=" + lang
        return "error: auto ή κωδικός γλώσσας (el, en, de, fr, …)"

    def set_languages(self, arg: str):
        """Οι γλώσσες της αυτόματης αναγνώρισης· «all» = όλες του Whisper."""
        if arg.strip().lower() in ("all", "any", "*"):
            langs = []
        else:
            try:
                langs = L.parse_list(arg)
            except ValueError as e:
                return f"error: άγνωστη γλώσσα «{e}»"
            if not langs:
                return "languages=" + (",".join(L.configured(self.cfg)) or "all")
        self.cfg["languages"] = langs
        save_config(self.cfg)
        return "languages=" + (",".join(langs) or "all")

    def status(self) -> dict:
        return {"state": self.state, "model": "ready" if self.tr.model else ("error" if self.tr.error else "loading"),
                "model_info": self.tr.info, "error": self.tr.error, "language": self.cfg["language"],
                "languages": L.configured(self.cfg),
                "live": bool(self.cfg["live"]), "read_output": bool(self.cfg["read_output"]),
                "read_next": os.path.exists(READ_NEXT), "speaking": self.speaker.speaking,
                "typing": self.typer.method(), "audio": self.rec.working}

    # -- IPC
    def handle(self, line: str) -> str:
        parts = line.strip().split()
        cmd = parts[0] if parts else ""
        if cmd == "toggle":
            return self.toggle()
        if cmd == "start":
            return self.start()
        if cmd == "stop":
            return self.stop()
        if cmd == "cancel":
            return self.stop(cancel=True)
        if cmd == "lang" and len(parts) > 1:
            return self.set_language(parts[1])
        if cmd == "languages":
            return self.set_languages(" ".join(parts[1:]))
        if cmd == "live":
            return self.set_live(parts[1] if len(parts) > 1 else "toggle")
        if cmd == "read":
            return self.set_read(parts[1] if len(parts) > 1 else "next")
        if cmd == "speak" and len(parts) > 2:
            return self.speak_file(parts[1], line.strip().split(None, 2)[2])
        if cmd == "hush":
            self.speaker.stop()
            return "quiet"
        if cmd == "status-json":
            return json.dumps(self.status(), ensure_ascii=False)
        if cmd == "status":
            s = self.status()
            return " ".join(f"{k}={v}" for k, v in s.items() if v is not None)
        if cmd == "quit":
            threading.Thread(target=self.quit, daemon=True).start()
            return "bye"
        return "error: unknown command"

    def serve(self, srv: socket.socket):
        while True:
            conn, _ = srv.accept()
            with conn:
                try:
                    data = conn.recv(1024).decode()
                    conn.sendall((self.handle(data) + "\n").encode())
                except Exception as e:  # noqa: BLE001
                    log("IPC error:", e)

    def spawn_tray(self):
        """Το tray τρέχει με την Python του συστήματος (εκεί υπάρχει το GTK)."""
        tray = os.path.join(HERE, "vc_tray.py")
        if not os.path.exists(tray):
            return
        for py in ("/usr/bin/python3", "/usr/local/bin/python3", shutil.which("python3")):
            if py and os.path.exists(py) and run([py, "-c", "import gi; gi.require_version('Gtk','3.0')"]).returncode == 0:
                env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "VC_REEXEC", "VIRTUAL_ENV")}
                subprocess.Popen([py, tray, SOCK_PATH], env=env, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                log("Tray:", py)
                return
        log("Tray μη διαθέσιμο (λείπει python3-gi) — συνέχεια χωρίς εικονίδιο")

    def quit(self):
        try:
            self.rec.stop()
        except Exception:  # noqa: BLE001
            pass
        self.speaker.stop()
        for f in (READ_ALWAYS, READ_NEXT):
            try:
                os.unlink(f)
            except OSError:
                pass
        if self.typer._kbd:
            self.typer._kbd.close()
        try:
            os.unlink(SOCK_PATH)
        except FileNotFoundError:
            pass
        os._exit(0)

    def run(self):
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        try:
            os.unlink(SOCK_PATH)
        except FileNotFoundError:
            pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(SOCK_PATH)
        os.chmod(SOCK_PATH, 0o600)
        srv.listen(5)
        self._sync_read_flag()
        log(f"VoiceCommander: {platform.machine()}, {desktop() or '?'}, "
            f"{'wayland' if is_wayland() else 'x11'}, typing={self.typer.method()}, tts={self.speaker.describe()}")
        threading.Thread(target=self.tr.load, daemon=True).start()
        if self.cfg["tray"] and "--no-tray" not in sys.argv:
            self.spawn_tray()
        try:
            self.serve(srv)
        except KeyboardInterrupt:
            self.quit()


# =========================================================================== Client
def send(cmd: str, timeout=5.0) -> str | None:
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(SOCK_PATH)
        s.sendall(cmd.encode())
        resp = s.recv(4096).decode().strip()
        s.close()
        return resp
    except (FileNotFoundError, ConnectionRefusedError, socket.timeout, OSError):
        return None


def spawn_daemon() -> bool:
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    logf = open(LOG_PATH, "a")
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "daemon"], stdout=logf, stderr=logf,
                     stdin=subprocess.DEVNULL, start_new_session=True)
    for _ in range(100):
        time.sleep(0.1)
        if send("status", 1) is not None:
            return True
    return False


def doctor():
    ok, bad, warn = "\033[32m✔\033[0m", "\033[31m✘\033[0m", "\033[33m!\033[0m"
    cfg = load_config()
    distro = ""
    try:
        with open("/etc/os-release") as f:
            distro = next((l.split("=", 1)[1].strip().strip('"') for l in f if l.startswith("PRETTY_NAME=")), "")
    except OSError:
        pass
    print(f"VoiceCommander {__version__}")
    print(f"Σύστημα     : {distro} | {platform.machine()} | πυρήνας {platform.release()}")
    print(f"Python      : {sys.version.split()[0]} ({sys.executable})")
    print(f"Επιφάνεια   : {desktop() or '?'} | {'Wayland' if is_wayland() else 'X11'}")
    print(f"CPU / RAM   : {os.cpu_count()} νήματα | {mem_total_mb()} MB")
    try:
        import ctranslate2
        import faster_whisper
        n = ctranslate2.get_cuda_device_count()
        print(f"{ok} faster-whisper {faster_whisper.__version__}, ctranslate2 {ctranslate2.__version__}")
        vram = nvidia_vram_mb()
        print(f"{ok if n else warn} GPU NVIDIA/CUDA: {f'{n} συσκευή(ές), {vram} MB VRAM' if n else 'όχι — θα χρησιμοποιηθεί CPU'}")
        for c in plan_candidates(cfg):
            print(f"   υποψήφιο μοντέλο: {c[0]} / {c[1]} / {c[2]}")
    except Exception as e:  # noqa: BLE001
        print(f"{bad} faster-whisper: {e}")
    rec = Recorder(cfg)
    c = rec.candidates()
    print(f"{ok if c else bad} Ήχος: {', '.join(c) or 'κανένα (εγκαταστήστε alsa-utils / pipewire)'}")
    t = Typer(cfg)
    print(f"{ok} Μέθοδος πληκτρολόγησης: {t.method()}")
    print(f"{ok if UInputKeyboard.available() else warn} /dev/uinput εγγράψιμο: {UInputKeyboard.available()}")
    print(f"{ok if t.clipboard_tool() else warn} Πρόχειρο: {t.clipboard_tool() or 'κανένα'}")
    for tool in ("xdotool", "wtype", "ydotool", "notify-send"):
        print(f"{ok if shutil.which(tool) else ' '} {tool}: {shutil.which(tool) or '—'}")
    sp = Speaker(cfg)
    langs = L.configured(cfg)
    print(f"{ok} Γλώσσες: {cfg['language']} | αυτόματη αναγνώριση ανάμεσα σε: "
          f"{', '.join(f'{L.name(c)} ({c})' for c in langs) or 'όλες'}")
    tts = {lang: sp.engine(lang) for lang in (langs or [L.main_lang(cfg)])}
    for lang, e in tts.items():
        print(f"{ok if e and e[0] == 'piper' else (warn if e else bad)} Ανάγνωση ({lang}): "
              f"{(e[0] + (' — ' + e[1] if e[1] else '')) if e else 'καμία μηχανή (voicecommander get-voices)'}")
    if shutil.which("espeak-ng") and not sp.espeak_ok():
        print(f"{warn} Το espeak-ng είναι εγκατεστημένο αλλά δεν λειτουργεί (σύγκρουση βιβλιοθήκης libespeak-ng;)")
    hook = any(os.path.exists(os.path.expanduser(f)) and "vc_shell.sh" in open(os.path.expanduser(f), errors="replace").read()
               for f in ("~/.bashrc", "~/.zshrc"))
    print(f"{ok if hook else warn} Ανάγνωση εξόδου τερματικού (vc_shell.sh στο ~/.bashrc/~/.zshrc): {hook}")
    has_tray = any(run([p, "-c", "import gi; gi.require_version('Gtk','3.0')"]).returncode == 0
                   for p in ("/usr/bin/python3",) if os.path.exists(p))
    print(f"{ok if has_tray else warn} Tray (python3-gi): {has_tray}")
    s = send("status", 1)
    print(f"{ok if s else warn} Υπηρεσία: {s or 'δεν τρέχει'}")


def main():
    args = sys.argv[1:] or ["daemon"]
    cmd = args[0]
    if cmd in ("-h", "--help", "help"):
        print(__doc__)
        return
    if cmd in ("-V", "--version", "version"):
        print(f"VoiceCommander {__version__}")
        return
    if cmd == "_probe":
        ensure_cuda_libs_and_reexec()
        probe_main(args[1], args[2])
        return
    if cmd == "doctor":
        ensure_cuda_libs_and_reexec()
        doctor()
        return
    if cmd == "shortcut":
        sc = os.path.join(HERE, "vc_shortcut.sh")
        act = args[1:] or ["show"]
        if act[0] not in ("show", "choose", "remove", "check", "ask"):
            act = ["set", "+".join(act)]
        os.execvp("bash", ["bash", sc] + act)
    if cmd == "get-voices":
        try:
            langs = L.parse_list(args[1:]) or None
        except ValueError as e:
            sys.exit(f"Άγνωστη γλώσσα: {e}")
        sys.exit(0 if get_voices(langs) else 1)
    if cmd == "languages" and args[1:2] == ["all"]:
        print("Με φωνητικές εντολές και φωνή:")
        for c, d in L.LANGS.items():
            print(f"  {c:4} {d['name']}")
        print("Υπαγόρευση και ανάγνωση (φωνή piper όπου υπάρχει, αλλιώς espeak-ng):")
        print("  " + " ".join(c for c in L.WHISPER_LANGS if c not in L.LANGS))
        return
    if cmd == "say":
        text = " ".join(args[1:]) if len(args) > 1 else sys.stdin.read()
        os.makedirs(RUNTIME_DIR, mode=0o700, exist_ok=True)
        fd, path = tempfile.mkstemp(prefix="vc-say-", dir=RUNTIME_DIR)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        args = ["speak", "-", path]
    if cmd == "daemon":
        if send("status", 1) is not None:
            print("Η υπηρεσία τρέχει ήδη.")
            return
        ensure_cuda_libs_and_reexec()
        Daemon().run()
        return
    line = " ".join(args)
    resp = send(line)
    if resp is None:
        if cmd in ("quit", "stop", "cancel", "status", "status-json"):
            print("Η υπηρεσία δεν τρέχει.")
            return
        if not spawn_daemon():
            print("Αποτυχία εκκίνησης υπηρεσίας· δείτε", LOG_PATH)
            sys.exit(1)
        resp = send(line)
    print(resp)
    # Νέα γλώσσα: φέρε και τη φωνή της (μόνο αν υπάρχει το piper)
    if cmd in ("lang", "languages") and resp and not resp.startswith("error") and len(args) > 1 \
            and (Speaker.piper_module() or Speaker.piper_bin()):
        get_voices()


if __name__ == "__main__":
    main()
