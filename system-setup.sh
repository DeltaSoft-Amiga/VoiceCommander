#!/usr/bin/env bash
# VoiceCommander — βήματα που απαιτούν δικαιώματα διαχειριστή (root).
# Καλείται από το install.sh μέσω sudo ή pkexec, ώστε ο κωδικός να ζητείται ΜΙΑ φορά.
#   system-setup.sh <χρήστης>
#   system-setup.sh --remove     αφαιρεί τον κανόνα udev / modules-load (για πλήρη απεγκατάσταση)
# Με VC_DRY_RUN=1 απλώς τυπώνει τις εντολές (για δοκιμή χωρίς root).
set -uo pipefail

REMOVE=0
[ "${1:-}" = "--remove" ] && { REMOVE=1; shift; }
TARGET_USER="${1:-${SUDO_USER:-}}"
DRY="${VC_DRY_RUN:-0}"
say()  { echo "==> $*"; }
warn() { echo " !  $*"; }
have() { command -v "$1" >/dev/null 2>&1; }
x()    { if [ "$DRY" = 1 ]; then echo "    [dry-run] $*"; else "$@"; fi; }

if [ "$DRY" != 1 ] && [ "$(id -u)" -ne 0 ]; then
  echo "Πρέπει να εκτελεστεί ως root" >&2; exit 1
fi

if [ "$REMOVE" = 1 ]; then
  say "Αφαίρεση ρυθμίσεων συστήματος του VoiceCommander…"
  x rm -f /etc/modules-load.d/voicecommander-uinput.conf /etc/udev/rules.d/70-voicecommander-uinput.rules
  x udevadm control --reload-rules 2>/dev/null || true
  say "Ολοκληρώθηκε (τα πακέτα συστήματος δεν αφαιρέθηκαν· μπορεί να τα χρησιμοποιούν άλλες εφαρμογές)."
  exit 0
fi

install_pkgs() {   # $1 = εντολή εγκατάστασης· δοκιμή όλων μαζί, μετά ένα-ένα
  local cmd="$1"; shift
  # shellcheck disable=SC2086
  x $cmd "$@" >/dev/null 2>&1 && return 0
  local p; for p in "$@"; do
    # shellcheck disable=SC2086
    x $cmd "$p" >/dev/null 2>&1 || warn "Δεν εγκαταστάθηκε: $p"
  done
}

# ---------------------------------------------------------------- πακέτα
if [ -e /run/ostree-booted ]; then
  warn "Immutable διανομή (Silverblue/Kinoite/Bazzite…). Αν λείπουν εργαλεία, εκτελέστε:"
  warn "  rpm-ostree install wl-clipboard xdotool xclip alsa-utils   και επανεκκίνηση"
elif have apt-get; then
  say "Εγκατάσταση πακέτων συστήματος (apt)…"
  export DEBIAN_FRONTEND=noninteractive
  x apt-get update -qq >/dev/null 2>&1 || true
  install_pkgs "apt-get install -y -q" curl ca-certificates alsa-utils pulseaudio-utils xdotool xclip \
    wl-clipboard libnotify-bin python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 espeak-ng
elif have dnf; then
  say "Εγκατάσταση πακέτων συστήματος (dnf)…"
  # RHEL / Alma / Rocky / CentOS Stream: xdotool, xclip, wl-clipboard βρίσκονται στο EPEL
  if . /etc/os-release 2>/dev/null && [ "${ID:-}" != fedora ] && grep -qw rhel <<<"${ID_LIKE:-}"; then
    if ! rpm -q epel-release >/dev/null 2>&1; then
      say "Ενεργοποίηση EPEL…"
      x dnf install -y -q epel-release >/dev/null 2>&1 ||
        x dnf install -y -q "https://dl.fedoraproject.org/pub/epel/epel-release-latest-${VERSION_ID%%.*}.noarch.rpm" >/dev/null 2>&1 ||
        warn "Δεν ενεργοποιήθηκε το EPEL — κάποια εργαλεία ίσως λείψουν"
      have crb && x crb enable >/dev/null 2>&1
    fi
  fi
  have curl || x dnf install -y -q curl >/dev/null 2>&1
  install_pkgs "dnf install -y -q" alsa-utils pulseaudio-utils xdotool xclip wl-clipboard libnotify \
    python3-gobject gtk3 libayatana-appindicator-gtk3 espeak-ng
