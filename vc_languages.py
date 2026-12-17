#!/usr/bin/env python3
"""Γλώσσες του VoiceCommander.

Για κάθε γλώσσα του πίνακα LANGS: όνομα, φράση-οδηγός για τη στίξη του Whisper, φωνητικές
εντολές, κείμενα της ανάγνωσης και φωνή piper. Οποιαδήποτε άλλη γλώσσα του Whisper
(WHISPER_LANGS) δουλεύει κι αυτή στην υπαγόρευση και στην ανάγνωση (με φωνή piper, αν
υπάρχει, αλλιώς espeak-ng)· απλώς χωρίς δικές της φωνητικές εντολές.

Χωρίς εξαρτήσεις: το χρησιμοποιούν η υπηρεσία, το tray (Python συστήματος) και οι
εγκαταστάτες. «python3 vc_languages.py» τυπώνει «κωδικός<TAB>όνομα» για τις γλώσσες του πίνακα.
"""
import os
import unicodedata

# Όλες οι γλώσσες που αναγνωρίζει το Whisper (faster_whisper.tokenizer._LANGUAGE_CODES).
WHISPER_LANGS = (
    "af am ar as az ba be bg bn bo br bs ca cs cy da de el en es et eu fa fi fo fr gl gu ha haw he hi hr "
    "ht hu hy id is it ja jw ka kk km kn ko la lb ln lo lt lv mg mi mk ml mn mr ms mt my ne nl nn no oc "
    "pa pl ps pt ro ru sa sd si sk sl sn so sq sr su sv sw ta te tg th tk tl tr tt uk ur uz vi yi yo zh yue"
).split()

DEFAULT_LANGS = ["el", "en"]

