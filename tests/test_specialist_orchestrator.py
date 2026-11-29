import unittest

from core.specialist_orchestrator import SpecialistOrchestrator


class TestSpecialistRouting(unittest.TestCase):
    def test_start_is_not_misread_as_star(self):
        router = SpecialistOrchestrator()
        self.assertEqual(router.classify_intent("Start a new software project"), [])

    def test_star_as_a_whole_word_still_matches_space(self):
        router = SpecialistOrchestrator()
        self.assertIn("SPACE", router.classify_intent("Explain how a star forms in a galaxy"))

    def test_one_failed_specialist_does_not_discard_another(self):
        router = SpecialistOrchestrator()
        router.classify_intent = lambda _query: ["SPACE", "MYTHOLOGY"]
        class Working:
            def query(self, _query):
                return "Space analysis result"
        def get_specialist(domain):
            if domain == "SPACE":
                return Working()
            raise RuntimeError("simulated specialist failure")
        router._get_specialist = get_specialist
        result = router.route_query("a cross-domain question")
        self.assertTrue(result["handled"])
        self.assertEqual(result["response"], "Space analysis result")
        self.assertEqual(result["handled_domains"], ["SPACE"])
        self.assertTrue(result["warnings"])

    def test_all_failed_specialists_fall_back_to_general_assistant(self):
        router = SpecialistOrchestrator()
        router.classify_intent = lambda _query: ["SPACE"]
        router._get_specialist = lambda _domain: (_ for _ in ()).throw(RuntimeError("offline"))
        result = router.route_query("a space question")
        self.assertFalse(result["handled"])
        self.assertIsNone(result["response"])


if __name__ == "__main__":
    unittest.main()
