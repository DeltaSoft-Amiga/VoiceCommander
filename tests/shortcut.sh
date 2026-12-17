#!/usr/bin/env bash
# Δοκιμή του vc_shortcut.sh: ανάλυση πλήκτρων και εγγραφή στα αρχεία ρυθμίσεων (σε προσωρινό φάκελο).
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SC="$HERE/vc_shortcut.sh"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
export XDG_CONFIG_HOME="$T/cfg" VC_CMD=/opt/vc/voicecommander
# Ψεύτικα εργαλεία επιφάνειας: το τεστ δεν αγγίζει ποτέ τις πραγματικές ρυθμίσεις.
mkdir -p "$T/bin"
for t in xfconf-query dconf gsettings kwriteconfig5 kwriteconfig6 swaymsg i3-msg pgrep pkill; do
  printf '#!/bin/sh\nexit 0\n' > "$T/bin/$t"; chmod +x "$T/bin/$t"
done
export PATH="$T/bin:$PATH"
fail=0
ok()  { echo "✔ $1"; }
bad() { echo "✘ $1"; fail=1; }

# --- ανάλυση
while IFS='|' read -r in want; do
  got="$(bash "$SC" check "$in" 2>/dev/null)"; rc=$?
  if [ "$want" = ERR ]; then [ $rc != 0 ] && ok "check '$in' → απορρίπτεται" || bad "check '$in' έπρεπε να απορριφθεί (πήρε $got)"
  else [ "$got" = "$want" ] && ok "check '$in' → $got" || bad "check '$in' → '$got' (αναμενόταν $want)"; fi
done <<'EOF'
F9|F9
f12|F12
pause|Pause
ctrl+alt+v|Ctrl+Alt+V
Win+Ins|Super+Insert
alt + shift + d|Alt+Shift+D
v|ERR
shift+v|ERR
Space|ERR
Ctrl+Foo|ERR
EOF

# --- εγγραφή: sway, Hyprland, i3, COSMIC, LXQt
mkdir -p "$T/cfg/sway" "$T/cfg/hypr" "$T/cfg/i3" "$T/cfg/lxqt"
echo "# sway" > "$T/cfg/sway/config"; echo "# hypr" > "$T/cfg/hypr/hyprland.conf"; echo "# i3" > "$T/cfg/i3/config"
printf '[Control%%2BAlt%%2BT.1]\nComment=Terminal\nEnabled=true\nExec=qterminal\n\n' > "$T/cfg/lxqt/globalkeyshortcuts.conf"
expect() {  # $1 = επιφάνεια, $2 = πλήκτρα, $3 = αρχείο, $4 = αναμενόμενο κείμενο
  XDG_CURRENT_DESKTOP="$1" bash "$SC" set Ctrl+Alt+V >/dev/null 2>&1
  XDG_CURRENT_DESKTOP="$1" bash "$SC" set "$2" >/dev/null 2>&1
  local n; n="$(grep -cF -- "$4" "$T/cfg/$3")"
  if [ "$n" = 1 ] && [ "$(grep -c 'voicecommander toggle\|VoiceCommander' "$T/cfg/$3")" = 1 ]; then ok "$1: $4"
  else bad "$1: $4"; cat "$T/cfg/$3"; fi
}
expect sway Super+F9 sway/config "bindsym Mod4+F9 exec /opt/vc/voicecommander toggle"
expect Hyprland F9 hypr/hyprland.conf "bind = , F9, exec, /opt/vc/voicecommander toggle"
expect i3 Ctrl+Alt+Space i3/config "bindsym Ctrl+Mod1+space exec --no-startup-id /opt/vc/voicecommander toggle"
expect COSMIC Alt+Shift+D cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom \
  '(modifiers: [Alt,Shift], key: "d"): Spawn("/opt/vc/voicecommander toggle"),'
expect LXQt Pause lxqt/globalkeyshortcuts.conf "[Pause."
[ "$(bash "$SC" show)" = Pause ] && ok "show → Pause" || bad "show"

bash "$SC" remove >/dev/null 2>&1
if grep -rq "voicecommander toggle\|VoiceCommander" "$T/cfg/sway" "$T/cfg/hypr" "$T/cfg/i3" "$T/cfg/lxqt" "$T/cfg/cosmic"; then
  bad "remove: έμειναν εγγραφές"
else ok "remove: όλα καθαρά"; fi
grep -q "Exec=qterminal" "$T/cfg/lxqt/globalkeyshortcuts.conf" && ok "LXQt: οι άλλες συντομεύσεις έμειναν" || bad "LXQt: χάθηκαν άλλες συντομεύσεις"
[ "$(bash "$SC" show)" = "—" ] && ok "show μετά το remove → —" || bad "show μετά το remove"
exit $fail
