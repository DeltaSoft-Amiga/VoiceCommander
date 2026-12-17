#!/usr/bin/env bash
# VoiceCommander — καθολικό πρόγραμμα εγκατάστασης για Linux (τερματικό).
# Για γραφική εγκατάσταση: ./install-gui.sh  (ή διπλό κλικ στο «Εγκατάσταση VoiceCommander»)
#
# Διανομές : Debian/Ubuntu/Mint/Pop/Zorin/elementary, Fedora/RHEL/Alma/Rocky,
#            Arch/Manjaro/EndeavourOS, openSUSE, Void, Solus (+ immutable: οδηγίες)
# Επιφάνειες: KDE, GNOME, XFCE, Cinnamon, MATE, Budgie, Pantheon, LXQt, i3/sway/Hyprland
# Συνεδρία  : X11 και Wayland · Υλικό: x86_64 & ARM64, NVIDIA (CUDA) ή οποιοσδήποτε CPU
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${VC_PREFIX:-$HOME/.local/share/voicecommander}"
BIN="${VC_BIN:-$HOME/.local/bin}"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/voicecommander/config.json"
PYVER="3.12"
SHORTCUT_KEY=""                 # κενό = όπως είναι ήδη (νέα εγκατάσταση: Ctrl+Alt+V)

NO_SHELL=0; NO_VOICE=0; SKIP_DEPS=0; SKIP_SHORTCUT=0; CPU_ONLY=0; NO_START=0; UNINSTALL=0; PURGE=0; NO_AUTOSTART=0; WAIT_MODEL=0; LANG_OPT=""; LANGS_OPT=""
VERSION="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
for a in "$@"; do
  case "$a" in
    --skip-deps) SKIP_DEPS=1 ;;
    --no-shortcut) SKIP_SHORTCUT=1 ;;
    --no-autostart) NO_AUTOSTART=1 ;;
    --cpu) CPU_ONLY=1 ;;
    --no-start) NO_START=1 ;;
    --no-shell) NO_SHELL=1 ;;
    --no-voice) NO_VOICE=1 ;;
    --wait-model) WAIT_MODEL=1 ;;
    --lang=*) LANG_OPT="${a#--lang=}" ;;
    --languages=*) LANGS_OPT="${a#--languages=}" ;;
    --shortcut=*) SHORTCUT_KEY="${a#--shortcut=}" ;;
    --uninstall) UNINSTALL=1 ;;
    --purge) UNINSTALL=1; PURGE=1 ;;
    -V|--version) echo "VoiceCommander $VERSION"; exit 0 ;;
    -h|--help)
      echo "Χρήση: $0 [--cpu] [--lang=auto|el|en|…] [--languages=el,en,…] [--shortcut=ΠΛΗΚΤΡΑ] [--skip-deps]"
      echo "          [--no-shortcut] [--no-autostart] [--no-start] [--wait-model] [--no-shell] [--no-voice]"
      echo "          [--uninstall | --purge] [--version]"
      echo "  --lang       γλώσσα υπαγόρευσης: auto (αυτόματα, από τις --languages) ή κωδικός, π.χ. --lang=de"
      echo "  --languages  γλώσσες της αυτόματης αναγνώρισης, π.χ. --languages=el,en,de (προεπιλογή: el,en)"
      echo "  --shortcut  πλήκτρο υπαγόρευσης, π.χ. --shortcut=F9 ή --shortcut=Ctrl+Alt+V (αλλάζει και αργότερα)"
      echo "  --no-shell  χωρίς ανάγνωση εξόδου εντολών (δεν αλλάζει ~/.bashrc / ~/.zshrc)"
      echo "  --no-voice  χωρίς φυσική φωνή piper (~60 MB ανά γλώσσα)· η ανάγνωση γίνεται με espeak-ng"
      echo "  --purge  απεγκατάσταση + διαγραφή ρυθμίσεων, μοντέλων φωνής και κανόνα udev"; exit 0 ;;
    *) echo "Άγνωστη επιλογή: $a"; exit 1 ;;
  esac
done