elif have yum; then
  say "Εγκατάσταση πακέτων συστήματος (yum)…"
  install_pkgs "yum install -y -q" curl alsa-utils xdotool xclip wl-clipboard libnotify python3-gobject gtk3 espeak-ng
elif have pacman; then
  say "Εγκατάσταση πακέτων συστήματος (pacman)…"
  # Χωρίς βάση πακέτων (νέα εγκατάσταση/container) → λήψη της· αλλιώς δεν κάνουμε μερική αναβάθμιση
  if [ -z "$(ls -A /var/lib/pacman/sync 2>/dev/null)" ]; then x pacman -Sy --noconfirm >/dev/null 2>&1; fi
  install_pkgs "pacman -S --needed --noconfirm" curl alsa-utils libpulse xdotool xclip wl-clipboard libnotify \
    python-gobject gtk3 libayatana-appindicator espeak-ng
  have xdotool || warn "Αν απέτυχαν πακέτα: εκτελέστε  sudo pacman -Syu  και ξανατρέξτε την εγκατάσταση"
elif have zypper; then
  say "Εγκατάσταση πακέτων συστήματος (zypper)…"
  install_pkgs "zypper --non-interactive install" curl alsa-utils pulseaudio-utils xdotool xclip wl-clipboard \
    libnotify-tools python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-3_0 typelib-1_0-AyatanaAppIndicator3-0_1 espeak-ng
elif have xbps-install; then
  say "Εγκατάσταση πακέτων συστήματος (xbps)…"
  install_pkgs "xbps-install -Sy" curl alsa-utils pulseaudio-utils xdotool xclip wl-clipboard libnotify \
    python3-gobject gtk+3 libayatana-appindicator espeak-ng
elif have eopkg; then
  say "Εγκατάσταση πακέτων συστήματος (eopkg)…"
  install_pkgs "eopkg install -y" curl alsa-utils xdotool xclip wl-clipboard libnotify python-gobject espeak-ng
elif have emerge; then
  say "Εγκατάσταση πακέτων συστήματος (emerge — μπορεί να αργήσει)…"
  install_pkgs "emerge --noreplace --quiet" net-misc/curl media-sound/alsa-utils x11-misc/xdotool x11-misc/xclip \
    gui-apps/wl-clipboard x11-libs/libnotify dev-python/pygobject dev-libs/libayatana-appindicator \
    app-accessibility/espeak-ng
elif have swupd; then
  say "Εγκατάσταση πακέτων συστήματος (swupd)…"
  install_pkgs "swupd bundle-add --quiet" curl alsa-utils xdotool desktop-gnomelibs
elif [ -e /etc/NIXOS ]; then
  warn "NixOS: προσθέστε στο configuration.nix:"
  warn "  environment.systemPackages = with pkgs; [ xdotool xclip wl-clipboard alsa-utils libnotify espeak-ng ];"
  warn "  programs.nix-ld.enable = true;   hardware.uinput.enable = true;"
else
  warn "Άγνωστος διαχειριστής πακέτων. Εγκαταστήστε χειροκίνητα:"
  warn "  curl, alsa-utils, xdotool, xclip, wl-clipboard, libnotify, espeak-ng (+ python3-gi/GTK3 για το εικονίδιο)"
fi

# ---------------------------------------------------------------- εικονικό πληκτρολόγιο (uinput)
say "Ρύθμιση εικονικού πληκτρολογίου (/dev/uinput)…"
if [ "$DRY" = 1 ]; then
  echo "    [dry-run] modules-load.d/voicecommander-uinput.conf, udev rule 70-voicecommander-uinput.rules"
else
  mkdir -p /etc/modules-load.d /etc/udev/rules.d
  echo uinput > /etc/modules-load.d/voicecommander-uinput.conf
  modprobe uinput 2>/dev/null || true
  echo 'KERNEL=="uinput", SUBSYSTEM=="misc", TAG+="uaccess", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' \
    > /etc/udev/rules.d/70-voicecommander-uinput.rules
  udevadm control --reload-rules 2>/dev/null || true
  udevadm trigger --name-match=uinput 2>/dev/null || true
fi
getent group input >/dev/null || x groupadd -r input 2>/dev/null || true
if [ -n "$TARGET_USER" ] && [ "$TARGET_USER" != root ] && ! grep -qw input <<<"$(id -nG "$TARGET_USER")"; then
  x usermod -aG input "$TARGET_USER" 2>/dev/null || true
fi
say "Τα βήματα διαχειριστή ολοκληρώθηκαν."
exit 0
