# VoiceCommander 🎙

[English](README.md) | **Ελληνικά**

Υπαγόρευση **Ελληνικά & English** σε οποιαδήποτε εφαρμογή Linux (text editor, LibreOffice Writer,
τερματικό/bash, browser…). Η αναγνώριση γίνεται **τοπικά** με Whisper (faster-whisper), χωρίς internet και χωρίς cloud.

## Συμβατότητα

| | |
|---|---|
| **Διανομές** | Debian, Ubuntu, Mint, Pop!_OS, Zorin, elementary, Fedora, RHEL/Alma/Rocky (με EPEL), Arch, Manjaro, EndeavourOS, openSUSE, Void, Solus, Gentoo, Clear Linux. Immutable (Silverblue/Kinoite/Bazzite) και NixOS: με οδηγίες |
| **Επιφάνειες** (Ctrl+Alt+V αυτόματα) | KDE Plasma, GNOME, XFCE, Cinnamon, MATE, Budgie, Pantheon, Unity, COSMIC, LXQt, Sway, i3, Hyprland |
| **Συνεδρία** | X11 και Wayland |
| **Επεξεργαστής** | x86_64 και ARM64 (π.χ. Raspberry Pi 4/5 με 64-bit OS) |
| **Κάρτα γραφικών** | NVIDIA → επιτάχυνση CUDA. AMD / Intel / χωρίς κάρτα → CPU |
| **Python** | ανεξάρτητη από τη διανομή: το installer φέρνει δική του Python 3.12 (μέσω `uv`) |

Δεν υποστηρίζονται: 32-bit συστήματα και διανομές με musl (Alpine). Για αυτές προτείνεται distrobox.

### Αυτόματη προσαρμογή στο υλικό
| Υλικό | Μοντέλο |
|---|---|
| NVIDIA ≥ 3.5 GB VRAM | large-v3-turbo (float16), η καλύτερη ακρίβεια |
| NVIDIA 2–3.5 GB | large-v3-turbo (int8) |
| CPU ≥ 16 νήματα & ≥ 16 GB RAM | medium |
| Τυπικός CPU | small |
| Αδύναμο σύστημα (< 3 GB RAM) | base |

Η CUDA ελέγχεται σε ξεχωριστή διεργασία. Αν λείπουν βιβλιοθήκες ή ο οδηγός είναι παλιός, η εφαρμογή περνά αθόρυβα σε CPU.

### Πώς γράφει το κείμενο
- **X11**: `xdotool type`, που γράφει απευθείας τους χαρακτήρες (και Ελληνικά).
- **Wayland** (όλοι οι compositors): αντιγραφή στο πρόχειρο, μετά **Shift+Insert** από ενσωματωμένο
  εικονικό πληκτρολόγιο (`/dev/uinput`). Δεν εξαρτάται από τη διάταξη πληκτρολογίου.
  Το προηγούμενο περιεχόμενο του πρόχειρου επαναφέρεται.
- Εναλλακτικές: `wtype`, `ydotool`. Αν δεν υπάρχει τίποτα, το κείμενο μπαίνει στο πρόχειρο και εμφανίζεται ειδοποίηση.

## Εγκατάσταση

### Με μία εντολή
```bash
curl -fsSL https://raw.githubusercontent.com/DeltaSoft-Amiga/VoiceCommander/main/get.sh | bash
```
Κατεβάζει την τελευταία έκδοση και την εγκαθιστά. Η ίδια εντολή κάνει και **ενημέρωση**.
Επιλογές περνούν έτσι: `… | bash -s -- --cpu --lang=el`

