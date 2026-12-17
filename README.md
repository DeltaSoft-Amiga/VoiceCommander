# VoiceCommander 🎙

**English** | [Ελληνικά](README.el.md)

Dictate in **Greek, English and many other languages** into any Linux application: text editors, LibreOffice Writer,
the terminal, your browser. Speech recognition runs **locally** with Whisper (faster-whisper).
No internet connection or cloud service is used while you dictate.

Press your shortcut (**Ctrl+Alt+V**, or a single key such as **F9**: you choose), speak, and the text is typed at the cursor as you pause.

## Install

### One command
```bash
curl -fsSL https://raw.githubusercontent.com/DeltaSoft-Amiga/VoiceCommander/main/get.sh | bash
```
This downloads the latest release and installs it for your user. Run the same command again to **update**.
To pass options: `… | bash -s -- --cpu --lang=en`

### Graphical installer
Download `VoiceCommander-*.tar.gz` from the [latest release](https://github.com/DeltaSoft-Amiga/VoiceCommander/releases/latest),
extract it and double-click **«Εγκατάσταση VoiceCommander»** (Install VoiceCommander). A wizard:
1. shows the detected system and graphics card,
2. lets you choose: system packages, the dictation shortcut (F9, Pause, Ctrl+Alt+V or any combination), start at login, NVIDIA acceleration,
3. asks for your dictation languages (Greek and English are ticked; add German, French, Spanish…),
4. asks for your password **once**, through the system's polkit dialog,
5. shows a progress bar until the voice model is ready.

If your file manager does not run it on double-click:
- **Thunar, Nemo, Caja, Dolphin**: answer "Run" or "Trust and launch" in the prompt.
- **Nautilus (GNOME)**: right-click `install-gui.sh` → "Run as a Program", or run `./install-gui.sh` in a terminal.

The wizard uses `kdialog` (KDE) or `zenity` (everything else). If neither is installed it opens a terminal instead.

### From a terminal
```bash
./install.sh             # as your normal user, not with sudo; asks for a password only for system packages
./install.sh --cpu       # do not use the GPU
./install.sh --lang=el   # dictation language: auto (default) or a code: el, en, de, fr…
./install.sh --languages=el,en,de   # languages to choose from automatically (default: el,en)
./install.sh --uninstall # remove the program, keep settings and voice models
./install.sh --purge     # remove everything: settings, voice models, udev rule
```
Other options: `--shortcut=F9` (any key, see below), `--skip-deps`, `--no-shortcut`, `--no-autostart`, `--no-start`, `--wait-model`, `--version`,
`--no-shell` (no read-aloud of command output; leaves `~/.bashrc`/`~/.zshrc` alone),
`--no-voice` (no natural piper voice, ~60 MB per language; read-aloud then uses espeak-ng).

Everything is installed in your home folder (`~/.local/share/voicecommander`, `~/.local/bin/voicecommander`).
The only system-wide changes are distribution packages (xdotool, wl-clipboard, …) and a udev rule that lets your
user write to `/dev/uinput` for typing on Wayland.

## Compatibility

| | |
|---|---|
| **Distributions** | Debian, Ubuntu, Mint, Pop!_OS, Zorin, elementary, Fedora, RHEL/Alma/Rocky (with EPEL), Arch, Manjaro, EndeavourOS, openSUSE Leap & Tumbleweed, Void, Solus, Gentoo, Clear Linux. Immutable (Silverblue/Kinoite/Bazzite) and NixOS: printed instructions |
| **Desktops** (shortcut set up automatically) | KDE Plasma, GNOME, XFCE, Cinnamon, MATE, Budgie, Pantheon, Unity, COSMIC, LXQt, Sway, i3, Hyprland |
| **Session** | X11 and Wayland |
| **CPU** | x86_64 and ARM64 (e.g. Raspberry Pi 4/5 with a 64-bit OS) |
| **GPU** | NVIDIA → CUDA acceleration. AMD / Intel / no GPU → CPU |
| **Python** | independent of the distribution: the installer brings its own Python 3.12 (via [`uv`](https://github.com/astral-sh/uv)) |

Not supported: 32-bit systems and musl distributions (Alpine). Use distrobox for those.

On other desktops (Openbox, LXDE, Enlightenment, Deepin…) the installer prints the command to bind to a key:
`~/.local/bin/voicecommander toggle`.

On **Sway, i3 and Hyprland** the binding is appended to your config file between
`# >>> voicecommander >>>` markers, so uninstalling removes it cleanly.

### Adapts to your hardware
| Hardware | Model |
|---|---|
| NVIDIA ≥ 3.5 GB VRAM | large-v3-turbo (float16), best accuracy |
| NVIDIA 2–3.5 GB | large-v3-turbo (int8) |
| CPU ≥ 16 threads & ≥ 16 GB RAM | medium |
| Typical CPU | small |
| Low-end system (< 3 GB RAM) | base |

CUDA is tested in a separate process. If libraries are missing or the driver is too old, it quietly falls back to the CPU.

### How text is typed
- **X11**: `xdotool type`, which types the characters directly (Greek included).
- **Wayland** (any compositor): copies to the clipboard, then sends **Shift+Insert** from a built-in virtual
  keyboard (`/dev/uinput`). This does not depend on the keyboard layout. The previous clipboard content is restored.
- Fallbacks: `wtype`, `ydotool`. If nothing works, the text is left on the clipboard and a notification is shown.

## Usage
1. Press the shortcut (**Ctrl+Alt+V** unless you chose another) — you hear a beep — and speak.
2. Press it again: the rest of the text is typed where the cursor is.

### Choosing the shortcut
Pick any key or combination you find comfortable:
- Applications menu → **"VoiceCommander — Πλήκτρο συντόμευσης"** (keyboard shortcut), or tray icon →
  **"Shortcut: … (change…)"**. In the window, click the big button and **press the key or combination** you want,
  or pick a preset (F9, F8, Pause, Scroll Lock, Ctrl+Alt+V), then "Apply". You can also remove the shortcut there.
- From a terminal: `voicecommander shortcut F9` · `voicecommander shortcut Ctrl+Alt+Space` ·
  `voicecommander shortcut choose` (window) · `voicecommander shortcut` (show the current one).

Modifiers: Ctrl, Alt, Shift, Super. Keys: A–Z, 0–9, F1–F24, Pause, Insert, Space, ScrollLock, Menu, Home, End,
PageUp, PageDown. Letters, digits and Space need Ctrl, Alt or Super, so normal typing keeps working; F-keys,
Pause, Scroll Lock and Menu can be used alone. A single key is taken over by the desktop: it no longer reaches
applications (for example F9 in mc or htop). The change applies at once, except on KDE (log out and back in).

### Live typing (default)
Text is typed **while you speak**. Each time you pause briefly (~0.6 s), the phrase you just said is
transcribed and typed. The second press of the shortcut types what is left and stops.
- With language "Automatic", each phrase is recognised as one of your languages, so you can switch
  language in the middle of a dictation. Very short, unclear phrases keep the language of the previous one.
- Say voice commands as a separate phrase, with a pause before and after.
- Typed text is not corrected later. If you prefer the whole text at the end (slightly more accurate),
  turn off **Live typing** in the tray menu or run `voicecommander live off`.

Voice commands (the whole phrase): "new line" / «νέα γραμμή», "new paragraph" / «νέα παράγραφος», "tab",
and the same in every language of the table below ("neue Zeile", "nouvelle ligne", "nueva línea"…).
In terminals the final full stop is removed and **Enter is never pressed**, for safety.

```bash
voicecommander toggle | start | stop | cancel
voicecommander lang auto|el|en|de|…
voicecommander languages el,en,de   # see Languages below
voicecommander live on|off|toggle
voicecommander status | quit | version
voicecommander doctor          # diagnostics: what was found and what is missing
```

### Reading command output aloud (on request)
VoiceCommander can read the output of a terminal command to you, **only when you ask**:
- Say **"read output"** / «διάβασε την έξοδο» as a phrase of its own, or at the end of the dictated command
  ("ls -la, read output"). Then press Enter yourself: the output of that next command is read aloud.
- Tray menu: **"Read the output of the next command"**, or **"Read the output of every command"** (always on).
- From a terminal: `voicecommander read next` (once) · `read on` / `read off` (every command).
- Stop reading: tray menu **"Stop reading"**, `voicecommander hush`, or start a new dictation (shortcut).
- Read anything: `voicecommander say "text"` or `df -h | voicecommander say`.

The request expires after 2 minutes if no command runs. Errors are announced with their exit code, and a
command with no output is announced as "Done". Long output is cut after ~1500 characters ("and N more lines").
Each line is read in its own language, chosen among yours by its alphabet (Greek, Cyrillic, Latin…).
Lines in Latin letters are read in English, unless your system language is one of your other Latin-script
languages (then in that one, as localised programs print in it).

How it works: the installer adds one line to `~/.bashrc` and `~/.zshrc` (between `# >>> voicecommander >>>`
markers) that loads `vc_shell.sh`. It does nothing unless you have asked for a reading; then it copies that
command's output (stdout and stderr) to a private temporary file which the service reads aloud and deletes.
While it is being captured, the command's output goes through a pipe rather than straight to the terminal, so
some programs print without colours or in one column. Full-screen programs (vim, less, top, ssh, man…) are never
captured. Open a new terminal after installing. Works in bash and zsh (fish is not supported).

Voices: **piper** (natural voice, one for each of your languages, downloaded once: Greek *rapunzelina*,
English *lessac*, German *thorsten*…) → **espeak-ng** → **spd-say**. `voicecommander get-voices` downloads
any that are missing; `voicecommander doctor` shows which voice is used for each language.

## Languages
Dictation works in all 100 languages of Whisper. You choose which ones you speak; with language **Automatic**
each phrase is recognised as one of them (keep the list short: fewer languages, fewer mistakes).
```bash
voicecommander languages              # show your languages
voicecommander languages el,en,de     # set them (downloads the piper voices of new ones)
voicecommander languages all          # list every available language
voicecommander lang de                # always German · lang auto: automatic again
```
The tray menu shows Automatic and each of your languages.

These languages also have voice commands, translated read-aloud messages and a chosen piper voice:
Greek `el`, English `en`, German `de`, French `fr`, Spanish `es`, Italian `it`, Portuguese `pt`, Dutch `nl`,
Polish `pl`, Russian `ru`, Ukrainian `uk`, Bulgarian `bg`, Turkish `tr`, Romanian `ro`, Czech `cs`, Swedish `sv`.
Any other language is dictated just as well and read aloud with a piper voice if one exists (otherwise
espeak-ng), with the English voice commands. To add commands for a language, add an entry to `vc_languages.py`.

Small models (`base`, `small`, used on modest computers without NVIDIA) are noticeably less accurate in
languages other than English; set `"model": "medium"` or larger if you have the memory.

## Settings: `~/.config/voicecommander/config.json`
| Key | Values |
|---|---|
| `language` | `auto` (one of `languages`), or a fixed code: `el`, `en`, `de`, … |
| `languages` | languages for Automatic, e.g. `["el", "en", "de"]`; `[]` = all |
| `model` | `auto`, `tiny`, `base`, `small`, `medium`, `large-v3`, `large-v3-turbo` |
| `device` | `auto`, `cuda`, `cpu` |
| `audio_backend` | `auto` (pw-record → parecord → arecord → ffmpeg) or one of them |
| `typing_method` | `auto`, `xdotool`, `paste`, `wtype`, `clipboard` |
| `sounds`, `notifications`, `tray` | `true` / `false` |
| `max_seconds` | maximum recording length (without live typing) |
| `live` | `true` / `false`: live typing |
| `live_pause_ms` | pause that ends a phrase (default 600) |
| `live_max_chunk_s` | longest phrase without a pause, in seconds (15) |
| `live_max_seconds` | maximum length of a live dictation (1800) |
| `read_output` | `true` / `false`: read the output of every command (default `false`, only on request) |
| `read_next_timeout_s` | how long a "read output" request waits for a command (120) |
| `read_max_chars` | how much output is read at most (1500) |
| `tts_engine` | `auto` (piper → espeak-ng → spd-say), `piper`, `espeak-ng`, `spd-say` |
| `tts_voice_el`, `tts_voice_de`, … | path to a piper voice (`.onnx`) for that language; empty = from `~/.cache/voicecommander/voices` |
| `tts_rate` | speaking speed (1.0 = normal, 1.3 = faster) |

After a change: `voicecommander quit; voicecommander daemon &`

## Troubleshooting
- Always start with `voicecommander doctor`.
- "The microphone gives no sound": check mute and the default input device in your sound settings.
- **GNOME**: the tray icon needs the *AppIndicator* extension (Ubuntu ships it).
  Without it the program works normally with sounds and notifications.
- **Wayland / KDE**: log out and back in once after the first install.
- **Arch**: if packages fail to install, run `sudo pacman -Syu` first.
- **NixOS**: enable `programs.nix-ld.enable = true;` and `hardware.uinput.enable = true;`.
- Log file: `~/.local/state/voicecommander/daemon.log`

## Reporting a problem
Open an [issue](https://github.com/DeltaSoft-Amiga/VoiceCommander/issues) and paste the output of
`voicecommander doctor` and the last lines of `daemon.log`.

## License
GPL-3.0-or-later. Uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT)
and OpenAI's [Whisper](https://github.com/openai/whisper) models (MIT).