# cmds: ολόκληρη η φράση → ενέργεια (newline | paragraph | tab | readnext)
# read: φράσεις που, στο τέλος μιας υπαγόρευσης στο τερματικό, ζητούν ανάγνωση της εξόδου
# say:  τι λέει η ανάγνωση όταν η εντολή δεν έβγαλε έξοδο, απέτυχε ή η έξοδος κόπηκε
# voice: φωνή piper (https://huggingface.co/rhasspy/piper-voices)
# junk: φράσεις που «φαντάζεται» το Whisper σε θόρυβο ή σιωπή
LANGS = {
    "el": {
        "name": "Ελληνικά",
        "prompt": "Γεια σας. Αυτό είναι ένα κείμενο με σωστά σημεία στίξης, τόνους και κεφαλαία.",
        "cmds": {"νέα γραμμή": "newline", "αλλαγή γραμμής": "newline", "νέα παράγραφος": "paragraph",
                 "ταμπ": "tab", "διάβασε την έξοδο": "readnext", "διάβασε το αποτέλεσμα": "readnext",
                 "διάβασέ το": "readnext", "διάβασε": "readnext", "διάβασέ μου": "readnext"},
        "read": ["διάβασε την έξοδο", "διάβασε το αποτέλεσμα"],
        "say": {"done": "Ολοκληρώθηκε.", "fail": "Σφάλμα, κωδικός {}.", "more": "Και άλλες {} γραμμές."},
        "voice": "el_GR-rapunzelina-low",
        "junk": ["υπότιτλοι authorwave", "υπότιτλοι", "ευχαριστώ πολύ", "ευχαριστώ",
                 "ευχαριστούμε για την παρακολούθηση"],
    },
    "en": {
        "name": "English",
        "prompt": "Hello. This is a sentence with proper punctuation and capitalization.",
        "cmds": {"new line": "newline", "newline": "newline", "new paragraph": "paragraph", "tab": "tab",
                 "read output": "readnext", "read the output": "readnext", "read it": "readnext",
                 "read it out": "readnext"},
        "read": ["read the output", "read output"],
        "say": {"done": "Done.", "fail": "Error, exit code {}.", "more": "And {} more lines."},
        "voice": "en_US-lessac-medium",
        "junk": ["thank you", "thanks for watching", "thank you for watching", "you"],
    },
    "de": {
        "name": "Deutsch",
        "prompt": "Hallo. Das ist ein Text mit korrekter Zeichensetzung und Großschreibung.",
        "cmds": {"neue zeile": "newline", "zeilenumbruch": "newline", "neuer absatz": "paragraph",
                 "ausgabe vorlesen": "readnext", "lies die ausgabe vor": "readnext", "lies das vor": "readnext"},
        "read": ["lies die ausgabe vor", "ausgabe vorlesen"],
        "say": {"done": "Fertig.", "fail": "Fehler, Code {}.", "more": "Und {} weitere Zeilen."},
        "voice": "de_DE-thorsten-medium",
        "junk": ["untertitel der amara.org-community", "untertitelung des zdf, 2020", "vielen dank fürs zuschauen"],
    },
    "fr": {
        "name": "Français",
        "prompt": "Bonjour. Ceci est un texte avec une ponctuation et des majuscules correctes.",
        "cmds": {"nouvelle ligne": "newline", "à la ligne": "newline", "nouveau paragraphe": "paragraph",
                 "lis la sortie": "readnext", "lire la sortie": "readnext", "lis le résultat": "readnext"},
        "read": ["lis la sortie", "lire la sortie", "lis le résultat"],
        "say": {"done": "Terminé.", "fail": "Erreur, code {}.", "more": "Et {} lignes de plus."},
        "voice": "fr_FR-siwis-medium",
        "junk": ["sous-titres réalisés par la communauté d'amara.org", "merci d'avoir regardé"],
    },
    "es": {
        "name": "Español",
        "prompt": "Hola. Este es un texto con puntuación y mayúsculas correctas.",
        "cmds": {"nueva línea": "newline", "salto de línea": "newline", "nuevo párrafo": "paragraph",
                 "lee la salida": "readnext", "leer la salida": "readnext", "lee el resultado": "readnext"},
        "read": ["lee la salida", "leer la salida", "lee el resultado"],
        "say": {"done": "Hecho.", "fail": "Error, código {}.", "more": "Y {} líneas más."},
        "voice": "es_ES-davefx-medium",
        "junk": ["subtítulos realizados por la comunidad de amara.org", "gracias por ver el video"],
    },
    "it": {
        "name": "Italiano",
        "prompt": "Ciao. Questo è un testo con punteggiatura e maiuscole corrette.",
        "cmds": {"nuova riga": "newline", "a capo": "newline", "nuovo paragrafo": "paragraph",
                 "leggi l'output": "readnext", "leggi il risultato": "readnext"},
        "read": ["leggi l'output", "leggi il risultato"],
        "say": {"done": "Fatto.", "fail": "Errore, codice {}.", "more": "E altre {} righe."},
        "voice": "it_IT-paola-medium",
        "junk": ["sottotitoli creati dalla comunità amara.org", "grazie per la visione"],
    },
    "pt": {
        "name": "Português",
        "prompt": "Olá. Este é um texto com pontuação e maiúsculas corretas.",
        "cmds": {"nova linha": "newline", "novo parágrafo": "paragraph",
                 "leia a saída": "readnext", "lê a saída": "readnext", "leia o resultado": "readnext"},
        "read": ["leia a saída", "lê a saída", "leia o resultado"],
        "say": {"done": "Concluído.", "fail": "Erro, código {}.", "more": "E mais {} linhas."},
        "voice": "pt_BR-faber-medium",
        "junk": ["legendas pela comunidade amara.org", "obrigado por assistir"],
    },
    "nl": {
        "name": "Nederlands",
        "prompt": "Hallo. Dit is een tekst met correcte interpunctie en hoofdletters.",
        "cmds": {"nieuwe regel": "newline", "nieuwe alinea": "paragraph",
                 "lees de uitvoer voor": "readnext", "lees de uitvoer": "readnext"},
        "read": ["lees de uitvoer voor", "lees de uitvoer"],
        "say": {"done": "Klaar.", "fail": "Fout, code {}.", "more": "En nog {} regels."},
        "voice": "nl_NL-mls-medium",
        "junk": ["ondertiteling door de amara.org gemeenschap", "bedankt voor het kijken"],
    },
    "pl": {
        "name": "Polski",
        "prompt": "Dzień dobry. To jest tekst z poprawną interpunkcją i wielkimi literami.",
        "cmds": {"nowa linia": "newline", "nowy wiersz": "newline", "nowy akapit": "paragraph",
                 "przeczytaj wynik": "readnext", "odczytaj wynik": "readnext"},
        "read": ["przeczytaj wynik", "odczytaj wynik"],
        "say": {"done": "Gotowe.", "fail": "Błąd, kod {}.", "more": "I jeszcze wierszy: {}."},
        "voice": "pl_PL-darkman-medium",
        "junk": ["napisy stworzone przez społeczność amara.org", "dziękuję za obejrzenie"],
    },
    "ru": {
        "name": "Русский",
        "prompt": "Здравствуйте. Это текст с правильной пунктуацией и заглавными буквами.",
        "cmds": {"новая строка": "newline", "новый абзац": "paragraph",
                 "прочитай вывод": "readnext", "прочитай результат": "readnext"},
        "read": ["прочитай вывод", "прочитай результат"],
        "say": {"done": "Готово.", "fail": "Ошибка, код {}.", "more": "И ещё строк: {}."},
        "voice": "ru_RU-irina-medium",
        "junk": ["продолжение следует", "субтитры сделал dimatorzok", "спасибо за просмотр"],
    },
    "uk": {
        "name": "Українська",
        "prompt": "Добрий день. Це текст із правильною пунктуацією та великими літерами.",
        "cmds": {"новий рядок": "newline", "новий абзац": "paragraph",
                 "прочитай вивід": "readnext", "прочитай результат": "readnext"},
        "read": ["прочитай вивід", "прочитай результат"],
        "say": {"done": "Готово.", "fail": "Помилка, код {}.", "more": "І ще рядків: {}."},
        "voice": "uk_UA-ukrainian_tts-medium",
        "junk": ["дякую за перегляд"],
    },
    "bg": {
        "name": "Български",
        "prompt": "Здравейте. Това е текст с правилна пунктуация и главни букви.",
        "cmds": {"нов ред": "newline", "нов абзац": "paragraph",
                 "прочети изхода": "readnext", "прочети резултата": "readnext"},
        "read": ["прочети изхода", "прочети резултата"],
        "say": {"done": "Готово.", "fail": "Грешка, код {}.", "more": "И още редове: {}."},
        "voice": "bg_BG-dimitar-medium",
        "junk": [],
    },
    "tr": {
        "name": "Türkçe",
        "prompt": "Merhaba. Bu, doğru noktalama işaretleri ve büyük harflerle yazılmış bir metindir.",
        "cmds": {"yeni satır": "newline", "yeni paragraf": "paragraph",
                 "çıktıyı oku": "readnext", "sonucu oku": "readnext"},
        "read": ["çıktıyı oku", "sonucu oku"],
        "say": {"done": "Tamamlandı.", "fail": "Hata, kod {}.", "more": "Ve {} satır daha."},
        "voice": "tr_TR-dfki-medium",
        "junk": [],
    },
    "ro": {
        "name": "Română",
        "prompt": "Bună ziua. Acesta este un text cu punctuație și majuscule corecte.",
        "cmds": {"rând nou": "newline", "linie nouă": "newline", "paragraf nou": "paragraph",
                 "citește rezultatul": "readnext", "citește ieșirea": "readnext"},
        "read": ["citește rezultatul", "citește ieșirea"],
        "say": {"done": "Gata.", "fail": "Eroare, cod {}.", "more": "Și încă {} rânduri."},
        "voice": "ro_RO-mihai-medium",
        "junk": [],
    },
    "cs": {
        "name": "Čeština",
        "prompt": "Dobrý den. Toto je text se správnou interpunkcí a velkými písmeny.",
        "cmds": {"nový řádek": "newline", "nový odstavec": "paragraph",
                 "přečti výstup": "readnext", "přečti výsledek": "readnext"},
        "read": ["přečti výstup", "přečti výsledek"],
        "say": {"done": "Hotovo.", "fail": "Chyba, kód {}.", "more": "A další řádky: {}."},
        "voice": "cs_CZ-jirka-medium",
        "junk": [],
    },
    "sv": {
        "name": "Svenska",
        "prompt": "Hej. Det här är en text med korrekt interpunktion och versaler.",
        "cmds": {"ny rad": "newline", "nytt stycke": "paragraph",
                 "läs upp utdata": "readnext", "läs upp resultatet": "readnext"},
        "read": ["läs upp utdata", "läs upp resultatet"],
        "say": {"done": "Klart.", "fail": "Fel, kod {}.", "more": "Och {} rader till."},
        "voice": "sv_SE-nst-medium",
        "junk": [],
    },
}

