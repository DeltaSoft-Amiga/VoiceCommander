# Changelog

## Unreleased
- `get.sh` works without a terminal (ssh without `-t`, cron, CI); it used to stop with "/dev/tty: No such device or address".

## 1.1.0 — 2026-12-17
- More languages: dictation in any of Whisper's 100 languages. Choose yours with `voicecommander languages el,en,de`,
  `install.sh --languages=…` or the graphical installer; "Automatic" picks among them on every phrase.
  `voicecommander lang` takes any language code; `languages all` lists them. The tray menu shows your languages.
- Voice commands, read-aloud messages and a piper voice for German, French, Spanish, Italian, Portuguese, Dutch,
  Polish, Russian, Ukrainian, Bulgarian, Turkish, Romanian, Czech and Swedish (`vc_languages.py`). Other languages
  get a piper voice from the piper catalogue when one exists. Read-aloud picks each line's language by its alphabet.
- Read command output aloud, on request: say "read output" / «διάβασε την έξοδο» (alone or at the end of a
  command), use the tray menu, or `voicecommander read next|on|off`. Stop with `voicecommander hush`.
- Shell integration for bash and zsh (`vc_shell.sh`), added to `~/.bashrc`/`~/.zshrc`; `--no-shell` to skip.
- Text-to-speech with piper (natural Greek and English voices, `--no-voice` to skip), espeak-ng or spd-say.
- New commands: `read`, `say`, `hush`, `get-voices`. `doctor` reports the voices in use.
- Choose the dictation shortcut: any key or combination (e.g. F9, Pause, Ctrl+Alt+Space) from the tray menu,
  the graphical installer, `voicecommander shortcut …` or `install.sh --shortcut=…`, on every supported desktop.
  Updates keep the key you chose. New `vc_shortcut.sh` handles setting and removing it.
- Shortcut settings window (`vc_shortcut_gui.py`, GTK): press the key you want instead of typing it; in the
  applications menu as "VoiceCommander — Πλήκτρο συντόμευσης" and in the tray menu. Falls back to zenity/kdialog.

## 1.0.0 — 2026-12-15
First public release.
- Local Greek/English dictation with faster-whisper; live typing while you speak.
- Graphical (zenity/kdialog) and terminal installers; one-line installer `get.sh`.
- Automatic Ctrl+Alt+V on KDE, GNOME, XFCE, Cinnamon, MATE, Budgie, Pantheon, COSMIC, LXQt, Sway, i3, Hyprland.
- Packages for apt, dnf (+EPEL on RHEL/Alma/Rocky), pacman, zypper, xbps, eopkg, emerge, swupd.
- X11 (xdotool) and Wayland (uinput virtual keyboard, wtype, ydotool) typing.
- NVIDIA CUDA acceleration with automatic CPU fallback.
- `--uninstall` and `--purge`.
