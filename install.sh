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
SHORTCUT_X="<Primary><Alt>v"   # Ctrl+Alt+V
SHORTCUT_KDE="Ctrl+Alt+V"

SKIP_DEPS=0; SKIP_SHORTCUT=0; CPU_ONLY=0; NO_START=0; UNINSTALL=0; PURGE=0; NO_AUTOSTART=0; WAIT_MODEL=0; LANG_OPT=""
VERSION="$(cat "$SRC/VERSION" 2>/dev/null || echo dev)"
for a in "$@"; do
  case "$a" in
    --skip-deps) SKIP_DEPS=1 ;;
    --no-shortcut) SKIP_SHORTCUT=1 ;;
    --no-autostart) NO_AUTOSTART=1 ;;
    --cpu) CPU_ONLY=1 ;;
    --no-start) NO_START=1 ;;
    --wait-model) WAIT_MODEL=1 ;;
    --lang=auto|--lang=el|--lang=en) LANG_OPT="${a#--lang=}" ;;
    --uninstall) UNINSTALL=1 ;;
    --purge) UNINSTALL=1; PURGE=1 ;;
    -V|--version) echo "VoiceCommander $VERSION"; exit 0 ;;
    -h|--help)
      echo "Χρήση: $0 [--cpu] [--lang=auto|el|en] [--skip-deps] [--no-shortcut] [--no-autostart]"
      echo "          [--no-start] [--wait-model] [--uninstall | --purge] [--version]"
      echo "  --purge  απεγκατάσταση + διαγραφή ρυθμίσεων, μοντέλων φωνής και κανόνα udev"; exit 0 ;;
    *) echo "Άγνωστη επιλογή: $a"; exit 1 ;;
  esac
done

if [ -t 1 ]; then C1='\033[1;34m'; C2='\033[1;33m'; C3='\033[1;31m'; C0='\033[0m'; else C1=; C2=; C3=; C0=; fi
say()  { printf "${C1}==>${C0} %s\n" "$*"; }
warn() { printf "${C2} !${C0}  %s\n" "$*"; }
die()  { printf "${C3} ✘${C0}  %s\n" "$*"; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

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
    sed -i "\|^$MARK_BEGIN\$|,\|^$MARK_END\$|d" "$1"
  fi
  return 0
}
wm_block_add() {     # $1 = αρχείο, $2 = γραμμή
  wm_block_remove "$1"
  sed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$1"   # χωρίς κενές γραμμές στο τέλος
  printf '\n%s\n%s\n%s\n' "$MARK_BEGIN" "$2" "$MARK_END" >> "$1"
}
first_file() { local f; for f in "$@"; do [ -f "$f" ] && { echo "$f"; return 0; }; done; return 1; }
lxqt_remove() {      # αφαιρεί την ενότητα του VoiceCommander από το globalkeyshortcuts.conf
  [ -f "$LXQT_CFG" ] || return 0
  awk 'BEGIN{RS="";ORS="\n\n"} !/voicecommander/' "$LXQT_CFG" > "$LXQT_CFG.tmp" && mv "$LXQT_CFG.tmp" "$LXQT_CFG"
}
# Το lxqt-globalkeysd ξαναγράφει το αρχείο του όταν κλείνει: σταματά πριν την αλλαγή, ξεκινά μετά.
lxqt_edit() {        # $1 = συνάρτηση που κάνει την αλλαγή
  local running=0
  if pgrep -u "$(id -u)" -x lxqt-globalkeysd >/dev/null 2>&1; then
    running=1; pkill -u "$(id -u)" -x lxqt-globalkeysd; sleep 1
  fi
  "$1"
  if [ $running = 1 ]; then (setsid lxqt-globalkeysd >/dev/null 2>&1 &); fi
}
CFGH="${XDG_CONFIG_HOME:-$HOME/.config}"
SWAY_CFG="$(first_file "$CFGH/sway/config" "$HOME/.sway/config" || true)"
I3_CFG="$(first_file "$CFGH/i3/config" "$HOME/.i3/config" || true)"
HYPR_CFG="$(first_file "$CFGH/hypr/hyprland.conf" || true)"
COSMIC_CFG="$CFGH/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom"
LXQT_CFG="$CFGH/lxqt/globalkeyshortcuts.conf"