# Το σύστημα γραφής κάθε γλώσσας (πρώτη λέξη του ονόματος Unicode των γραμμάτων της)·
# όσες λείπουν γράφονται με λατινικά.
SCRIPTS = {
    "el": "GREEK",
    **dict.fromkeys(("ru", "uk", "bg", "sr", "mk", "be", "kk", "ba", "tt", "tg", "mn"), "CYRILLIC"),
    **dict.fromkeys(("ar", "fa", "ur", "ps", "sd"), "ARABIC"),
    **dict.fromkeys(("he", "yi"), "HEBREW"),
    **dict.fromkeys(("hi", "mr", "ne", "sa"), "DEVANAGARI"),
    **dict.fromkeys(("zh", "yue", "ja"), "CJK"), "ko": "HANGUL",
    "th": "THAI", "ka": "GEORGIAN", "hy": "ARMENIAN", "bn": "BENGALI", "as": "BENGALI", "ta": "TAMIL",
    "te": "TELUGU", "kn": "KANNADA", "ml": "MALAYALAM", "gu": "GUJARATI", "pa": "GURMUKHI",
    "si": "SINHALA", "my": "MYANMAR", "km": "KHMER", "lo": "LAO", "bo": "TIBETAN", "am": "ETHIOPIC",
}
_SCRIPT_ALIAS = {"HIRAGANA": "CJK", "KATAKANA": "CJK", "GREEK": "GREEK"}


