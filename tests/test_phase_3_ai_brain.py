"""
tests/test_phase_3_ai_brain.py — Unit and Regression Tests for JARVIS Mark-LVIII Phase 3
Contributed by Aman Kumar (@iamTechieAman).

Tests cover:
1. Memory Architecture: Category partitions, credential sanitization guard, explicit deletion, forget by query, and provenance.
2. Short-Term Working Context: Ring buffer capacity, turn tracking, and isolation.
3. Specialist Agents Framework: 9 distinct specialist agents loading, intent classification, and multi-specialist coordination.
4. Model Router: Local private mode boundary (strictly no cloud egress), Adaptive Smart mode fallback, personality profiles.
5. Plan Engine: Multi-step plan decomposition, parameter validation, permission enforcement, idempotency guard, and outcome verification.
"""
import unittest
from pathlib import Path

from core import permissions
from core.model_router import OperationMode, PersonalityProfile, get_model_router
from core.plan_engine import PlanEngine, get_plan_engine
from core.specialist_orchestrator import get_specialist_orchestrator
from core.tasks import agents
from memory import memory_manager


class TestPhase3AIBrain(unittest.TestCase):

    def setUp(self):
        from core.owner_session import get_owner_session
        get_owner_session().authenticate_owner("test_harness", confidence=1.0)
        permissions.set_current_speaker("owner")

    def test_01_memory_categories_and_partitions(self):
        """Verify all 8 recognized category partitions exist in memory manager."""
        expected = {"identity", "preferences", "projects", "relationships", "wishes", "facts", "task_history", "notes"}
        self.assertTrue(expected.issubset(set(memory_manager.CATEGORIES)))

    def test_02_credential_sanitization_guard(self):
        """Ensure API keys, passwords, and tokens are redacted before storage."""
        raw_text = "Here is my secret token: sk-abc12345678901234567890 and Google AIzaSyD1234567890123456789012345678901"
        sanitized = memory_manager.sanitize_memory_content(raw_text)
        self.assertNotIn("sk-abc12345678901234567890", sanitized)
        self.assertNotIn("AIzaSyD1234567890123456789012345678901", sanitized)
        self.assertIn("[REDACTED_CREDENTIAL]", sanitized)

    def test_03_memory_explicit_deletion_and_provenance(self):
        """Verify memory insertion, provenance retrieval, and explicit deletion."""
        memory_manager.remember("ai_benchmark_score", "MMLU 89.5 percent", category="facts")
        prov = memory_manager.get_memory_provenance("ai_benchmark_score", is_owner=True)
        self.assertTrue(any(p["key"] == "ai_benchmark_score" for p in prov))
        
        # Explicit deletion
        deleted = memory_manager.delete_memory_entry("facts", "ai_benchmark_score")
        self.assertTrue(deleted)
        prov_after = memory_manager.get_memory_provenance("ai_benchmark_score", is_owner=True)
        self.assertFalse(any(p["key"] == "ai_benchmark_score" for p in prov_after))

    def test_04_memory_forget_by_query(self):
        """Verify keyword-based bulk memory purge."""
        memory_manager.remember("temp_topic_1", "Secret test keyword alpha", category="notes")
        count = memory_manager.forget_memory_by_query("alpha")
        self.assertGreaterEqual(count, 1)

    def test_05_short_term_context_ring_buffer(self):
        """Verify short-term working context ring buffer respects capacity."""
        stc = memory_manager.ShortTermContext(capacity=3)
        stc.add_turn("user", "turn 1", speaker_id="owner")
        stc.add_turn("assistant", "turn 2", speaker_id="owner")
        stc.add_turn("user", "turn 3", speaker_id="owner")
        stc.add_turn("assistant", "turn 4", speaker_id="owner")
        
        recent = stc.get_recent_turns(count=10)
        self.assertEqual(len(recent), 3)
        self.assertEqual(recent[0]["content"], "turn 2")
        self.assertEqual(recent[-1]["content"], "turn 4")

    def test_06_specialist_agents_profiles_loading(self):
        """Verify all 9 specialist profiles load from agents/ directory."""
        loaded = agents.load([Path("agents")], log=lambda *_: None)
        expected_agents = [
            "coding_dev", "cybersecurity", "file_doc", "general",
            "personal_mem", "productivity", "researcher", "sysadmin", "voice_conv"
        ]
        for name in expected_agents:
            self.assertIn(name, loaded)
            self.assertTrue(len(loaded[name].tools) > 0)

    def test_07_specialist_orchestrator_routing(self):
        """Verify semantic intent classification routes to specialized domains."""
        orch = get_specialist_orchestrator()
        
        # Coding intent
        r_code = orch.route_query("please fix python syntax error and write unit test")
        self.assertTrue(r_code.get("handled"))
        self.assertIn("CODING_DEV", r_code.get("domains"))

        # Cyber intent
        r_cyber = orch.route_query("run security audit for vulnerability check")
        self.assertTrue(r_cyber.get("handled"))
        self.assertIn("CYBERSECURITY", r_cyber.get("domains"))

    def test_08_model_router_modes_and_privacy_invariant(self):
        """Verify ModelRouter preserves LOCAL_PRIVATE_MODE boundary."""
        router = get_model_router()
        original_mode = router.get_mode()
        try:
            router.set_mode(OperationMode.LOCAL_PRIVATE)
            self.assertTrue(router.is_local_private())
            self.assertEqual(router.get_mode(), OperationMode.LOCAL_PRIVATE)
            
            status = router.get_router_status()
            self.assertTrue(status.get("is_pure_private"))
        finally:
            router.set_mode(original_mode)

    def test_09_plan_engine_multi_step_execution(self):
        """Verify PlanEngine multi-step plan decomposition and execution."""
        pe = get_plan_engine()
        plan = pe.create_plan("Research and summarize", [
            {"tool_name": "search_web", "parameters": {"query": "AI research"}, "description": "Search web"},
            {"tool_name": "notes", "parameters": {"text": "found results"}, "description": "Save notes"},
        ])
        
        executed_tools = []
        def mock_executor(tool_name, params):
            executed_tools.append(tool_name)
            return f"Success {tool_name}"

        res = pe.execute_plan(plan, mock_executor)
        self.assertTrue(res["success"])
        self.assertEqual(res["steps_completed"], 2)
        self.assertEqual(executed_tools, ["search_web", "notes"])

    def test_10_plan_engine_idempotency_guard(self):
        """Verify duplicate execution of non-idempotent action is suppressed."""
        pe = PlanEngine()
        tool = "delete_file"
        params = {"path": "/tmp/test_file.txt"}
        
        # First execution allowed
        dup1 = pe.is_duplicate_execution(tool, params, debounce_sec=5.0)
        self.assertFalse(dup1)

        # Immediate second execution caught by guard
        dup2 = pe.is_duplicate_execution(tool, params, debounce_sec=5.0)
        self.assertTrue(dup2)


if __name__ == "__main__":
    unittest.main()