if [ -t 1 ]; then C1='\033[1;34m'; C2='\033[1;33m'; C3='\033[1;31m'; C0='\033[0m'; else C1=; C2=; C3=; C0=; fi
say()  { printf "${C1}==>${C0} %s\n" "$*"; }
warn() { printf "${C2} !${C0}  %s\n" "$*"; }
die()  { printf "${C3} ✘${C0}  %s\n" "$*"; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

# Έλεγχος γλωσσών πριν αρχίσει οτιδήποτε
LANG_OPT="${LANG_OPT,,}"; LANGS_OPT="${LANGS_OPT,,}"
# shellcheck disable=SC2086  # η λίστα χωρίζεται σκόπιμα σε λέξεις
for c in ${LANG_OPT:+"$LANG_OPT"} ${LANGS_OPT//,/ }; do
  [ "$c" = auto ] && [ "$c" = "$LANG_OPT" ] && continue
  grep -qwF -- "$c" <<<"$(sed -n '/^WHISPER_LANGS = (/,/^)/p' "$SRC/vc_languages.py")" ||
    { echo "Άγνωστη γλώσσα: $c (π.χ. el, en, de, fr, es, it — δείτε: voicecommander languages all)"; exit 1; }
done

if [ -n "$SHORTCUT_KEY" ]; then
  SHORTCUT_KEY="$(bash "$SRC/vc_shortcut.sh" check "$SHORTCUT_KEY")" ||
    die "Μη έγκυρη συντόμευση (π.χ. --shortcut=F9, --shortcut=Pause, --shortcut=Ctrl+Alt+V)"
fi
[ "$(id -u)" -eq 0 ] && die "Μην τρέχετε την εγκατάσταση ως root/sudo — τρέξτε την ως κανονικός χρήστης."

SESSION="${XDG_SESSION_TYPE:-}"
[ -z "$SESSION" ] && { [ -n "${WAYLAND_DISPLAY:-}" ] && SESSION=wayland || SESSION=x11; }
DE="$(printf '%s' "${XDG_CURRENT_DESKTOP:-${DESKTOP_SESSION:-}}" | tr '[:upper:]' '[:lower:]')"

# Εκτέλεση ως root, μία φορά. Σε γραφική λειτουργία (VC_GUI=1): pkexec (παράθυρο polkit),
# αλλιώς sudo με γραφικό παράθυρο κωδικού (SUDO_ASKPASS).
run_root() {
  if [ "${VC_GUI:-0}" = 1 ]; then
    if have pkexec; then
      pkexec /bin/bash "$@"; local rc=$?
      [ $rc -ne 127 ] && return $rc      # 127 = δεν υπάρχει polkit agent → sudo
    fi
    [ -n "${SUDO_ASKPASS:-}" ] && { sudo -A /bin/bash "$@"; return $?; }
    return 1
  fi
  sudo /bin/bash "$@"
}

# Μπλοκ ρυθμίσεων σε αρχεία window manager (sway/i3/Hyprland), με σημάδια για καθαρή αφαίρεση.
MARK_BEGIN="# >>> voicecommander >>>"; MARK_END="# <<< voicecommander <<<"
wm_block_remove() {  # $1 = αρχείο
  if [ -f "$1" ] && grep -qF "$MARK_BEGIN" "$1"; then
    sed -i --follow-symlinks "\|^$MARK_BEGIN\$|,\|^$MARK_END\$|d" "$1"
  fi
  return 0
}
wm_block_add() {     # $1 = αρχείο, $2 = γραμμή
  wm_block_remove "$1"
  sed -i --follow-symlinks -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$1"   # χωρίς κενές γραμμές στο τέλος
  printf '\n%s\n%s\n%s\n' "$MARK_BEGIN" "$2" "$MARK_END" >> "$1"
}
SHELL_RCS=("$HOME/.bashrc" "${ZDOTDIR:-$HOME}/.zshrc")

# ======================================================================= uninstall
if [ "$UNINSTALL" = 1 ]; then
  say "Απεγκατάσταση VoiceCommander…"
  "$BIN/voicecommander" quit >/dev/null 2>&1 || true
  pkill -u "$(id -u)" -f "voicecommander/vc_tray.py" 2>/dev/null || true
  VC_CMD="$BIN/voicecommander" bash "$SRC/vc_shortcut.sh" remove >/dev/null 2>&1 || true
  rm -rf "$PREFIX" "$BIN/voicecommander" "$APPS"/voicecommander*.desktop "$AUTOSTART/voicecommander.desktop"
  for f in "${SHELL_RCS[@]}"; do wm_block_remove "$f"; done
  if [ "$PURGE" = 1 ]; then
    say "Διαγραφή ρυθμίσεων και μοντέλων φωνής…"
    rm -rf "$(dirname "$CONFIG")" "${XDG_CACHE_HOME:-$HOME/.cache}/voicecommander" \
           "${XDG_STATE_HOME:-$HOME/.local/state}/voicecommander"
    rm -rf "${HF_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/huggingface}"/hub/models--*faster-whisper* 2>/dev/null || true
    if [ -f /etc/udev/rules.d/70-voicecommander-uinput.rules ]; then
      say "Αφαίρεση κανόνα udev — απαιτείται κωδικός διαχειριστή…"
      run_root "$SRC/system-setup.sh" --remove ||
        warn "Δεν αφαιρέθηκε ο κανόνας udev (/etc/udev/rules.d/70-voicecommander-uinput.rules)"
    fi
    say "Η πλήρης απεγκατάσταση ολοκληρώθηκε."
  else
    say "Η απεγκατάσταση ολοκληρώθηκε."
    say "(Οι ρυθμίσεις και τα μοντέλα φωνής παρέμειναν· για πλήρη διαγραφή: ./install.sh --purge)"
  fi
  exit 0
fi

# ======================================================================= έλεγχος υλικού
ARCH="$(uname -m)"
case "$ARCH" in
  x86_64|amd64|aarch64|arm64) ;;
  *) die "Η αρχιτεκτονική $ARCH δεν υποστηρίζεται (χρειάζεται x86_64 ή ARM64)." ;;
