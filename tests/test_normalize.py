"""Tests for the shared QA/normalization primitives and the dedupe pass."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from parsers import extraction as ex  # noqa: E402
from medical_wordbank.schema import CanonicalRecord  # noqa: E402
from pipeline.normalize import normalize_records  # noqa: E402


class RejectTerm(unittest.TestCase):
    def test_rejects_nonterms(self):
        for junk in ["5 mcg", "0.8 mL", "21", "W", "DT", "IG", "D614", "W-135",
                     "H5", "- IM", "IG IM", "waist circumference", "Cluster Analysis",
                     "Survival Curve", "physical exam", ""]:
            self.assertTrue(ex.reject_term(junk), f"should reject: {junk!r}")

    def test_keeps_real_terms(self):
        for good in ["metoprolol", "Staphylococcus aureus", "MMR", "BCG", "T3",
                     "B12", "HbA1c", "myocardial infarction", "Sjögren", "PCV13",
                     "Glasgow Coma Scale", "Apgar Score"]:
            self.assertFalse(ex.reject_term(good), f"should keep: {good!r}")


class ParensAndSingular(unittest.TestCase):
    def test_strip_parens(self):
        self.assertEqual(ex.strip_parens("Skate (Fish)"), "Skate")
        self.assertEqual(ex.strip_parens("Biofeedback (Psychology)"), "Biofeedback")

    def test_safe_singularize_maps(self):
        self.assertEqual(ex.singularize("Meningitides"), "Meningitis")
        self.assertEqual(ex.singularize("Carcinomata"), "Carcinoma")
        self.assertEqual(ex.singularize("Colonoscopies"), "Colonoscopy")
        self.assertEqual(ex.singularize("Atrophies"), "Atrophy")
        # must NOT corrupt Latin/singular-looking words
        self.assertEqual(ex.singularize("Meningitis"), "Meningitis")
        self.assertEqual(ex.singularize("Herpes"), "Herpes")

    def test_singular_candidates(self):
        self.assertIn("leukemia", ex.singular_candidates("leukemias"))
        self.assertIn("syndrome", ex.singular_candidates("syndromes"))
        self.assertIn("abscess", ex.singular_candidates("abscesses"))


class OrdinaryEnglishFilter(unittest.TestCase):
    """The product is SPECIALTY vocabulary — words the recognizer already knows
    add nothing and can bias it. See pipeline/gen_common_english.py."""

    def _rec(self, term, category="diseases", source="MeSH", brand=False):
        r = CanonicalRecord(term=term, category=category, source=source)
        r.is_brand_name = brand
        return r

    def test_drops_ordinary_english(self):
        from pipeline.normalize import is_ordinary_english
        for w in ["heart", "pain", "cancer", "milk", "shock", "the heart"]:
            self.assertTrue(is_ordinary_english(self._rec(w)), f"should drop: {w!r}")

    def test_keeps_specialty_vocabulary(self):
        from pipeline.normalize import is_ordinary_english
        for w in ["pheochromocytoma", "metoprolol", "epistaxis", "thoracentesis",
                  "atrial fibrillation", "Pseudopseudohypoparathyroidism"]:
            self.assertFalse(is_ordinary_english(self._rec(w)), f"should keep: {w!r}")

    def test_no_exemption_for_common_drugs(self):
        # No special pleading: a common drug goes even though it's Top-250.
        from pipeline.normalize import is_ordinary_english
        self.assertTrue(is_ordinary_english(
            self._rec("aspirin", category="medications", source="Drugs@FDA|ClinCalc Top 250")))
        # ...but a drug the recognizer actually fumbles stays, Top 250 or not
        self.assertFalse(is_ordinary_english(
            self._rec("metoprolol", category="medications", source="ClinCalc Top 250")))

    def test_capitalisation_carrying_categories_are_exempt(self):
        # Both exemptions rest on one principle: the capitalisation is the
        # payload, so the term is new information even when every lowercase
        # homograph is ordinary. Dictation writes "bid", "mayo scissors",
        # "chance fracture" — we teach BID, Mayo scissors, Chance fracture.
        from pipeline.normalize import is_ordinary_english
        for t in ["BID", "MI", "PRN"]:
            self.assertFalse(is_ordinary_english(self._rec(t, category="abbreviations")), t)
        for t in ["Mayo scissors", "Chance fracture", "Ham test", "Cooper ligament", "Bell palsy"]:
            self.assertFalse(is_ordinary_english(self._rec(t, category="eponyms")), t)

    def test_exemption_does_not_leak_to_other_categories(self):
        # MeSH ships Title Case ("Heart Failure"), so the carve-out must be by
        # category, never by capitalisation — otherwise it would gut the filter.
        from pipeline.normalize import is_ordinary_english
        self.assertTrue(is_ordinary_english(self._rec("Heart Failure", category="diseases")))
        self.assertTrue(is_ordinary_english(self._rec("Chest Pain", category="diseases")))

    def test_phrase_kept_only_if_some_word_is_unique(self):
        from pipeline.normalize import is_ordinary_english
        # every word ordinary -> nothing new -> drop
        self.assertTrue(is_ordinary_english(self._rec("heart failure")))
        # one unfamiliar word -> earns its place
        self.assertFalse(is_ordinary_english(self._rec("atrial fibrillation")))


class NormalizePass(unittest.TestCase):
    def _rec(self, term, category="diseases", source="MeSH"):
        return CanonicalRecord(term=term, category=category, source=source)

    def test_drops_plural_when_singular_present(self):
        recs = [self._rec("Resorption"), self._rec("Resorptions"),
                self._rec("Pheochromocytoma"), self._rec("Pheochromocytomas")]
        kept, stats = normalize_records(recs)
        terms = {r.term for r in kept}
        self.assertEqual(terms, {"Resorption", "Pheochromocytoma"})
        self.assertEqual(stats["plural_dupes"], 2)

    def test_keeps_standalone_plural_with_no_singular(self):
        # "Ascites" has no "Ascite" in the corpus -> must survive
        kept, _ = normalize_records([self._rec("Ascites"), self._rec("Mumps")])
        self.assertEqual({r.term for r in kept}, {"Ascites", "Mumps"})

    def test_rejects_and_strips(self):
        recs = [self._rec("Skate (Fish)", category="microbiology"),
                self._rec("5 mcg", category="medications"),
                self._rec("metoprolol", category="medications")]
        kept, stats = normalize_records(recs)
        terms = {r.term for r in kept}
        self.assertIn("Skate", terms)          # parens stripped, term kept
        self.assertIn("metoprolol", terms)
        self.assertNotIn("5 mcg", terms)        # rejected
        self.assertGreaterEqual(stats["rejected"], 1)

    def test_dedupe_keeps_first_surface_but_merges_provenance(self):
        # First record wins the surface form and category; the duplicate's
        # provenance is absorbed, not discarded.
        recs = [self._rec("Cholecystectomy", source="MeSH"),
                self._rec("cholecystectomy", source="ICD-10-CM")]
        kept, _ = normalize_records(recs)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].term, "Cholecystectomy")
        self.assertEqual(kept[0].source, "MeSH|ICD-10-CM")

    def test_dedupe_merges_priority_specialty_and_definition(self):
        # This is the bug that hid 493 Top-250 drugs: the later record carried
        # priority/specialty that a plain discard would have thrown away.
        a = self._rec("metoprolol", category="medications", source="Drugs@FDA")
        a.priority, a.specialty, a.definition = 70, [], ""
        b = self._rec("Metoprolol", category="medications", source="ClinCalc Top 250")
        b.priority, b.specialty, b.definition = 95, ["Cardiology"], "beta blocker"
        kept, _ = normalize_records([a, b])
        self.assertEqual(len(kept), 1)
        merged = kept[0]
        self.assertEqual(merged.term, "metoprolol")            # first surface kept
        self.assertEqual(merged.priority, 95)                   # best priority wins
        self.assertEqual(merged.specialty, ["Cardiology"])      # specialties unioned
        self.assertEqual(merged.definition, "beta blocker")     # definition filled in
        self.assertIn("ClinCalc Top 250", merged.source)         # provenance retained


if __name__ == "__main__":
    unittest.main(verbosity=2)