# ======================================================================= uninstall
if [ "$UNINSTALL" = 1 ]; then
  say "Απεγκατάσταση VoiceCommander…"
  "$BIN/voicecommander" quit >/dev/null 2>&1 || true
  pkill -u "$(id -u)" -f "voicecommander/vc_tray.py" 2>/dev/null || true
  rm -rf "$PREFIX" "$BIN/voicecommander" "$APPS"/voicecommander*.desktop "$AUTOSTART/voicecommander.desktop"
  if have xfconf-query; then xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$SHORTCUT_X" -r 2>/dev/null || true; fi
  if have dconf; then
    dconf reset -f /org/cinnamon/desktop/keybindings/custom-keybindings/voicecommander/ 2>/dev/null || true
    dconf reset -f /org/mate/desktop/keybindings/voicecommander/ 2>/dev/null || true
  fi
  if have gsettings && grep -q org.gnome.settings-daemon.plugins.media-keys <<<"$(gsettings list-schemas 2>/dev/null)"; then
    base=org.gnome.settings-daemon.plugins.media-keys
    cur="$(gsettings get $base custom-keybindings)"
    new="$(printf '%s' "$cur" | sed "s#, '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/voicecommander/'##; s#'/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/voicecommander/',\? \?##")"
    [ "$new" = "[]" ] && new="@as []"
    [ "$new" != "$cur" ] && gsettings set $base custom-keybindings "$new" 2>/dev/null || true
  fi
  KW="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
  [ -n "$KW" ] && "$KW" --file kglobalshortcutsrc --group services --group voicecommander-toggle.desktop --key _launch --delete 2>/dev/null || true
  for f in "$SWAY_CFG" "$I3_CFG" "$HYPR_CFG"; do [ -n "$f" ] && wm_block_remove "$f"; done
  [ -f "$COSMIC_CFG" ] && sed -i '/voicecommander toggle/d' "$COSMIC_CFG"
  if [ -f "$LXQT_CFG" ] && grep -q voicecommander "$LXQT_CFG"; then lxqt_edit lxqt_remove; fi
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
[ -f "$SRC/VERSION" ] && install -m 644 "$SRC/VERSION" "$PREFIX/VERSION"
mkdir -p "$PREFIX/installer"
for f in install.sh install-gui.sh system-setup.sh voicecommander.py vc_tray.py VERSION; do
  [ -f "$SRC/$f" ] && [ "$SRC" != "$PREFIX/installer" ] && install -m 755 "$SRC/$f" "$PREFIX/installer/$f"
done
cat > "$BIN/voicecommander" <<EOF
#!/bin/sh
exec "$VPY" "$PREFIX/voicecommander.py" "\$@"
EOF
chmod +x "$BIN/voicecommander"
CMD="$BIN/voicecommander"

if [ -n "$LANG_OPT" ]; then
  "$VPY" - "$CONFIG" "$LANG_OPT" <<'EOF'
import json, os, sys
p, lang = sys.argv[1], sys.argv[2]
cfg = {}
try:
    cfg = json.load(open(p, encoding="utf-8"))
except Exception:
    pass
cfg["language"] = lang
os.makedirs(os.path.dirname(p), exist_ok=True)
json.dump(cfg, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
EOF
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
add_to_gvariant_list() {  # $1 = τρέχουσα λίστα, $2 = στοιχείο
  local cur="$1" item="$2"
  if grep -q "'$item'" <<<"$cur"; then printf '%s' "$cur"
  elif [ -z "$cur" ] || [ "$cur" = "@as []" ] || [ "$cur" = "[]" ]; then printf "['%s']" "$item"
  else printf "%s, '%s']" "${cur%]*}" "$item"; fi
}

MANUAL_SHORTCUT=""
SHORTCUT_MSG="Ctrl+Alt+V"
if [ "$SKIP_SHORTCUT" = 0 ]; then
  say "Ρύθμιση πλήκτρου συντόμευσης Ctrl+Alt+V…"
  sc_fail() { MANUAL_SHORTCUT=1; }   # αποτυχία συντόμευσης ≠ αποτυχία εγκατάστασης
  case "$DE" in
    *xfce*)
      xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$SHORTCUT_X" -n -t string -s "$CMD toggle" 2>/dev/null ||
        xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$SHORTCUT_X" -s "$CMD toggle" || sc_fail ;;
    *cinnamon*)
      p=/org/cinnamon/desktop/keybindings/custom-keybindings/voicecommander/
      dconf write ${p}name "'VoiceCommander'" || sc_fail
      dconf write ${p}command "'$CMD toggle'" || sc_fail
      dconf write ${p}binding "['$SHORTCUT_X']" || sc_fail
      dconf write /org/cinnamon/desktop/keybindings/custom-list \
        "$(add_to_gvariant_list "$(dconf read /org/cinnamon/desktop/keybindings/custom-list)" voicecommander)" || sc_fail ;;
    *mate*)
      p=/org/mate/desktop/keybindings/voicecommander/
      dconf write ${p}name "'VoiceCommander'" || sc_fail
      dconf write ${p}action "'$CMD toggle'" || sc_fail
      dconf write ${p}binding "'$SHORTCUT_X'" || sc_fail ;;
    *cosmic*)
      mkdir -p "$(dirname "$COSMIC_CFG")"
      [ -f "$COSMIC_CFG" ] && sed -i '/voicecommander toggle/d' "$COSMIC_CFG"
      "$VPY" - "$COSMIC_CFG" "    (modifiers: [Ctrl, Alt], key: \"v\"): Spawn(\"$CMD toggle\")," <<'PYEOF' || sc_fail