esac
if grep -qi musl <<<"$(ldd --version 2>&1)"; then
  die "Διανομές με musl (π.χ. Alpine) δεν υποστηρίζονται. Χρησιμοποιήστε distrobox με Debian/Ubuntu."
fi
say "VoiceCommander $VERSION"
say "Σύστημα: $(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}") | $ARCH | ${DE:-άγνωστη επιφάνεια} | $SESSION"

# ======================================================================= βήματα root (μία φορά)
NEED_RELOGIN=0
if [ "$SKIP_DEPS" = 0 ]; then
  say "Πακέτα συστήματος — απαιτείται κωδικός διαχειριστή…"
  if run_root "$SRC/system-setup.sh" "$USER"; then
    [ -w /dev/uinput ] || NEED_RELOGIN=1
  else
    warn "Τα βήματα διαχειριστή παραλείφθηκαν ή απέτυχαν — η εγκατάσταση συνεχίζει."
  fi
fi

# ======================================================================= uv + Python
say "Προετοιμασία Python $PYVER (ανεξάρτητη από τη διανομή)…"
mkdir -p "$PREFIX/bin" "$BIN"
UV="$(command -v uv || true)"
if [ -z "$UV" ]; then
  if [ ! -x "$PREFIX/bin/uv" ]; then
    if have curl; then DL="curl -LsSf"; elif have wget; then DL="wget -qO-"; else die "Χρειάζεται curl ή wget"; fi
    $DL https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$PREFIX/bin" UV_NO_MODIFY_PATH=1 sh >/dev/null 2>&1
  fi
  UV="$PREFIX/bin/uv"
fi
[ -x "$PREFIX/venv/bin/python" ] || "$UV" venv -q --python "$PYVER" --python-preference only-managed "$PREFIX/venv"
VPY="$PREFIX/venv/bin/python"

say "Εγκατάσταση μηχανής αναγνώρισης φωνής (faster-whisper)…"
"$UV" pip install -q --python "$VPY" faster-whisper
GPU="CPU"
if [ "$CPU_ONLY" = 0 ] && have nvidia-smi && nvidia-smi >/dev/null 2>&1; then
  say "Κάρτα NVIDIA ($(nvidia-smi --query-gpu=name --format=csv,noheader | head -1)) — λήψη βιβλιοθηκών CUDA (~1 GB)…"
  if "$UV" pip install -q --python "$VPY" nvidia-cublas-cu12 "nvidia-cudnn-cu12==9.*"; then GPU="NVIDIA CUDA"
  else warn "Οι βιβλιοθήκες CUDA απέτυχαν — θα χρησιμοποιηθεί CPU"; fi
elif [ "$CPU_ONLY" = 0 ] && grep -qiE 'vga.*(amd|radeon|intel)' <<<"$(lspci 2>/dev/null)"; then
  warn "Κάρτα AMD/Intel: η αναγνώριση θα γίνεται στον CPU (επιτάχυνση μόνο σε NVIDIA)."
