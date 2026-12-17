#!/usr/bin/env bash
# VoiceCommander — γραφικός οδηγός εγκατάστασης.
# Χρησιμοποιεί kdialog (KDE) ή zenity (GNOME, XFCE, Cinnamon, MATE, Budgie…).
# Αν δεν υπάρχει κανένα, ανοίγει τερματικό με την εγκατάσταση κειμένου.
#   install-gui.sh               εγκατάσταση / ενημέρωση
#   install-gui.sh --uninstall   απεγκατάσταση
set -uo pipefail

SRC="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
SELF="$SRC/$(basename "${BASH_SOURCE[0]}")"
TITLE="VoiceCommander — Εγκατάσταση"
LOG="${XDG_STATE_HOME:-$HOME/.local/state}/voicecommander/install.log"
have() { command -v "$1" >/dev/null 2>&1; }
DE="$(printf '%s' "${XDG_CURRENT_DESKTOP:-${DESKTOP_SESSION:-}}" | tr '[:upper:]' '[:lower:]')"

# ---------------------------------------------------------------- επιλογή εργαλείου διαλόγων
UI=""
case "$DE" in *kde*|*plasma*|*lxqt*) have kdialog && UI=kdialog ;; esac
[ -z "$UI" ] && have zenity && UI=zenity
[ -z "$UI" ] && have kdialog && UI=kdialog

# ---------------------------------------------------------------- κωδικός για sudo (SUDO_ASKPASS)
if [ "${1:-}" = "--askpass" ]; then
  if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --password "Κωδικός διαχειριστή (sudo) για την εγκατάσταση πακέτων:"
  else zenity --password --title="$TITLE"; fi
  exit $?
fi

# ---------------------------------------------------------------- χωρίς εργαλείο διαλόγων → τερματικό
if [ -z "$UI" ]; then
  CMDLINE="'$SRC/install.sh' $*; echo; read -rp 'Πατήστε Enter για κλείσιμο…' _"
  for term in x-terminal-emulator gnome-terminal konsole xfce4-terminal mate-terminal tilix kitty alacritty \
              foot wezterm lxterminal qterminal xterm; do
    if have "$term"; then
      case "$term" in
        gnome-terminal) exec gnome-terminal -- bash -c "$CMDLINE" ;;
        *)              exec "$term" -e bash -c "$CMDLINE" ;;
      esac
    fi
  done
  echo "Δεν βρέθηκε zenity, kdialog ή τερματικό. Τρέξτε: $SRC/install.sh" >&2
  exit 1
fi

# ---------------------------------------------------------------- βοηθητικά διαλόγων
info()  { if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --msgbox "$1"
          else zenity --info --title="$TITLE" --width=480 --ok-label="Εντάξει" --text="$1"; fi; }
error() { if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --error "$1"
          else zenity --error --title="$TITLE" --width=480 --text="$1"; fi; }
ask()   { if [ "$UI" = kdialog ]; then kdialog --title "$TITLE" --yesno "$1" --yes-label "${2:-Ναι}" --no-label "${3:-Όχι}"
          else zenity --question --title="$TITLE" --width=480 --text="$1" --ok-label="${2:-Ναι}" --cancel-label="${3:-Όχι}"; fi; }
showlog() {
  if [ "$UI" = kdialog ]; then kdialog --title "$TITLE — αναφορά" --textbox "$1" 760 520
  else zenity --text-info --title="$TITLE — αναφορά" --width=760 --height=520 --filename="$1"; fi
}