def name(code: str) -> str:
    return LANGS[code]["name"] if code in LANGS else code


def valid(code: str) -> bool:
    return code in WHISPER_LANGS


def parse_list(s) -> list[str]:
    """«el,en de» ή ['el','en'] → ['el','en','de'] χωρίς διπλότυπα· ValueError για άγνωστους κωδικούς."""
    items = s if isinstance(s, (list, tuple)) else s.replace(",", " ").split()
    out = []
    for c in items:
        c = str(c).strip().lower()
        if not c:
            continue
        if not valid(c):
            raise ValueError(c)
        if c not in out:
            out.append(c)
    return out


def configured(cfg: dict) -> list[str]:
    """Οι γλώσσες της αυτόματης αναγνώρισης ([] = όλες)."""
    try:
        return parse_list(cfg.get("languages", DEFAULT_LANGS))
    except ValueError:
        return list(DEFAULT_LANGS)


def locale_lang() -> str:
    for v in ("LC_ALL", "LC_MESSAGES", "LANG"):
        c = os.environ.get(v, "").split("_")[0].split(".")[0].lower()
        if c and c not in ("c", "posix"):
            return c
    return ""


def main_lang(cfg: dict) -> str:
    """Η «κύρια» γλώσσα: η σταθερή γλώσσα, αλλιώς του συστήματος αν είναι στη λίστα, αλλιώς η πρώτη."""
    if cfg.get("language", "auto") != "auto":
        return cfg["language"]
    langs = configured(cfg)
    loc = locale_lang()
    if loc in langs or (not langs and valid(loc)):
        return loc
    return langs[0] if langs else "en"


