#!/usr/bin/env bash
# VoiceCommander — πλήκτρο συντόμευσης για έναρξη/τέλος υπαγόρευσης, σε κάθε επιφάνεια εργασίας.
#   vc_shortcut.sh                 δείχνει την τρέχουσα συντόμευση
#   vc_shortcut.sh set <πλήκτρα>   ορίζει συντόμευση, π.χ. F9 · Pause · Ctrl+Alt+V · Super+Z
#   vc_shortcut.sh choose          παράθυρο ρύθμισης (πατάτε το πλήκτρο) και ορισμός
#   vc_shortcut.sh ask             μόνο το παράθυρο επιλογής· τυπώνει τα πλήκτρα (για τον installer)
#   vc_shortcut.sh check <πλήκτρα> ελέγχει/κανονικοποιεί, χωρίς αλλαγές
#   vc_shortcut.sh remove          αφαιρεί τη συντόμευση
# Περιβάλλον: VC_CMD (η εντολή voicecommander), VC_DRY_RUN=1 (μόνο εμφάνιση των αλλαγών).
# Έξοδος «MANUAL: …» όταν η συντόμευση πρέπει να οριστεί με το χέρι.
set -uo pipefail

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
CFGH="${XDG_CONFIG_HOME:-$HOME/.config}"
STATE="$CFGH/voicecommander/shortcut"
DEFAULT_KEY="Ctrl+Alt+V"
DE="$(printf '%s' "${XDG_CURRENT_DESKTOP:-${DESKTOP_SESSION:-}}" | tr '[:upper:]' '[:lower:]')"
DRY="${VC_DRY_RUN:-0}"
have() { command -v "$1" >/dev/null 2>&1; }
x() { if [ "$DRY" = 1 ]; then printf '    [dry-run] %q' "$1"; shift; printf ' %q' "$@"; echo; else "$@"; fi; }

state_get() { [ -f "$STATE" ] && sed -n "s/^$1=//p" "$STATE" | tail -1; }
CMD="${VC_CMD:-$(state_get cmd)}"
[ -n "$CMD" ] || CMD="$(command -v voicecommander || echo "$HOME/.local/bin/voicecommander")"

# ------------------------------------------------------------------ ανάλυση πλήκτρων
# Κανονική μορφή: [Ctrl+][Alt+][Shift+][Super+]Πλήκτρο. Πλήκτρα: A–Z, 0–9, F1–F24, Pause, Insert,
# Space, ScrollLock, Menu, Home, End, PageUp, PageDown. Γράμματα, αριθμοί, Space κ.λπ. χρειάζονται
# Ctrl, Alt ή Super, για να μη χαθούν από την πληκτρολόγηση.
MODS=(); KEY=""
parse() {
  local spec="$1" tok low m c=0 a=0 s=0 w=0
  MODS=(); KEY=""
  spec="${spec// /}"
  [ -n "$spec" ] || return 1
  local IFS='+'
  # shellcheck disable=SC2206
  local parts=($spec)
  local n=${#parts[@]} i
  for ((i = 0; i < n; i++)); do
    tok="${parts[$i]}"; low="$(printf '%s' "$tok" | tr '[:upper:]' '[:lower:]')"
    if [ $i -lt $((n - 1)) ]; then
      case "$low" in
        ctrl|control|primary|ctl) c=1 ;;
        alt|mod1|option) a=1 ;;
        shift) s=1 ;;
        super|meta|win|windows|mod4|logo|cmd) w=1 ;;
        *) return 1 ;;
      esac
      continue
    fi
    case "$low" in
      [a-z]) KEY="$(printf '%s' "$low" | tr '[:lower:]' '[:upper:]')" ;;
      [0-9]) KEY="$low" ;;
      f[1-9]|f1[0-9]|f2[0-4]) KEY="F${low#f}" ;;
      pause|break) KEY=Pause ;;
      insert|ins) KEY=Insert ;;
      space|spacebar) KEY=Space ;;
      scrolllock|scroll_lock|scroll) KEY=ScrollLock ;;
      menu|apps) KEY=Menu ;;
      home) KEY=Home ;; end) KEY=End ;;
      pageup|pgup|prior) KEY=PageUp ;; pagedown|pgdn|next) KEY=PageDown ;;
      *) return 1 ;;
    esac
  done
  [ -n "$KEY" ] || return 1
  [ $c = 1 ] && MODS+=(Ctrl); [ $a = 1 ] && MODS+=(Alt); [ $s = 1 ] && MODS+=(Shift); [ $w = 1 ] && MODS+=(Super)
  case "$KEY" in
    F*|Pause|ScrollLock|Menu) ;;
    *) [ $c = 1 ] || [ $a = 1 ] || [ $w = 1 ] || return 2 ;;
  esac
  return 0
}
canon() { local IFS='+'; printf '%s' "${MODS[*]:+${MODS[*]}+}$KEY"; }
has_mod() { local m; for m in "${MODS[@]}"; do [ "$m" = "$1" ] && return 0; done; return 1; }