### Γραφικά (προτείνεται)
Κατεβάστε το `VoiceCommander-*.tar.gz` από τα [Releases](https://github.com/DeltaSoft-Amiga/VoiceCommander/releases/latest),
αποσυμπιέστε το και κάντε διπλό κλικ στο **«Εγκατάσταση VoiceCommander»** μέσα στον φάκελο. Ανοίγει οδηγός που:
1. δείχνει το σύστημα και την κάρτα γραφικών που εντοπίστηκαν,
2. σας αφήνει να επιλέξετε: πακέτα συστήματος, Ctrl+Alt+V, αυτόματη εκκίνηση, επιτάχυνση NVIDIA,
3. ρωτά τη γλώσσα (Αυτόματα / Ελληνικά / English),
4. ζητά τον κωδικό **μία φορά**, με το παράθυρο κωδικού του συστήματος (polkit),
5. δείχνει μπάρα προόδου μέχρι να είναι έτοιμο και το μοντέλο φωνής.

Μετά την εγκατάσταση, στο μενού εφαρμογών υπάρχει η επιλογή **«VoiceCommander — Ενημέρωση / Απεγκατάσταση»**.

Αν ο διαχειριστής αρχείων δεν το εκτελεί με διπλό κλικ:
- **Thunar (XFCE), Nemo (Cinnamon), Caja (MATE), Dolphin (KDE)**: απαντήστε «Εκτέλεση» ή «Εμπιστοσύνη και εκκίνηση» στο μήνυμα που εμφανίζεται.
- **Nautilus (GNOME)**: δεξί κλικ στο `install-gui.sh` → «Εκτέλεση ως πρόγραμμα». Αλλιώς, από τερματικό: `./install-gui.sh`

Ο οδηγός χρησιμοποιεί `kdialog` (KDE) ή `zenity` (υπόλοιπα περιβάλλοντα). Αν δεν υπάρχει κανένα από τα δύο, ανοίγει
αυτόματα τερματικό με την εγκατάσταση κειμένου.

### Από τερματικό
```bash
./install.sh            # ως κανονικός χρήστης (όχι sudo)· ζητά κωδικό μόνο για πακέτα συστήματος
./install.sh --cpu      # χωρίς GPU
./install.sh --lang=el  # προεπιλεγμένη γλώσσα: auto | el | en
./install.sh --uninstall # απεγκατάσταση (κρατά ρυθμίσεις και μοντέλα)
./install.sh --purge     # πλήρης διαγραφή: ρυθμίσεις, μοντέλα φωνής, κανόνας udev
```
Άλλες επιλογές: `--skip-deps`, `--no-shortcut`, `--no-autostart`, `--no-start`, `--wait-model`, `--version`.

Στα **Sway, i3, Hyprland** η συντόμευση προστίθεται στο αρχείο ρυθμίσεων σας, μέσα σε σημάδια
`# >>> voicecommander >>>` ώστε να αφαιρείται καθαρά στην απεγκατάσταση.

## Χρήση
1. Πατήστε **Ctrl+Alt+V** (θα ακούσετε «μπιπ») και μιλήστε.
2. Πατήστε ξανά **Ctrl+Alt+V**: το κείμενο γράφεται εκεί που βρίσκεται ο κέρσορας.

### Ζωντανή γραφή (προεπιλογή)
Το κείμενο γράφεται **ενώ μιλάτε**: κάθε φορά που κάνετε μικρή παύση (~0,6 s), η φράση που μόλις είπατε
μεταγράφεται και γράφεται αμέσως. Το δεύτερο Ctrl+Alt+V γράφει ό,τι έχει μείνει και σταματά.
- Η γλώσσα κλειδώνει στην πρώτη φράση κάθε υπαγόρευσης (στη ρύθμιση «Αυτόματα»).
- Οι φωνητικές εντολές λέγονται ως ξεχωριστή φράση, με παύση πριν και μετά.
- Ό,τι γραφτεί δεν διορθώνεται αργότερα. Αν προτιμάτε όλο το κείμενο μαζί στο τέλος (λίγο πιο ακριβές),
  απενεργοποιήστε τη από το εικονίδιο (**«Ζωντανή γραφή»**) ή με `voicecommander live off`.

Φωνητικές εντολές (ολόκληρη η φράση): «νέα γραμμή» / "new line", «νέα παράγραφος», «tab».
Στο τερματικό αφαιρείται η τελική τελεία και **δεν** πατιέται ποτέ Enter, για ασφάλεια.

```bash
voicecommander toggle | start | stop | cancel
voicecommander lang auto|el|en
voicecommander live on|off|toggle   # ζωντανή γραφή
voicecommander status | quit
voicecommander doctor          # διάγνωση: τι βρέθηκε και τι λείπει
```

## Ρυθμίσεις: `~/.config/voicecommander/config.json`
| Κλειδί | Τιμές |
|---|---|
| `language` | `auto` (Ελληνικά ή Αγγλικά), `el`, `en` |
| `model` | `auto`, `tiny`, `base`, `small`, `medium`, `large-v3`, `large-v3-turbo` |
| `device` | `auto`, `cuda`, `cpu` |
| `audio_backend` | `auto` (pw-record → parecord → arecord → ffmpeg) ή ένα συγκεκριμένο |
| `typing_method` | `auto`, `xdotool`, `paste`, `wtype`, `clipboard` |
| `sounds`, `notifications`, `tray` | `true` / `false` |
| `max_seconds` | μέγιστη διάρκεια ηχογράφησης (χωρίς ζωντανή γραφή) |
| `live` | `true` / `false`: ζωντανή γραφή |
| `live_pause_ms` | πόση παύση κλείνει μια φράση (προεπιλογή 600) |
| `live_max_chunk_s` | μέγιστη φράση χωρίς παύση, σε δευτερόλεπτα (15) |
| `live_max_seconds` | μέγιστη διάρκεια ζωντανής υπαγόρευσης (1800) |

Μετά από αλλαγή: `voicecommander quit; voicecommander daemon &`

## Αντιμετώπιση προβλημάτων
- Ξεκινήστε πάντα με `voicecommander doctor`.
- «Το μικρόφωνο δεν δίνει ήχο»: ελέγξτε σίγαση και προεπιλεγμένη συσκευή εισόδου στις ρυθμίσεις ήχου.
- **GNOME**: για το εικονίδιο tray χρειάζεται η επέκταση *AppIndicator* (το Ubuntu την έχει ήδη).
  Χωρίς αυτήν, η εφαρμογή λειτουργεί κανονικά με ήχους και ειδοποιήσεις.
- **Wayland / KDE**: μετά την πρώτη εγκατάσταση κάντε μία αποσύνδεση/σύνδεση.
- Καταγραφή: `~/.local/state/voicecommander/daemon.log`
- **Arch**: αν αποτύχουν πακέτα, τρέξτε πρώτα `sudo pacman -Syu`.
- **NixOS**: χρειάζονται `programs.nix-ld.enable = true;` και `hardware.uinput.enable = true;`.

## Αναφορά προβλήματος
Ανοίξτε ένα [issue](https://github.com/DeltaSoft-Amiga/VoiceCommander/issues) και επικολλήστε την έξοδο του
`voicecommander doctor` και τις τελευταίες γραμμές του `daemon.log`.

## Άδεια
GPL-3.0-or-later. Χρησιμοποιεί τα [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT)
και τα μοντέλα [Whisper](https://github.com/openai/whisper) της OpenAI (MIT).