def pick_language(probs: dict, allowed: list[str], prev: str | None = None, margin: float = 0.2) -> str | None:
    """Η πιθανότερη από τις επιτρεπόμενες γλώσσες. Αν η γλώσσα της προηγούμενης φράσης είναι
    σχεδόν το ίδιο πιθανή (διαφορά < margin), κρατιέται αυτή (π.χ. πολύ σύντομες φράσεις)."""
    cand = {c: float(probs.get(c, 0.0)) for c in allowed} if allowed else {c: float(p) for c, p in probs.items()}
    if not cand:
        return None
    total = sum(cand.values())
    if total <= 0:
        return prev if prev in cand else next(iter(cand))
    norm = {c: p / total for c, p in cand.items()}
    best = max(norm, key=norm.get)  # σε ισοπαλία κερδίζει η πρώτη της λίστας
    if prev in norm and norm[best] - norm[prev] < margin:
        return prev
    return best


def script_of(text: str) -> str | None:
    """Το κυρίαρχο σύστημα γραφής των γραμμάτων ενός κειμένου."""
    counts: dict[str, int] = {}
    for ch in text:
        if not ch.isalpha():
            continue
        try:
            s = unicodedata.name(ch).split()[0]
        except ValueError:
            continue
        s = _SCRIPT_ALIAS.get(s, s)
        counts[s] = counts.get(s, 0) + 1
    if not counts:
        return None
    if counts.get("GREEK", 0) * 2 >= counts.get("LATIN", 0) and "GREEK" in counts:
        return "GREEK"  # ελληνικό κείμενο με λίγες λατινικές λέξεις (εντολές, ονόματα αρχείων)
    return max(counts, key=counts.get)


def text_lang(text: str, langs: list[str], prefer: str = "") -> str | None:
    """Σε ποια γλώσσα να διαβαστεί μια γραμμή: από τις ρυθμισμένες, όποια γράφεται με το
    σύστημα γραφής της· προτιμάται η κύρια γλώσσα, μετά (για λατινικά) τα Αγγλικά."""
    s = script_of(text)
    if s is None:
        return None
    cand = [c for c in langs if SCRIPTS.get(c, "LATIN") == s]
    if prefer in cand:
        return prefer
    if s == "LATIN" and ("en" in cand or not cand):
        return "en"
    return cand[0] if cand else None


def say_text(code: str) -> dict:
    return LANGS.get(code, LANGS["en"])["say"]


def prompt(code: str | None) -> str:
    return LANGS[code]["prompt"] if code in LANGS else ""


def voice_commands() -> dict:
    out = {}
    for d in LANGS.values():
        out.update(d["cmds"])
    return out


def read_suffixes() -> tuple:
    return tuple(sorted({p for d in LANGS.values() for p in d["read"]}, key=len, reverse=True))


def hallucinations() -> set:
    return {p for d in LANGS.values() for p in d["junk"]}


def piper_path(key: str) -> str:
    """«de_DE-thorsten-medium» → «de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx»."""
    loc, rest = key.split("-", 1)
    voice, quality = rest.rsplit("-", 1)
    return f"{loc.split('_')[0]}/{loc}/{voice}/{quality}/{key}.onnx"


def best_voice(code: str, catalog: dict) -> str | None:
    """Φωνή piper για γλώσσα εκτός πίνακα, από το voices.json: πρώτα medium, μετά high/low/x_low."""
    rank = {"medium": 0, "high": 1, "low": 2, "x_low": 3}
    keys = [k for k, v in catalog.items() if v.get("language", {}).get("family") == code]
    keys.sort(key=lambda k: (rank.get(catalog[k].get("quality"), 9), k))
    return keys[0] if keys else None


if __name__ == "__main__":
    for c, d in LANGS.items():
        print(f"{c}\t{d['name']}")