import os, sys
p, entry = sys.argv[1], sys.argv[2]
s = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
i = s.rfind("}")
if i < 0:
    s = "{\n" + entry + "\n}\n"
else:
    body = s[:i].rstrip()
    if not body.endswith(("{", ",")):
        body += ","
    s = body + "\n" + entry + "\n}\n"
open(p, "w", encoding="utf-8").write(s)
PYEOF
      ;;
    *lxqt*)
      mkdir -p "$(dirname "$LXQT_CFG")"
      lxqt_add() {
        lxqt_remove
        printf '[Control%%2BAlt%%2BV.%s]\nComment=VoiceCommander\nEnabled=true\nExec=%s, toggle\n\n' \
          "$((RANDOM + 1000))" "$CMD" >> "$LXQT_CFG"
      }
      lxqt_edit lxqt_add || sc_fail ;;
    *gnome*|*unity*|*budgie*|*pantheon*|*pop*)
      if have gsettings && grep -q org.gnome.settings-daemon.plugins.media-keys <<<"$(gsettings list-schemas 2>/dev/null)"; then
        base=org.gnome.settings-daemon.plugins.media-keys
        path=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/voicecommander/
        gsettings set $base custom-keybindings "$(add_to_gvariant_list "$(gsettings get $base custom-keybindings)" "$path")" || sc_fail
        gsettings set "$base.custom-keybinding:$path" name "VoiceCommander" || sc_fail
        gsettings set "$base.custom-keybinding:$path" command "$CMD toggle" || sc_fail
        gsettings set "$base.custom-keybinding:$path" binding "$SHORTCUT_X" || sc_fail
      else MANUAL_SHORTCUT=1; fi ;;
    *kde*|*plasma*)
      KW="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
      if [ -n "$KW" ]; then
        "$KW" --file kglobalshortcutsrc --group services --group voicecommander-toggle.desktop --key _launch "$SHORTCUT_KDE" || sc_fail
        NEED_RELOGIN=1
      else MANUAL_SHORTCUT=1; fi ;;
    *sway*)
      if [ -n "$SWAY_CFG" ]; then
        wm_block_add "$SWAY_CFG" "bindsym Ctrl+Mod1+v exec $CMD toggle"
        swaymsg reload >/dev/null 2>&1 || true
      else MANUAL_SHORTCUT=1; SHORTCUT_MSG="Sway (~/.config/sway/config): bindsym Ctrl+Mod1+v exec $CMD toggle"; fi ;;
    *hyprland*)
      if [ -n "$HYPR_CFG" ]; then
        wm_block_add "$HYPR_CFG" "bind = CTRL ALT, V, exec, $CMD toggle"
      else MANUAL_SHORTCUT=1; SHORTCUT_MSG="Hyprland (~/.config/hypr/hyprland.conf): bind = CTRL ALT, V, exec, $CMD toggle"; fi ;;
    *i3*)
      if [ -n "$I3_CFG" ]; then
        wm_block_add "$I3_CFG" "bindsym Ctrl+Mod1+v exec --no-startup-id $CMD toggle"
        i3-msg reload >/dev/null 2>&1 || true
      else MANUAL_SHORTCUT=1; SHORTCUT_MSG="i3 (~/.config/i3/config): bindsym Ctrl+Mod1+v exec --no-startup-id $CMD toggle"; fi ;;
    *) MANUAL_SHORTCUT=1 ;;
  esac
  [ -n "$MANUAL_SHORTCUT" ] && warn "Ορίστε χειροκίνητα συντόμευση → $CMD toggle  ($SHORTCUT_MSG)"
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
   • Ctrl+Alt+V → μιλήστε → Ctrl+Alt+V: το κείμενο γράφεται στο ενεργό παράθυρο.
   • Διάγνωση: voicecommander doctor · Ρυθμίσεις: ~/.config/voicecommander/config.json
   • Ενημέρωση/Απεγκατάσταση: από το μενού εφαρμογών ή ./install.sh --uninstall
EOF
fi
exit 0