# Ονόματα πλήκτρων (X keysym) για GNOME/XFCE/Cinnamon/MATE/sway/i3/Hyprland/COSMIC
keysym() {
  case "$KEY" in
    [A-Z]) printf '%s' "$KEY" | tr '[:upper:]' '[:lower:]' ;;
    Space) echo space ;; ScrollLock) echo Scroll_Lock ;; PageUp) echo Prior ;; PageDown) echo Next ;;
    *) echo "$KEY" ;;
  esac
}
# Qt (KDE, LXQt)
qtkey() { case "$KEY" in Insert) echo Ins ;; PageUp) echo PgUp ;; PageDown) echo PgDown ;; *) echo "$KEY" ;; esac; }

fmt_gtk() {   # $1 = όνομα Super (Super ή Mod4)
  local out="" m
  for m in "${MODS[@]}"; do
    case "$m" in Ctrl) out+="<Primary>" ;; Alt) out+="<Alt>" ;; Shift) out+="<Shift>" ;; Super) out+="<${1:-Super}>" ;; esac
  done
  printf '%s%s' "$out" "$(keysym)"
}
fmt_qt() {    # $1 = Ctrl ή Control
  local out="" m
  for m in "${MODS[@]}"; do
    case "$m" in Ctrl) out+="${1:-Ctrl}+" ;; Alt) out+="Alt+" ;; Shift) out+="Shift+" ;; Super) out+="Meta+" ;; esac
  done
  printf '%s%s' "$out" "$(qtkey)"
}
fmt_sway() {
  local out="" m
  for m in "${MODS[@]}"; do
    case "$m" in Ctrl) out+="Ctrl+" ;; Alt) out+="Mod1+" ;; Shift) out+="Shift+" ;; Super) out+="Mod4+" ;; esac
  done
  printf '%s%s' "$out" "$(keysym)"
}
fmt_hypr() {
  local out=() m
  for m in "${MODS[@]}"; do
    case "$m" in Ctrl) out+=(CTRL) ;; Alt) out+=(ALT) ;; Shift) out+=(SHIFT) ;; Super) out+=(SUPER) ;; esac
  done
  printf '%s, %s' "${out[*]}" "$(keysym)"
}
fmt_cosmic() {
  local out=() m
  for m in "${MODS[@]}"; do out+=("$m"); done
  local IFS=', '
  printf '(modifiers: [%s], key: "%s")' "${out[*]}" "$(keysym)"
}

# ------------------------------------------------------------------ βοηθητικά αρχείων ρυθμίσεων
MARK_BEGIN="# >>> voicecommander >>>"; MARK_END="# <<< voicecommander <<<"
wm_block_remove() {
  if [ -f "$1" ] && grep -qF "$MARK_BEGIN" "$1"; then
    x sed -i --follow-symlinks "\|^$MARK_BEGIN\$|,\|^$MARK_END\$|d" "$1"
  fi
  return 0
}
wm_block_add() {
  wm_block_remove "$1"
  [ "$DRY" = 1 ] && { echo "    [dry-run] $1 += $2"; return 0; }
  sed -i --follow-symlinks -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$1"
  printf '\n%s\n%s\n%s\n' "$MARK_BEGIN" "$2" "$MARK_END" >> "$1"
}
first_file() { local f; for f in "$@"; do [ -f "$f" ] && { echo "$f"; return 0; }; done; return 1; }
SWAY_CFG="$(first_file "$CFGH/sway/config" "$HOME/.sway/config" || true)"
I3_CFG="$(first_file "$CFGH/i3/config" "$HOME/.i3/config" || true)"
HYPR_CFG="$(first_file "$CFGH/hypr/hyprland.conf" || true)"
COSMIC_CFG="$CFGH/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom"
LXQT_CFG="$CFGH/lxqt/globalkeyshortcuts.conf"
GNOME_BASE=org.gnome.settings-daemon.plugins.media-keys
GNOME_PATH=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/voicecommander/