fi

say "Αντιγραφή αρχείων εφαρμογής…"
install -m 755 "$SRC/voicecommander.py" "$PREFIX/voicecommander.py"
install -m 755 "$SRC/vc_tray.py" "$PREFIX/vc_tray.py"
install -m 644 "$SRC/vc_languages.py" "$PREFIX/vc_languages.py"
install -m 644 "$SRC/vc_shell.sh" "$PREFIX/vc_shell.sh"
install -m 755 "$SRC/vc_shortcut.sh" "$PREFIX/vc_shortcut.sh"
install -m 755 "$SRC/vc_shortcut_gui.py" "$PREFIX/vc_shortcut_gui.py"
[ -f "$SRC/VERSION" ] && install -m 644 "$SRC/VERSION" "$PREFIX/VERSION"
mkdir -p "$PREFIX/installer"
for f in install.sh install-gui.sh system-setup.sh voicecommander.py vc_tray.py vc_languages.py vc_shell.sh vc_shortcut.sh vc_shortcut_gui.py VERSION; do
  [ -f "$SRC/$f" ] && [ "$SRC" != "$PREFIX/installer" ] && install -m 755 "$SRC/$f" "$PREFIX/installer/$f"
done
cat > "$BIN/voicecommander" <<EOF
#!/bin/sh
exec "$VPY" "$PREFIX/voicecommander.py" "\$@"
EOF
chmod +x "$BIN/voicecommander"
CMD="$BIN/voicecommander"

# ======================================================================= γλώσσες
if [ -n "$LANG_OPT$LANGS_OPT" ]; then
  "$VPY" - "$CONFIG" "$LANG_OPT" "$LANGS_OPT" <<'EOF'
import json, os, sys
p, lang, langs = sys.argv[1:4]
cfg = {}
try:
    cfg = json.load(open(p, encoding="utf-8"))
except Exception:
    pass
if langs:
    cfg["languages"] = [c for c in dict.fromkeys(langs.replace(",", " ").split())]
if lang:
    cfg["language"] = lang
os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump(cfg, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
EOF
fi

# ======================================================================= ανάγνωση εξόδου εντολών
if [ "$NO_VOICE" = 0 ]; then
  say "Φυσική φωνή για ανάγνωση (piper, ~60 MB ανά γλώσσα)…"
  if "$UV" pip install -q --python "$VPY" piper-tts && "$CMD" get-voices; then :
  else warn "Η φωνή piper δεν εγκαταστάθηκε — η ανάγνωση θα γίνεται με espeak-ng (αν υπάρχει)"; fi
fi
if [ "$NO_SHELL" = 0 ]; then
  say "Ανάγνωση εξόδου εντολών τερματικού (bash/zsh)…"
  for f in "${SHELL_RCS[@]}"; do
    case "$f" in *zshrc) [ -f "$f" ] || continue ;; *) [ -f "$f" ] || touch "$f" ;; esac
    wm_block_add "$f" "[ -f '$PREFIX/vc_shell.sh' ] && VC_CMD='$CMD' . '$PREFIX/vc_shell.sh'"
  done
else
  for f in "${SHELL_RCS[@]}"; do wm_block_remove "$f"; done
fi


# ======================================================================= μενού εφαρμογών / autostart
mkdir -p "$APPS" "$AUTOSTART"
cat > "$APPS/voicecommander.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VoiceCommander
Comment=Υπαγόρευση Ελληνικά/English σε οποιαδήποτε εφαρμογή
Exec=$CMD daemon
Icon=audio-input-microphone
Categories=Utility;Accessibility;
Terminal=false
X-GNOME-Autostart-Delay=3
EOF
cat > "$APPS/voicecommander-toggle.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VoiceCommander: Έναρξη/Τέλος υπαγόρευσης
Exec=$CMD toggle
Icon=media-record
NoDisplay=true
Terminal=false
EOF
cat > "$APPS/voicecommander-shortcut.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VoiceCommander — Πλήκτρο συντόμευσης
Comment=Επιλογή του πλήκτρου που ξεκινά/σταματά την υπαγόρευση
Exec=$CMD shortcut choose
Icon=preferences-desktop-keyboard-shortcuts
Categories=Utility;Settings;
Keywords=shortcut;hotkey;keyboard;συντόμευση;πλήκτρο;
Terminal=false
EOF
cat > "$APPS/voicecommander-installer.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VoiceCommander — Ενημέρωση / Απεγκατάσταση
Comment=Αλλαγή επιλογών, επανεγκατάσταση ή απεγκατάσταση του VoiceCommander
Exec=$PREFIX/installer/install-gui.sh
Icon=system-software-install
Categories=Utility;Settings;
Terminal=false
EOF
if [ "$NO_AUTOSTART" = 0 ]; then
  cp "$APPS/voicecommander.desktop" "$AUTOSTART/voicecommander.desktop"
