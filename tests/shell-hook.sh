#!/usr/bin/env bash
# Δοκιμή του vc_shell.sh σε διαδραστικό bash και zsh (μέσα σε pseudo-terminal με το «script»).
# Ελέγχει ότι: καταγράφεται η έξοδος (και το stderr) μόνο όταν ζητηθεί, τα pipelines δεν κολλούν,
# εξαιρούνται τα vim/less κ.λπ., και περνά ο κωδικός εξόδου.
set -uo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/rt" "$T/z"; chmod 700 "$T/rt"
cat > "$T/fakevc" <<EOF
#!/bin/sh
{ echo "ARGS \$2"; cat "\$3"; echo "END"; } >> "$T/log"; rm -f "\$3"
EOF
chmod +x "$T/fakevc"
printf 'PS1="$ "\nVC_CMD=%s\n. %s/vc_shell.sh\n' "$T/fakevc" "$HERE" > "$T/bashrc"
printf 'PS1="%%# "\nVC_CMD=%s\n. %s/vc_shell.sh\n' "$T/fakevc" "$HERE" > "$T/z/.zshrc"
# Το καθολικό zshrc του Ubuntu τρέχει compinit, που σε μηχανήματα CI ρωτά για «insecure directories»
# και τρώει την είσοδο της δοκιμής.
echo 'skip_global_compinit=1' > "$T/z/.zshenv"

fail=0
check() {   # $1 = shell, $2 = περιγραφή, $3 = αναμενόμενο log (grep -F, γραμμές με |)
  local sh="$1" what="$2" want="$3" cmd
  case "$sh" in bash) cmd="bash --rcfile $T/bashrc -i" ;; zsh) cmd="zsh -i" ;; esac
  rm -f "$T/log" "$T"/rt/*
  ( cd "$T" && ZDOTDIR="$T/z" XDG_RUNTIME_DIR="$T/rt" timeout 15 script -qec "$cmd" /dev/null < "$T/in" > "$T/out" 2>&1 )
  local rc=$?
  sleep 1
  local ok=1
  [ $rc -eq 124 ] && { echo "  κόλλησε (timeout)"; ok=0; }
  local IFS='|' w
  for w in $want; do grep -qF -- "$w" "$T/log" 2>/dev/null || { echo "  λείπει: $w"; ok=0; }; done
  if grep -q "^ARGS" "$T/log" 2>/dev/null && [ -z "$want" ]; then echo "  δεν έπρεπε να καταγραφεί τίποτα"; ok=0; fi
  if grep -qF "NOT-ME" "$T/log" 2>/dev/null; then echo "  καταγράφηκε εντολή που δεν έπρεπε"; ok=0; fi
  if [ $ok = 1 ]; then echo "✔ $sh: $what"; else
    echo "✘ $sh: $what"; cat "$T/log" 2>/dev/null; fail=1
    echo "  --- τερματικό:"; tr -d '\r' < "$T/out" | cat -v | tail -n 15 | sed 's/^/  | /'
  fi
}

shells=(bash); command -v zsh >/dev/null && shells+=(zsh)
for sh in "${shells[@]}"; do
  printf '%s\n' 'echo NOT-ME' 'sleep 0.3; exit' > "$T/in"
  check "$sh" "χωρίς αίτημα δεν καταγράφεται τίποτα" ""

  printf '%s\n' 'touch $XDG_RUNTIME_DIR/voicecommander.read-next' 'echo "Γεια σου" | cat; ls /nonexistent-vc' \
    'echo NOT-ME' 'sleep 0.3; exit' > "$T/in"
  check "$sh" "pipeline + stderr + κωδικός εξόδου" "ARGS 2|Γεια σου|nonexistent-vc"

  printf '%s\n' 'touch $XDG_RUNTIME_DIR/voicecommander.read-next' 'printf "a\n" | grep a | tr a b' \
    'sleep 0.3; exit' > "$T/in"
  check "$sh" "τριπλό pipeline" "ARGS 0|b"

  printf '%s\n' 'touch $XDG_RUNTIME_DIR/voicecommander.read-next' 'less --version > /dev/null' 'echo KEPT' \
    'sleep 0.3; exit' > "$T/in"
  check "$sh" "εξαίρεση less, το αίτημα μένει για την επόμενη" "ARGS 0|KEPT"

  printf '%s\n' 'touch $XDG_RUNTIME_DIR/voicecommander.read-always' 'echo ONE' 'false' 'sleep 0.3; exit' > "$T/in"
  check "$sh" "λειτουργία «πάντα»" "ONE|ARGS 1"
done
exit $fail