add_to_gvariant_list() {  # $1 = τρέχουσα λίστα, $2 = στοιχείο
  local cur="$1" item="$2"
  if grep -q "'$item'" <<<"$cur"; then printf '%s' "$cur"
  elif [ -z "$cur" ] || [ "$cur" = "@as []" ] || [ "$cur" = "[]" ]; then printf "['%s']" "$item"
  else printf "%s, '%s']" "${cur%]*}" "$item"; fi
}
lxqt_remove() {
  [ -f "$LXQT_CFG" ] || return 0
  awk -v c="$CMD, toggle" 'BEGIN{RS="";ORS="\n\n"} !(tolower($0) ~ /voicecommander/ || index($0, c))' "$LXQT_CFG" \
    > "$LXQT_CFG.tmp" && mv "$LXQT_CFG.tmp" "$LXQT_CFG"
}
# Το lxqt-globalkeysd ξαναγράφει το αρχείο του όταν κλείνει: σταματά πριν την αλλαγή, ξεκινά μετά.
lxqt_edit() {
  [ "$DRY" = 1 ] && { echo "    [dry-run] lxqt: $1"; return 0; }
  local running=0
  if pgrep -u "$(id -u)" -x lxqt-globalkeysd >/dev/null 2>&1; then
    running=1; pkill -u "$(id -u)" -x lxqt-globalkeysd; sleep 1
  fi
  "$1"
  if [ $running = 1 ]; then (setsid lxqt-globalkeysd >/dev/null 2>&1 &); fi
}
xfce_remove() {   # κάθε συντόμευση XFCE που εκτελεί το voicecommander, όποιο κι αν είναι το πλήκτρο
  have xfconf-query || return 0
  local p
  while IFS= read -r p; do
    [ -n "$p" ] && x xfconf-query -c xfce4-keyboard-shortcuts -p "$p" -r
  done < <(xfconf-query -c xfce4-keyboard-shortcuts -l -v 2>/dev/null |
           awk -v c="$CMD toggle" '/voicecommander toggle/ || index($0, c) {print $1}')
  return 0
}
cosmic_remove() {
  [ -f "$COSMIC_CFG" ] || return 0
  [ "$DRY" = 1 ] && { echo "    [dry-run] cosmic: αφαίρεση"; return 0; }
  awk -v c="\"$CMD toggle\"" '!(/voicecommander toggle/ || index($0, c))' "$COSMIC_CFG" > "$COSMIC_CFG.tmp" &&
    mv "$COSMIC_CFG.tmp" "$COSMIC_CFG"
}
gnome_ok() { have gsettings && grep -q "$GNOME_BASE" <<<"$(gsettings list-schemas 2>/dev/null)"; }

# ------------------------------------------------------------------ αφαίρεση (όλες οι επιφάνειες)
remove_all() {
  xfce_remove
  if have dconf; then
    x dconf reset -f /org/cinnamon/desktop/keybindings/custom-keybindings/voicecommander/ 2>/dev/null
    x dconf reset -f /org/mate/desktop/keybindings/voicecommander/ 2>/dev/null
  fi
  if gnome_ok; then
    local cur new
    cur="$(gsettings get $GNOME_BASE custom-keybindings)"
    new="$(printf '%s' "$cur" | sed "s#, '$GNOME_PATH'##; s#'$GNOME_PATH',\? \?##")"
    [ "$new" = "[]" ] && new="@as []"
    [ "$new" != "$cur" ] && x gsettings set $GNOME_BASE custom-keybindings "$new" 2>/dev/null
    x gsettings reset-recursively "$GNOME_BASE.custom-keybinding:$GNOME_PATH" 2>/dev/null
  fi
  local KW; KW="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
  [ -n "$KW" ] && x "$KW" --file kglobalshortcutsrc --group services --group voicecommander-toggle.desktop --key _launch --delete 2>/dev/null
  local f; for f in "$SWAY_CFG" "$I3_CFG" "$HYPR_CFG"; do [ -n "$f" ] && wm_block_remove "$f"; done
  cosmic_remove
  if [ -f "$LXQT_CFG" ] && grep -qiF -e voicecommander -e "$CMD, toggle" "$LXQT_CFG"; then lxqt_edit lxqt_remove; fi
  return 0
}

