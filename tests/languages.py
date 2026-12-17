#!/usr/bin/env python3
"""Έλεγχοι των γλωσσών (vc_languages.py) και της χρήσης τους στο voicecommander.py."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()   # να μην αγγίξει τις ρυθμίσεις του χρήστη
import vc_languages as L  # noqa: E402
import voicecommander as vc  # noqa: E402


class Table(unittest.TestCase):
    def test_entries_complete(self):
        for code, d in L.LANGS.items():
            with self.subTest(code=code):
                self.assertIn(code, L.WHISPER_LANGS)
                self.assertTrue(d["name"] and d["prompt"] and d["voice"].startswith(code + "_"))
                self.assertEqual(set(d["say"]), {"done", "fail", "more"})
                self.assertIn("{}", d["say"]["fail"])
                self.assertIn("{}", d["say"]["more"])
                self.assertTrue(set(d["cmds"].values()) <= {"newline", "paragraph", "tab", "readnext"})
                self.assertIn("newline", d["cmds"].values())
                for p in list(d["cmds"]) + d["read"] + d["junk"]:
                    self.assertEqual(p, p.lower().strip())
                for p in d["read"]:
                    self.assertEqual(d["cmds"].get(p), "readnext", p)

    def test_no_conflicting_commands(self):
        seen = {}
        for d in L.LANGS.values():
            for p, a in d["cmds"].items():
                self.assertEqual(seen.setdefault(p, a), a, p)

    def test_read_suffixes_longest_first(self):
        s = L.read_suffixes()
        self.assertEqual(list(s), sorted(s, key=len, reverse=True))

    def test_parse_list(self):
        self.assertEqual(L.parse_list("el, EN de el"), ["el", "en", "de"])
        self.assertEqual(L.parse_list(["fr"]), ["fr"])
        with self.assertRaises(ValueError):
            L.parse_list("el,xx")

    def test_piper_path(self):
        self.assertEqual(L.piper_path("de_DE-thorsten-medium"), "de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx")
        self.assertEqual(L.piper_path("en_GB-northern_english_male-medium"),
                         "en/en_GB/northern_english_male/medium/en_GB-northern_english_male-medium.onnx")

    def test_best_voice(self):
        cat = {"xx_A-b-low": {"language": {"family": "xx"}, "quality": "low"},
               "xx_A-a-medium": {"language": {"family": "xx"}, "quality": "medium"},
               "yy_B-c-medium": {"language": {"family": "yy"}, "quality": "medium"}}
        self.assertEqual(L.best_voice("xx", cat), "xx_A-a-medium")
        self.assertIsNone(L.best_voice("zz", cat))


class Detection(unittest.TestCase):
    def test_restricted_to_allowed(self):
        probs = {"el": 0.2, "en": 0.1, "it": 0.6, "de": 0.1}
        self.assertEqual(L.pick_language(probs, ["el", "en"]), "el")
        self.assertEqual(L.pick_language(probs, ["el", "en", "de", "it"]), "it")
        self.assertEqual(L.pick_language(probs, []), "it")

    def test_keeps_previous_when_unsure(self):   # ίδια συμπεριφορά με την παλιά (el/en, 0.4–0.6)
        self.assertEqual(L.pick_language({"el": 0.55, "en": 0.45}, ["el", "en"], prev="en"), "en")
        self.assertEqual(L.pick_language({"el": 0.65, "en": 0.35}, ["el", "en"], prev="en"), "el")
        self.assertEqual(L.pick_language({"el": 0.5, "en": 0.5}, ["el", "en"]), "el")
        self.assertEqual(L.pick_language({}, ["el", "en"], prev="en"), "en")

    def test_main_lang(self):
        os.environ["LANG"] = "de_DE.UTF-8"
        os.environ.pop("LC_ALL", None)
        os.environ.pop("LC_MESSAGES", None)
        self.assertEqual(L.main_lang({"language": "auto", "languages": ["el", "de"]}), "de")
        self.assertEqual(L.main_lang({"language": "auto", "languages": ["el", "en"]}), "el")
        self.assertEqual(L.main_lang({"language": "fr", "languages": ["el", "en"]}), "fr")


class Reading(unittest.TestCase):
    def test_text_lang_by_script(self):
        langs = ["el", "en", "ru", "de"]
        self.assertEqual(L.text_lang("Καλημέρα κόσμε", langs), "el")
        self.assertEqual(L.text_lang("ls: cannot access 'x'", langs), "en")
        self.assertEqual(L.text_lang("ls: cannot access 'x'", langs, prefer="de"), "de")
        self.assertEqual(L.text_lang("Привет, мир", langs), "ru")
        self.assertEqual(L.text_lang("Αρχείο config.json δεν βρέθηκε", langs), "el")
        self.assertIsNone(L.text_lang("12345 ---", langs))
        self.assertIsNone(L.text_lang("Привет", ["el", "en"]))
        self.assertEqual(L.text_lang("hello", ["el"]), "en")

    def test_chunks_default_el_en(self):   # όπως πριν: ελληνικά → el, λατινικά → en
        out = list(vc.Speaker.chunks("Γεια σου\nhello world\n42", "el"))
        self.assertEqual(out, [("el", "Γεια σου"), ("en", "hello world 42")])

    def test_chunks_more_languages(self):
        out = list(vc.Speaker.chunks("Fehler beim Öffnen\nΤέλος\nГотово", "de", ["el", "de", "ru"]))
        self.assertEqual([c[0] for c in out], ["de", "el", "ru"])

    def test_output_speech_translated(self):
        self.assertEqual(vc.output_speech("", 0, "de", 100), "Fertig.")
        self.assertEqual(vc.output_speech("", 2, "fr", 100), "Erreur, code 2.")
        self.assertEqual(vc.output_speech("", 0, "sw", 100), "Done.")   # χωρίς μετάφραση → English
        self.assertEqual(vc.output_speech("", 0, "el", 100), "Ολοκληρώθηκε.")


class Commands(unittest.TestCase):
    def test_old_commands_still_work(self):
        for p, a in {"νέα γραμμή": "newline", "new line": "newline", "tab": "tab", "ταμπ": "tab",
                     "διάβασέ το": "readnext", "read it out": "readnext"}.items():
            self.assertEqual(vc.VOICE_COMMANDS.get(p), a, p)

    def test_new_languages(self):
        self.assertEqual(vc.VOICE_COMMANDS.get("neue zeile"), "newline")
        self.assertEqual(vc.VOICE_COMMANDS.get("nouveau paragraphe"), "paragraph")
        self.assertIn("lies die ausgabe vor", vc.READ_SUFFIXES)
        self.assertIn("untertitel der amara.org-community", vc.HALLUCINATIONS)
        self.assertIn("ευχαριστώ", vc.HALLUCINATIONS)


if __name__ == "__main__":
    unittest.main(verbosity=1)
