# VoiceCommander 🎙

**English** | [Ελληνικά](README.el.md)

Dictate in **Greek and English** into any Linux application: text editors, LibreOffice Writer,
the terminal, your browser. Speech recognition runs **locally** with Whisper (faster-whisper).
No internet connection or cloud service is used while you dictate.

Press **Ctrl+Alt+V**, speak, and the text is typed at the cursor as you pause.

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
2. lets you choose: system packages, the Ctrl+Alt+V shortcut, start at login, NVIDIA acceleration,
3. asks for the dictation language (Automatic / Greek / English),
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
./install.sh --lang=el   # default language: auto | el | en
./install.sh --uninstall # remove the program, keep settings and voice models
./install.sh --purge     # remove everything: settings, voice models, udev rule
```
Other options: `--skip-deps`, `--no-shortcut`, `--no-autostart`, `--no-start`, `--wait-model`, `--version`.

Everything is installed in your home folder (`~/.local/share/voicecommander`, `~/.local/bin/voicecommander`).
The only system-wide changes are distribution packages (xdotool, wl-clipboard, …) and a udev rule that lets your
user write to `/dev/uinput` for typing on Wayland.

## Compatibility

| | |
|---|---|
| **Distributions** | Debian, Ubuntu, Mint, Pop!_OS, Zorin, elementary, Fedora, RHEL/Alma/Rocky (with EPEL), Arch, Manjaro, EndeavourOS, openSUSE Leap & Tumbleweed, Void, Solus, Gentoo, Clear Linux. Immutable (Silverblue/Kinoite/Bazzite) and NixOS: printed instructions |
| **Desktops** (Ctrl+Alt+V set up automatically) | KDE Plasma, GNOME, XFCE, Cinnamon, MATE, Budgie, Pantheon, Unity, COSMIC, LXQt, Sway, i3, Hyprland |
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
1. Press **Ctrl+Alt+V** (you hear a beep) and speak.
2. Press **Ctrl+Alt+V** again: the rest of the text is typed where the cursor is.

### Live typing (default)
Text is typed **while you speak**. Each time you pause briefly (~0.6 s), the phrase you just said is
transcribed and typed. The second Ctrl+Alt+V types what is left and stops.
- With language "Automatic", the language is locked on the first phrase of each dictation.
- Say voice commands as a separate phrase, with a pause before and after.
- Typed text is not corrected later. If you prefer the whole text at the end (slightly more accurate),
  turn off **Live typing** in the tray menu or run `voicecommander live off`.

Voice commands (the whole phrase): "new line" / «νέα γραμμή», "new paragraph" / «νέα παράγραφος», "tab".
In terminals the final full stop is removed and **Enter is never pressed**, for safety.

```bash
voicecommander toggle | start | stop | cancel
voicecommander lang auto|el|en
voicecommander live on|off|toggle
voicecommander status | quit | version
voicecommander doctor          # diagnostics: what was found and what is missing
```

## Settings: `~/.config/voicecommander/config.json`
| Key | Values |
|---|---|
| `language` | `auto` (Greek or English), `el`, `en` |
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