# ------------------------------------------------------------------ ορισμός
RELOGIN=0
set_shortcut() {   # → 0 ok, 1 χειροκίνητα (τυπώνει MANUAL: …)
  local fail=0 manual="" p
  sc_fail() { fail=1; }
  case "$DE" in
    *xfce*)
      xfce_remove
      have xfconf-query || sc_fail
      [ $fail = 0 ] && { x xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$(fmt_gtk)" -n -t string -s "$CMD toggle" 2>/dev/null ||
        x xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$(fmt_gtk)" -s "$CMD toggle" || sc_fail; } ;;
    *cinnamon*)
      p=/org/cinnamon/desktop/keybindings/custom-keybindings/voicecommander/
      x dconf write ${p}name "'VoiceCommander'" || sc_fail
      x dconf write ${p}command "'$CMD toggle'" || sc_fail
      x dconf write ${p}binding "['$(fmt_gtk)']" || sc_fail
      x dconf write /org/cinnamon/desktop/keybindings/custom-list \
        "$(add_to_gvariant_list "$(dconf read /org/cinnamon/desktop/keybindings/custom-list)" voicecommander)" || sc_fail ;;
    *mate*)
      p=/org/mate/desktop/keybindings/voicecommander/
      x dconf write ${p}name "'VoiceCommander'" || sc_fail
      x dconf write ${p}action "'$CMD toggle'" || sc_fail
      x dconf write ${p}binding "'$(fmt_gtk Mod4)'" || sc_fail ;;
    *cosmic*)
      local py; py="$(command -v python3 || echo "$HERE/venv/bin/python")"
      [ "$DRY" = 1 ] && { echo "    [dry-run] cosmic: $(fmt_cosmic)"; return 0; }
      mkdir -p "$(dirname "$COSMIC_CFG")"
      cosmic_remove
      "$py" - "$COSMIC_CFG" "    $(fmt_cosmic): Spawn(\"$CMD toggle\")," <<'PYEOF' || sc_fail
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
        printf '[%s.%s]\nComment=VoiceCommander\nEnabled=true\nExec=%s, toggle\n\n' \
          "$(fmt_qt Control | sed 's/+/%2B/g')" "$((RANDOM + 1000))" "$CMD" >> "$LXQT_CFG"
      }
      lxqt_edit lxqt_add || sc_fail ;;
    *gnome*|*unity*|*budgie*|*pantheon*|*pop*)
      if gnome_ok; then
        x gsettings set $GNOME_BASE custom-keybindings \
          "$(add_to_gvariant_list "$(gsettings get $GNOME_BASE custom-keybindings)" "$GNOME_PATH")" || sc_fail
        x gsettings set "$GNOME_BASE.custom-keybinding:$GNOME_PATH" name "VoiceCommander" || sc_fail
        x gsettings set "$GNOME_BASE.custom-keybinding:$GNOME_PATH" command "$CMD toggle" || sc_fail
        x gsettings set "$GNOME_BASE.custom-keybinding:$GNOME_PATH" binding "$(fmt_gtk)" || sc_fail
      else fail=1; fi ;;
    *kde*|*plasma*)
      local KW; KW="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
      if [ -n "$KW" ]; then
        x "$KW" --file kglobalshortcutsrc --group services --group voicecommander-toggle.desktop --key _launch "$(fmt_qt)" || sc_fail
        RELOGIN=1
      else fail=1; fi ;;
    *sway*)
      if [ -n "$SWAY_CFG" ]; then
        wm_block_add "$SWAY_CFG" "bindsym $(fmt_sway) exec $CMD toggle"
        x swaymsg reload >/dev/null 2>&1
      else fail=1; manual="Sway (~/.config/sway/config): bindsym $(fmt_sway) exec $CMD toggle"; fi ;;
    *hyprland*)
      if [ -n "$HYPR_CFG" ]; then
        wm_block_add "$HYPR_CFG" "bind = $(fmt_hypr), exec, $CMD toggle"
      else fail=1; manual="Hyprland (~/.config/hypr/hyprland.conf): bind = $(fmt_hypr), exec, $CMD toggle"; fi ;;
    *i3*)
      if [ -n "$I3_CFG" ]; then
        wm_block_add "$I3_CFG" "bindsym $(fmt_sway) exec --no-startup-id $CMD toggle"
        x i3-msg reload >/dev/null 2>&1
      else fail=1; manual="i3 (~/.config/i3/config): bindsym $(fmt_sway) exec --no-startup-id $CMD toggle"; fi ;;
    *) fail=1 ;;
  esac
  if [ $fail = 1 ]; then
    echo "MANUAL: ${manual:-$(canon) → $CMD toggle}"
    return 1
  fi
  return 0
}

