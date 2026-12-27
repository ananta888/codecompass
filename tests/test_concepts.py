"""Language-neutral checks for mathematical concept and hierarchy extraction."""

import unicodedata
import unittest

from codecompass_slice.concepts import analyze


class ConceptRecognitionTests(unittest.TestCase):
    def test_equivalent_multilingual_terms(self):
        for question in (
            "Where are the zeros of the zeta function?",
            "Wo liegen die Nullstellen der Zetafunktion?",
            "Où sont les zéros de la fonction zêta ?",
            "¿Dónde están los ceros de la función zeta?",
        ):
            with self.subTest(question=question):
                result = analyze(question)
                self.assertEqual(set(result["concepts"]), {"zero", "zeta"})
                self.assertEqual(result["domains"][0], "math/number_theory/analytic_number_theory")
                self.assertIn("math/number_theory", result["domains"])
                self.assertEqual(result["domains"][-1], "math")
                self.assertTrue({"zeta", "zeros", "zero"} <= set(result["terms"]))

    def test_unicode_and_composed_identifiers(self):
        pairs = [
            ("M.linearIndependent_finrank", "Lineare Unabhängigkeit und Rang", "linear_independence"),
            ("Complex.realPart", "partie réelle", "real_part"),
            ("LFunction.nonVanishing", "no se anula la función L", "l_function"),
            ("zeta_zeros", "Zetafunktionsnullstellen", "zero"),
            ("Γ", "facteur gamma", "gamma"),
            ("criticalLine", "recta crítica", "critical_line"),
            ("EulerProduct", "produit d’Euler", "euler_product"),
            ("primeDistribution", "Verteilung der Primzahlen", "prime_distribution"),
        ]
        for identifier, question, concept in pairs:
            with self.subTest(identifier=identifier):
                self.assertIn(concept, analyze(identifier)["concepts"])
                self.assertIn(concept, analyze(question)["concepts"])
                self.assertEqual(analyze(question), analyze(unicodedata.normalize("NFD", question)))

    def test_expansion_targets_common_math_components(self):
        for text, term in (
            ("stetige Funktionen und Stetigkeit", "continuous"),
            ("convergencia de la serie", "tendsto"),
            ("Lineare Unabhängigkeit", "linearindependent"),
            ("¿Cómo demostrar una cota superior?", "upper"),
            ("Pourquoi la déterminante donne une borne inférieure ?", "lower"),
            ("Nullstellenfreiheit", "nonvanishing"),
            ("∀ x : ℂ, x.re ≤ 1", "real"),
            ("ℝ", "real"),
        ):
            with self.subTest(text=text):
                self.assertIn(term, analyze(text)["terms"])

    def test_hierarchy_and_multilabels(self):
        result = analyze("Lean.Mathlib.Tactic.linarith proves the determinant inequality")
        self.assertIn("math/logic/lean", result["domains"])
        self.assertIn("math/algebra/linear_algebra", result["domains"])
        self.assertIn("math/inequalities", result["domains"])
        for domain in result["domains"]:
            if "/" in domain:
                self.assertLess(result["domains"].index(domain), result["domains"].index(domain.rpartition("/")[0]))
        self.assertEqual(len(result["terms"]), len(set(result["terms"])))
        self.assertTrue(all(term.isascii() and term.islower() for term in result["terms"]))

    def test_suppress_substrings_and_weak_terms(self):
        for text in ("", "loadString", "indexOfZero", "outerField", "primeval", "Check user login", "class Foo"):
            self.assertEqual(analyze(text), {"concepts": [], "domains": [], "terms": []}, text)

    def test_bounded_input_and_cache_copies(self):
        self.assertFalse(analyze("x" * 4096 + " lemma")["concepts"])
        first = analyze("Lean axiom")
        first["terms"].clear()
        self.assertIn("axiom", analyze("Lean axiom")["terms"])
