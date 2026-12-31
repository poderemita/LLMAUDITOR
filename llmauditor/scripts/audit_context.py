"""Local hints only. Never collect environment values in a report."""
import os
import platform

HOSTS = ("codex", "gemini", "claude", "opencode")

def audit_context(host=None, standards=None, *, system=None, env=None):
    env = os.environ if env is None else env
    system = platform.system() if system is None else system
    hints = {"codex": "CODEX_THREAD_ID", "gemini": "GEMINI_CLI",
             "claude": "CLAUDECODE", "opencode": "OPENCODE"}
    matches = [key for key, flag in hints.items()
               if env.get(flag, "").strip().lower() not in ("", "false", "0", "no")]
    active = host or (matches[0] if len(matches) == 1 else "unknown")
    return {"execution_os": {"Windows":"Windows","Linux":"Linux","Darwin":"macOS"}.get(system,"unknown"),
            "host":active, "host_basis":"declared" if host else
            "environment_hint" if len(matches)==1 else "ambiguous" if matches else "unavailable",
            "standards":list(dict.fromkeys(standards or ([active] if active in HOSTS else []))),
            "platform_review":"PENDING_SEMANTIC_REVIEW"}