save_state() {
  [ "$DRY" = 1 ] && return 0
  mkdir -p "$(dirname "$STATE")"
  printf 'key=%s\ncmd=%s\n' "$1" "$CMD" > "$STATE"
}

# ------------------------------------------------------------------ παράθυρο επιλογής
UI=""
case "$DE" in *kde*|*plasma*|*lxqt*) have kdialog && UI=kdialog ;; esac
[ -z "$UI" ] && have zenity && UI=zenity
[ -z "$UI" ] && have kdialog && UI=kdialog
TITLE="VoiceCommander — Πλήκτρο συντόμευσης"
d_error() { if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --error "$1"
            elif [ "$UI" = zenity ]; then zenity --error --title="$TITLE" --width=420 --text="$1"; else echo "$1" >&2; fi; }
d_info()  { if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --msgbox "$1"
            elif [ "$UI" = zenity ]; then zenity --info --title="$TITLE" --width=420 --text="$1"; else echo "$1"; fi; }

# Παράθυρο GTK (vc_shortcut_gui.py) με σύλληψη πλήκτρου· αλλιώς zenity/kdialog/τερματικό.
GUI_PY=""
gui_py() {
  [ -f "$HERE/vc_shortcut_gui.py" ] && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] || return 1
  local py
  for py in /usr/bin/python3 /usr/local/bin/python3 "$(command -v python3)"; do
    [ -n "$py" ] && [ -x "$py" ] || continue
    env -u LD_LIBRARY_PATH -u VIRTUAL_ENV "$py" -c "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk" \
      >/dev/null 2>&1 && { GUI_PY="$py"; return 0; }
  done
  return 1
}
run_gui() { VC_CMD="$CMD" env -u LD_LIBRARY_PATH -u VIRTUAL_ENV "$GUI_PY" "$HERE/vc_shortcut_gui.py" "$@"; }