else
  rm -f "$AUTOSTART/voicecommander.desktop"
fi
have update-desktop-database && update-desktop-database "$APPS" >/dev/null 2>&1 || true

# ======================================================================= πλήκτρο συντόμευσης
MANUAL_SHORTCUT=""
SHORTCUT_MSG=""
if [ "$SKIP_SHORTCUT" = 0 ]; then
  [ -n "$SHORTCUT_KEY" ] || SHORTCUT_KEY="$(bash "$PREFIX/vc_shortcut.sh" show)"
  [ "$SHORTCUT_KEY" = "—" ] && SHORTCUT_KEY="Ctrl+Alt+V"
  say "Ρύθμιση πλήκτρου συντόμευσης $SHORTCUT_KEY…"
  rc=0; out="$(VC_CMD="$CMD" bash "$PREFIX/vc_shortcut.sh" set "$SHORTCUT_KEY" 2>&1)" || rc=$?
  [ $rc = 2 ] && die "$out"
  grep -q "^RELOGIN" <<<"$out" && NEED_RELOGIN=1
  if [ $rc != 0 ]; then
    MANUAL_SHORTCUT=1; SHORTCUT_MSG="$(sed -n 's/^MANUAL: //p' <<<"$out")"
    warn "Ορίστε χειροκίνητα συντόμευση → $SHORTCUT_MSG"
  fi
fi

if [ -t 1 ]; then
  case ":$PATH:" in *":$BIN:"*) ;; *) warn "Προσθέστε το $BIN στο PATH (π.χ. στο ~/.bashrc)";; esac
fi

# ======================================================================= εκκίνηση
if [ "$NO_START" = 0 ]; then
  say "Εκκίνηση υπηρεσίας…"
  "$CMD" quit >/dev/null 2>&1 || true
  sleep 1
  nohup "$CMD" daemon >/dev/null 2>&1 &
  sleep 2
  if [ "$WAIT_MODEL" = 1 ]; then
    t=0
    while [ $t -lt 3600 ]; do
      st="$("$CMD" status 2>/dev/null || true)"
      case "$st" in
        *model=ready*) say "Το μοντέλο φωνής είναι έτοιμο."; break ;;
        *model=error*) warn "Σφάλμα φόρτωσης μοντέλου — δείτε: voicecommander doctor"; break ;;
      esac
      [ $((t % 10)) -eq 0 ] && say "Λήψη/φόρτωση μοντέλου φωνής (μόνο την πρώτη φορά)… ${t}s"
      sleep 2; t=$((t + 2))
    done
  fi
  [ -t 1 ] && { "$CMD" doctor || true; }
fi

say "Η εγκατάσταση ολοκληρώθηκε (επιτάχυνση: $GPU)."
[ "$NEED_RELOGIN" = 1 ] && warn "RELOGIN: Κάντε μία αποσύνδεση/σύνδεση για να ενεργοποιηθούν όλα."
[ -n "$MANUAL_SHORTCUT" ] && warn "SHORTCUT: $SHORTCUT_MSG"
if [ -t 1 ]; then
cat <<EOF

✅ Έτοιμο!
   • ${SHORTCUT_KEY:-Συντόμευση} → μιλήστε → ξανά: το κείμενο γράφεται στο ενεργό παράθυρο.
   • Αλλαγή πλήκτρου: από το εικονίδιο ή  voicecommander shortcut choose
   • Στο τερματικό, πείτε «διάβασε την έξοδο» και η έξοδος της επόμενης εντολής θα διαβαστεί
     (σε νέα τερματικά). Ή: voicecommander read next | on | off
   • Διάγνωση: voicecommander doctor · Ρυθμίσεις: ~/.config/voicecommander/config.json
   • Ενημέρωση/Απεγκατάσταση: από το μενού εφαρμογών ή ./install.sh --uninstall
EOF
fi
exit 0