# checklist: ορίσματα σε τριάδες  id  "ετικέτα"  on|off   → τυπώνει τα επιλεγμένα id (ένα ανά γραμμή)
checklist() {
  local text="$1"; shift
  if [ "$UI" = kdialog ]; then
    kdialog --title "$TITLE" --separate-output --checklist "$text" "$@"
  else
    local args=()
    while [ $# -ge 3 ]; do
      args+=("$([ "$3" = on ] && echo TRUE || echo FALSE)" "$1" "$2"); shift 3
    done
    zenity --list --checklist --title="$TITLE" --text="$text" --width=560 --height=360 \
      --ok-label="Συνέχεια" --cancel-label="Άκυρο" \
      --column="" --column="id" --column="Επιλογή" --hide-column=2 --print-column=2 --separator=$'\n' \
      "${args[@]}"
  fi
}
# radiolist: ίδια σύνταξη, επιστρέφει ένα id
radiolist() {
  local text="$1"; shift
  if [ "$UI" = kdialog ]; then
    kdialog --title "$TITLE" --radiolist "$text" "$@"
  else
    local args=()
    while [ $# -ge 3 ]; do
      args+=("$([ "$3" = on ] && echo TRUE || echo FALSE)" "$1" "$2"); shift 3
    done
    zenity --list --radiolist --title="$TITLE" --text="$text" --width=480 --height=300 \
      --ok-label="Συνέχεια" --cancel-label="Άκυρο" \
      --column="" --column="id" --column="Επιλογή" --hide-column=2 --print-column=2 "${args[@]}"
  fi
}

# progress: διαβάζει γραμμές «==> μήνυμα» από stdin και τις δείχνει ως κατάσταση
progress() {
  if [ "$UI" = zenity ]; then
    sed -u -n 's/^==> \(.*\)$/# \1/p' | zenity --progress --pulsate --auto-close --no-cancel \
      --title="$TITLE" --width=520 --text="Προετοιμασία…"
  else
    local q ref line
    q="$(command -v qdbus6 || command -v qdbus-qt6 || command -v qdbus || command -v qdbus-qt5 || true)"
    if [ -n "$q" ] && ref="$(kdialog --title "$TITLE" --progressbar "Προετοιμασία…" 0)"; then
      # shellcheck disable=SC2086
      while IFS= read -r line; do
        case "$line" in "==> "*) $q $ref setLabelText "${line#==> }" >/dev/null 2>&1 ;; esac
      done
      # shellcheck disable=SC2086
      $q $ref close >/dev/null 2>&1
    else
      kdialog --title "$TITLE" --passivepopup "Η εγκατάσταση εκτελείται… παρακαλώ περιμένετε." 10 &
      cat >/dev/null
    fi
  fi
}

run_installer() {   # ορίσματα → install.sh· αποτέλεσμα στο $LOG
  mkdir -p "$(dirname "$LOG")"
  : > "$LOG"
  ( VC_GUI=1 SUDO_ASKPASS="$SELF" bash "$SRC/install.sh" "$@" 2>&1; echo "__EXIT__ $?" ) \
    | tee -a "$LOG" | progress
  local rc; rc="$(sed -n 's/^__EXIT__ //p' "$LOG" | tail -1)"
  sed -i '/^__EXIT__ /d' "$LOG"
  return "${rc:-1}"
}

# ================================================================= έλεγχοι
if [ "$(id -u)" -eq 0 ]; then
  error "Μην εκτελείτε την εγκατάσταση ως διαχειριστής (root).
Ανοίξτε την ως κανονικός χρήστης· ο κωδικός θα ζητηθεί όπου χρειάζεται."
  exit 1
fi
if [ ! -f "$SRC/install.sh" ] || [ ! -f "$SRC/voicecommander.py" ]; then
  error "Λείπουν αρχεία εγκατάστασης δίπλα στο $SELF"
  exit 1
fi

INSTALLED=0
[ -x "$HOME/.local/bin/voicecommander" ] && INSTALLED=1

# ================================================================= απεγκατάσταση
do_uninstall() {
  ask "Να απεγκατασταθεί το VoiceCommander;

Οι ρυθμίσεις και τα κατεβασμένα μοντέλα φωνής θα παραμείνουν." "Απεγκατάσταση" "Άκυρο" || exit 0
  if run_installer --uninstall; then
    info "Το VoiceCommander απεγκαταστάθηκε."
  else
    error "Η απεγκατάσταση απέτυχε. Αναφορά: $LOG"; showlog "$LOG"
  fi
  exit 0
}
[ "${1:-}" = "--uninstall" ] && do_uninstall

if [ "$INSTALLED" = 1 ]; then
  action="$(radiolist "Το VoiceCommander είναι ήδη εγκατεστημένο. Τι θέλετε να κάνετε;" \
    update "Ενημέρωση / αλλαγή επιλογών" on \
    uninstall "Απεγκατάσταση" off)" || exit 0
  [ "$action" = uninstall ] && do_uninstall
fi

# ================================================================= καλωσόρισμα
OS="$(. /etc/os-release 2>/dev/null; echo "${PRETTY_NAME:-Linux}")"
SESSION="${XDG_SESSION_TYPE:-x11}"
GPUNAME=""
have nvidia-smi && GPUNAME="$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)"
HW="Επεξεργαστής (CPU)"
[ -n "$GPUNAME" ] && HW="Κάρτα NVIDIA: $GPUNAME"

ask "Καλώς ήρθατε στο VoiceCommander!

Υπαγόρευση στα Ελληνικά και Αγγλικά σε οποιαδήποτε εφαρμογή
(κειμενογράφο, LibreOffice Writer, τερματικό, browser…).
Η αναγνώριση φωνής γίνεται τοπικά — χωρίς internet και χωρίς cloud.

Σύστημα:  $OS
Περιβάλλον:  ${XDG_CURRENT_DESKTOP:-άγνωστο} ($SESSION)
Αναγνώριση με:  $HW

Θα χρειαστούν περίπου 1–3 GB χώρου και σύνδεση στο internet κατά την εγκατάσταση." \
  "Συνέχεια" "Άκυρο" || exit 0

# ================================================================= επιλογές
items=(deps "Εγκατάσταση απαραίτητων πακέτων συστήματος (ζητά κωδικό)" on
       shortcut "Πλήκτρο συντόμευσης για την υπαγόρευση (το επιλέγετε στη συνέχεια)" on
       autostart "Αυτόματη εκκίνηση κατά τη σύνδεση" on
       shell "Ανάγνωση εξόδου εντολών τερματικού, όταν το ζητάτε (bash/zsh)" on
       voice "Φυσική φωνή για την ανάγνωση (piper, λήψη ~60 MB ανά γλώσσα)" on)
[ -n "$GPUNAME" ] && items+=(gpu "Επιτάχυνση με την κάρτα NVIDIA (λήψη ~1 GB, πολύ πιο γρήγορο)" on)
sel="$(checklist "Επιλέξτε τι θα εγκατασταθεί:" "${items[@]}")" || exit 0
sel="$(printf '%s' "$sel" | tr -d '"')"

KEY=""
if grep -qx shortcut <<<"$sel"; then
  KEY="$(bash "$SRC/vc_shortcut.sh" ask)" || exit 0
fi

# Γλώσσες: προεπιλεγμένες όσες έχει ήδη η ρύθμιση (αλλιώς Ελληνικά + English)
cur="$(python3 -c 'import json,sys; print(" ".join(json.load(open(sys.argv[1])).get("languages") or []))' \
  "${XDG_CONFIG_HOME:-$HOME/.config}/voicecommander/config.json" 2>/dev/null)" || cur=""
[ -n "$cur" ] || cur="el en"
litems=()
while IFS=$'\t' read -r code name; do
  litems+=("$code" "$name" "$(grep -qw -- "$code" <<<"$cur" && echo on || echo off)")
done < <(python3 "$SRC/vc_languages.py"; for c in $cur; do  # και όσες άλλες έχει ήδη επιλέξει ο χρήστης
  grep -q "^${c}[[:space:]]" < <(python3 "$SRC/vc_languages.py") || printf '%s\t%s\n' "$c" "$c"; done)
langs="$(checklist "Γλώσσες υπαγόρευσης (αλλάζουν και αργότερα: voicecommander languages …).
Με περισσότερες από μία, η γλώσσα αναγνωρίζεται αυτόματα σε κάθε φράση." "${litems[@]}")" || exit 0
langs="$(printf '%s' "$langs" | tr -d '"' | tr '\n' ',' | sed 's/,*$//')"
[ -n "$langs" ] || langs="el,en"
lang=auto
[[ "$langs" == *,* ]] || lang="$langs"

args=(--wait-model "--lang=$lang" "--languages=$langs")
grep -qx deps <<<"$sel" || args+=(--skip-deps)
if [ -n "$KEY" ]; then args+=("--shortcut=$KEY"); else args+=(--no-shortcut); fi
grep -qx autostart <<<"$sel" || args+=(--no-autostart)
grep -qx gpu <<<"$sel" || args+=(--cpu)
grep -qx shell <<<"$sel" || args+=(--no-shell)
grep -qx voice <<<"$sel" || args+=(--no-voice)

# ================================================================= εκτέλεση
if ! run_installer "${args[@]}"; then
  error "Η εγκατάσταση απέτυχε.

Θα εμφανιστεί η αναφορά — στείλτε την για υποστήριξη.
($LOG)"
  showlog "$LOG"
  exit 1
fi

msg="✅ Το VoiceCommander εγκαταστάθηκε!

Πώς το χρησιμοποιείτε:
  1. Κάντε κλικ εκεί που θέλετε να γράψετε.
  2. Πατήστε ${KEY:-τη συντόμευση} και μιλήστε (ακούγεται «μπιπ»).
  3. Πατήστε ξανά ${KEY:-τη συντόμευση} — το κείμενο γράφεται αυτόματα.

Αλλαγή πλήκτρου: από το εικονίδιο → «Πλήκτρο συντόμευσης…».

Φωνητικές εντολές: «νέα γραμμή», «νέα παράγραφος», «tab».
Στο τερματικό: «διάβασε την έξοδο» → διαβάζεται φωναχτά η έξοδος
της επόμενης εντολής (σε τερματικά που ανοίγετε από εδώ και πέρα).
Ενημέρωση / απεγκατάσταση: από το μενού εφαρμογών."
if grep -q "SHORTCUT:" "$LOG"; then
  msg="$msg

⚠ Το πλήκτρο συντόμευσης πρέπει να οριστεί χειροκίνητα:
   $(sed -n 's/.*SHORTCUT: //p' "$LOG" | tail -1)
   Εντολή: $HOME/.local/bin/voicecommander toggle"
fi
if grep -q "RELOGIN:" "$LOG"; then
  msg="$msg

⚠ Κάντε μία αποσύνδεση και σύνδεση για να ενεργοποιηθούν όλα."
fi
info "$msg"
if grep -qE "^ !" "$LOG" && ask "Υπήρξαν προειδοποιήσεις κατά την εγκατάσταση. Θέλετε να δείτε την αναφορά;" "Εμφάνιση" "Κλείσιμο"; then
  showlog "$LOG"
fi
exit 0
