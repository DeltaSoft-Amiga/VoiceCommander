# shellcheck shell=bash
# VoiceCommander — ανάγνωση της εξόδου εντολών, για bash και zsh.
# Φορτώνεται από το ~/.bashrc / ~/.zshrc. ΔΕΝ κάνει τίποτα, εκτός αν το ζητήσετε:
#   • φωνητικά: «διάβασε την έξοδο» / "read output" (ισχύει για την επόμενη εντολή)
#   • voicecommander read next        (μία φορά)
#   • voicecommander read on | off    (κάθε εντολή / ποτέ)
# Τότε η έξοδος της εντολής (stdout και stderr) εμφανίζεται κανονικά και αντιγράφεται σε
# προσωρινό αρχείο, που η υπηρεσία διαβάζει φωναχτά και σβήνει.
# Προγράμματα πλήρους οθόνης (vim, less, top, ssh…) εξαιρούνται.

case $- in *i*) ;; *) return 0 ;; esac
[ -n "${__vc_loaded:-}" ] && return 0
__vc_loaded=1
__vc_cmd="${VC_CMD:-voicecommander}"
__vc_dir="${XDG_RUNTIME_DIR:-/tmp/voicecommander-$(id -u)}"
__vc_out=""
__vc_skip=" vi vim nvim view nano pico micro emacs ed less more most man info top htop btop atop iotop nmon
 ssh mosh telnet ftp sftp mc ranger nnn tmux screen byobu watch fzf mutt neomutt irssi weechat ncdu cmus
 python python3 ipython node irb psql mysql sqlite3 bash zsh sh fish dash ksh su sudoedit crontab visudo vipw "

__vc_pre() {   # $1 = η γραμμή εντολής
  [ -z "$__vc_out" ] && [ -t 1 ] || return 0
  [ -e "$__vc_dir/voicecommander.read-always" ] || [ -e "$__vc_dir/voicecommander.read-next" ] || return 0
  local line="$1" w
  while :; do   # πρώτη λέξη, χωρίς sudo/env/time… και μεταβλητές
    line="${line#"${line%%[![:space:]]*}"}"
    w="${line%%[[:space:]]*}"
    case "$w" in
      sudo|doas|env|time|command|nice|nohup|exec|builtin|*=*) line="${line#"$w"}" ;;
      *) break ;;
    esac
  done
  w="${w##*/}"
  [ -n "$w" ] || return 0
  case "$__vc_skip" in *[[:space:]]"$w"[[:space:]]*) return 0 ;; esac
  if [ ! -e "$__vc_dir/voicecommander.read-always" ]; then
    # «ανάληψη» του αιτήματος: αν είναι ανοιχτά πολλά τερματικά, το παίρνει μόνο ένα
    command mv -f "$__vc_dir/voicecommander.read-next" "$__vc_dir/voicecommander.read-next.$$" 2>/dev/null || return 0
    command rm -f "$__vc_dir/voicecommander.read-next.$$"
  fi
  __vc_out="$(command mktemp "$__vc_dir/vc-out.XXXXXX" 2>/dev/null)" || { __vc_out=""; return 0; }
  command mkfifo -m 600 "$__vc_out.fifo" 2>/dev/null || { command rm -f "$__vc_out"; __vc_out=""; return 0; }
  exec {__vc_o}>&1 {__vc_e}>&2
  # tee ανεξάρτητο από το shell, μέσω FIFO. Κλείνει κάθε άλλο ανοιχτό αρχείο: στο bash το
  # DEBUG trap τρέχει όταν τα pipes μιας σωλήνωσης (a | b) είναι ήδη ανοιχτά, και αν το tee
  # κρατούσε κάποιο, το «b» δεν θα τελείωνε ποτέ. Το -i αγνοεί το Ctrl+C.
  __vc_tee="$( {
      exec 1>&"$__vc_o" 2>/dev/null
      for __vc_n in /proc/self/fd/*; do
        __vc_n="${__vc_n##*/}"
        case "$__vc_n" in 0|1|2) ;; *) exec {__vc_n}>&- ;; esac
      done
      exec tee -i -- "$__vc_out" <"$__vc_out.fifo"
    } & echo $! )"
  exec >"$__vc_out.fifo" 2>&1
  command rm -f "$__vc_out.fifo"
}

__vc_post() {
  local rc=$?
  [ -n "$__vc_out" ] || return $rc
  exec 1>&"$__vc_o" 2>&"$__vc_e"
  exec {__vc_o}>&- {__vc_e}>&-
  local f="$__vc_out" p="${__vc_tee:-}"
  __vc_out="" __vc_tee=""
  # Περιμένουμε το tee να γράψει τα τελευταία δεδομένα και στέλνουμε το αρχείο στην υπηρεσία.
  ( (
    i=0
    if [ -n "$p" ]; then
      while kill -0 "$p" 2>/dev/null && [ $i -lt 40 ]; do sleep 0.05; i=$((i + 1)); done
    else
      sleep 0.3
    fi
    "$__vc_cmd" speak "$rc" "$f" >/dev/null 2>&1 || command rm -f "$f"
  ) & ) 2>/dev/null
  return $rc
}

if [ -n "${ZSH_VERSION:-}" ]; then
  autoload -Uz add-zsh-hook
  add-zsh-hook preexec __vc_pre
  # shellcheck disable=SC2034,SC2206
  precmd_functions=(__vc_post ${precmd_functions[@]})   # πρώτο, για να δει το $? της εντολής
elif [ -n "${BASH_VERSION:-}" ]; then
  if declare -p preexec_functions >/dev/null 2>&1 && declare -p precmd_functions >/dev/null 2>&1; then
    # shellcheck disable=SC2034
    preexec_functions+=(__vc_pre)                          # bash-preexec υπάρχει ήδη
    precmd_functions=(__vc_post "${precmd_functions[@]}")
  else
    __vc_armed=""
    __vc_arm() { local r=$?; __vc_armed=1; return $r; }
    __vc_debug() {
      [ -n "$__vc_armed" ] && [ -z "${COMP_LINE:-}" ] || return 0
      __vc_armed=""
      __vc_pre "$BASH_COMMAND"
      return 0
    }
    if [[ "$(declare -p PROMPT_COMMAND 2>/dev/null)" == "declare -a"* ]]; then
      PROMPT_COMMAND=(__vc_post "${PROMPT_COMMAND[@]}" __vc_arm)
    else
      printf -v PROMPT_COMMAND '%s\n%s\n%s' __vc_post "${PROMPT_COMMAND:-}" __vc_arm
    fi
    __vc_prev="$(trap -p DEBUG)"
    if [ -n "$__vc_prev" ]; then
      __vc_prev="${__vc_prev#trap -- }"; eval "__vc_prev=${__vc_prev% DEBUG}"
      # shellcheck disable=SC2064
      trap "__vc_debug; $__vc_prev" DEBUG
    else
      trap '__vc_debug' DEBUG
    fi
    unset __vc_prev
  fi
fi
