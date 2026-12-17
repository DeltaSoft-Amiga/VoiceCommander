#!/usr/bin/env bash
# VoiceCommander — εγκατάσταση με μία εντολή / one-line installer:
#
#   curl -fsSL https://raw.githubusercontent.com/DeltaSoft-Amiga/VoiceCommander/main/get.sh | bash
#
# Κατεβάζει την τελευταία έκδοση και τρέχει το install.sh. Τα ορίσματα περνούν στο install.sh:
#   curl -fsSL …/get.sh | bash -s -- --cpu --lang=el
# Ξανατρέξτε την ίδια εντολή για ενημέρωση. Συγκεκριμένη έκδοση: VC_REF=v1.0.0 (ή main).
set -euo pipefail

REPO="${VC_REPO:-DeltaSoft-Amiga/VoiceCommander}"
REF="${VC_REF:-}"

have() { command -v "$1" >/dev/null 2>&1; }
fetch() { if have curl; then curl -fsSL "$1"; elif have wget; then wget -qO- "$1"; else return 127; fi; }

if [ "$(id -u)" -eq 0 ]; then
  echo "Μην το τρέχετε ως root/sudo — ως κανονικός χρήστης. / Do not run as root." >&2
  exit 1
fi
if ! have curl && ! have wget; then
  echo "Χρειάζεται curl ή wget. / curl or wget is required." >&2
  exit 1
fi
have tar || { echo "Χρειάζεται tar. / tar is required." >&2; exit 1; }

if [ -z "$REF" ]; then
  REF="$(fetch "https://api.github.com/repos/$REPO/releases/latest" 2>/dev/null |
         sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -1 || true)"
  REF="${REF:-main}"
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
echo "==> VoiceCommander ($REF): λήψη / downloading…"
fetch "https://codeload.github.com/$REPO/tar.gz/$REF" | tar -xz -C "$TMP" --strip-components=1

# Το stdin είναι το pipe του curl: το install.sh παίρνει το τερματικό για τον κωδικό του sudo.
# Χωρίς τερματικό ελέγχου (ssh χωρίς -t, cron, CI) το /dev/tty υπάρχει αλλά δεν ανοίγει.
if { : </dev/tty; } 2>/dev/null; then
  bash "$TMP/install.sh" "$@" </dev/tty
else
  bash "$TMP/install.sh" "$@"
fi