ask() {   # τυπώνει τα επιλεγμένα πλήκτρα (κανονική μορφή)· 1 = άκυρο
  if [ "${VC_NO_GUI:-0}" != 1 ] && gui_py; then run_gui --ask; return; fi
  local cur choice spec
  cur="$(state_get key)"; cur="${cur:-$DEFAULT_KEY}"
  local presets=(
    F9 "F9 — ένα πλήκτρο (προτείνεται)"
    F8 "F8 — ένα πλήκτρο"
    Pause "Pause/Break — ένα πλήκτρο, αν το έχει το πληκτρολόγιο"
    ScrollLock "Scroll Lock — ένα πλήκτρο, αν το έχει το πληκτρολόγιο"
    Ctrl+Alt+V "Ctrl+Alt+V"
    custom "Άλλο… (γράψτε τον συνδυασμό)"
  )
  local text="Ποιο πλήκτρο θα ξεκινά/σταματά την υπαγόρευση;
Τρέχον: $cur

Ένα πλήκτρο δεν θα φτάνει πια στις εφαρμογές (π.χ. το F9 στο mc ή στο htop)."
  while :; do
    local args=() i on
    for ((i = 0; i < ${#presets[@]}; i += 2)); do
      on=off; [ "${presets[$i]}" = "$cur" ] && on=on
      args+=("${presets[$i]}" "${presets[$((i + 1))]}" "$on")
    done
    case "$UI" in
      kdialog) choice="$(kdialog --title "$TITLE" --radiolist "$text" "${args[@]}")" || return 1 ;;
      zenity)
        local zargs=()
        for ((i = 0; i < ${#args[@]}; i += 3)); do
          zargs+=("$([ "${args[$((i + 2))]}" = on ] && echo TRUE || echo FALSE)" "${args[$i]}" "${args[$((i + 1))]}")
        done
        choice="$(zenity --list --radiolist --title="$TITLE" --text="$text" --width=520 --height=380 \
          --ok-label="Επιλογή" --cancel-label="Άκυρο" --column="" --column="id" --column="Πλήκτρο" \
          --hide-column=2 --print-column=2 "${zargs[@]}")" || return 1 ;;
      *)
        [ -t 0 ] || { echo "Χρειάζεται zenity ή kdialog (ή τερματικό)" >&2; return 1; }
        printf '%s\n' "$text" >&2
        read -rp "Πλήκτρα (π.χ. F9, Pause, Ctrl+Alt+V) [$cur]: " choice || return 1
        choice="${choice:-$cur}" ;;
    esac
    [ -n "$choice" ] || return 1
    spec="$choice"
    if [ "$choice" = custom ]; then
      local hint="Γράψτε τον συνδυασμό, π.χ.:  F10   Ctrl+Alt+Space   Super+Z   Alt+Shift+D

Πλήκτροι τροποποίησης: Ctrl, Alt, Shift, Super
Πλήκτρα: A–Z, 0–9, F1–F24, Pause, Insert, Space, ScrollLock, Menu, Home, End, PageUp, PageDown"
      if [ "$UI" = kdialog ]; then spec="$(kdialog --title "$TITLE" --inputbox "$hint" "$cur")" || continue
      else spec="$(zenity --entry --title="$TITLE" --width=520 --text="$hint" --entry-text="$cur")" || continue; fi
    fi
    parse "$spec"
    case $? in
      0) canon; echo; return 0 ;;
      2) d_error "Το «$spec» θα έπιανε απλή πληκτρολόγηση.
Προσθέστε Ctrl, Alt ή Super (π.χ. Ctrl+Alt+${KEY}) ή διαλέξτε πλήκτρο F1–F24 / Pause." ;;
      *) d_error "Δεν αναγνωρίστηκε ο συνδυασμός «$spec»." ;;
    esac
    [ "$UI" = "" ] && return 1
  done
}

apply() {   # $1 = πλήκτρα
  parse "$1"
  case $? in
    0) ;;
    2) echo "Το «$1» χρειάζεται Ctrl, Alt ή Super (ή πλήκτρο F1–F24 / Pause)." >&2; return 2 ;;
    *) echo "Μη έγκυρος συνδυασμός: «$1» (π.χ. F9, Pause, Ctrl+Alt+V, Super+Z)" >&2; return 2 ;;
  esac
  local key; key="$(canon)"
  remove_all
  local rc=0
  set_shortcut || rc=1
  save_state "$key"
  [ $rc = 0 ] && echo "Συντόμευση: $key"
  [ $RELOGIN = 1 ] && echo "RELOGIN: η νέα συντόμευση του KDE ενεργοποιείται μετά από αποσύνδεση/σύνδεση."
  return $rc
}

# ------------------------------------------------------------------ κύριο
case "${1:-show}" in
  show)
    if [ -f "$STATE" ] && grep -q '^key=$' "$STATE"; then echo "—"; else k="$(state_get key)"; echo "${k:-$DEFAULT_KEY}"; fi ;;
  check) parse "${2:-}"; r=$?; [ $r = 0 ] && { canon; echo; }; exit $r ;;
  set) apply "${2:-$DEFAULT_KEY}" ;;
  ask) ask ;;
  choose)
    if [ "${VC_NO_GUI:-0}" != 1 ] && gui_py; then run_gui; exit; fi
    k="$(ask)" || exit 1
    res="$(apply "$k" 2>&1)"; rc=$?
    if [ $rc = 0 ]; then
      msg="Η υπαγόρευση ξεκινά/σταματά πλέον με: $k"
      grep -q RELOGIN <<<"$res" && msg="$msg

Στο KDE ενεργοποιείται μετά από αποσύνδεση/σύνδεση."
      d_info "$msg"
    else
      d_error "Η συντόμευση δεν ορίστηκε αυτόματα σε αυτή την επιφάνεια εργασίας.
Ορίστε την από τις ρυθμίσεις πληκτρολογίου:
$(sed -n 's/^MANUAL: //p' <<<"$res")"
    fi
    exit $rc ;;
  remove) remove_all; save_state "" ;;
  -h|--help|help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) echo "Άγνωστη ενέργεια: $1 (show|set|choose|ask|check|remove)" >&2; exit 1 ;;
esac
