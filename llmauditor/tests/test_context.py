import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from audit_context import audit_context

class ContextTests(unittest.TestCase):
    def test_system(self):
        for raw, expected in zip(["Windows","Linux","Darwin","other"],["Windows","Linux","macOS","unknown"]):
            self.assertEqual(audit_context(system=raw,env={})["execution_os"],expected)

    def test_hosts(self):
        for flag, expected in [("CODEX_THREAD_ID","codex"),("CLAUDECODE","claude"),("GEMINI_CLI","gemini"),("OPENCODE","opencode")]:
            result = audit_context(env={flag:"private"})
            self.assertEqual(result["host"],expected)
            self.assertNotIn("private",str(result))

    def test_conflicts(self):
        for env in [{"CLAUDECODE":"1","OPENCODE":"1"},{"OPENAI_API_KEY":"x","GEMINI_CLI":"false"}]:
            self.assertEqual(audit_context(env=env)["standards"],[])
            self.assertEqual(audit_context(env=env)["host"],"unknown")

    def test_cross_host(self):
        result = audit_context("opencode",["claude","gemini","claude"],env={"CLAUDECODE":"1"})
        self.assertEqual(result["host"],"opencode")
        self.assertEqual(result["standards"],["claude","gemini"])
