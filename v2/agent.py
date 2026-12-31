"""Strict, isolated Codex execution. Every role gets a fresh temporary directory."""
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from contracts import validate


class AgentRejected(ValueError):
    """Route recovery by agent role, independent of error wording."""

    def __init__(self, role, attempts, error):
        self.role=role
        self.attempts=attempts
        noun="attempt" if attempts==1 else "attempts"
        super().__init__(f"{role} rejected after {attempts} {noun}: {error}")


def rejected_by(error, role):
    if isinstance(error, AgentRejected):
        return error.role==role
    # Earlier checkpoints keep only the original error text.
    return str(error).startswith((f"{role} rejected twice:", f"{role} rejected after 2 attempt(s):",
                                  f"{role} rejected after 2 attempts:"))


def ask(config, role, prompt, schema, images=(), check=None):
    env = {k: os.environ[k] for k in ("PATH", "CODEX_HOME", "HOME", "LANG", "SSL_CERT_FILE") if k in os.environ}
    env["TMPDIR"] = str(config.data / "tmp")
    feedback = ""
    # Direction repairs have their own durable two-attempt budget. Never hide an
    # extra generation/rejection inside one logged attempt.
    attempts=1 if role=="visual repair director" else 2
    for attempt in range(attempts):
        with TemporaryDirectory(dir=config.data / "tmp") as directory:
            output = Path(directory) / "response.json"
            contract = Path(directory) / "schema.json"
            contract.write_text(json.dumps(schema))
            args = ["codex", "exec", "--model", os.getenv("STUDIO_V2_MODEL", "gpt-6.2-sol"),
                    "--effort", "medium" if role in {"director","visual repair director"} else "low", "--no-subagents", "--disable", "shell_tool",
                    "--disable", "shell_snapshot", "--no-read-memories", "--ignore-user-config",
                    "--ephemeral", "--web-search", "live" if role=="researcher" else "disabled",
                    "--skip-git-repo-check",
                    "--sandbox", "read-only", "--output-schema", str(contract),
                    "--output-last-message", str(output), "--json"]
            for image in images:
                args.extend(["-i", str(image)])
            try:
                result = subprocess.run([*args, "-"], input=prompt + feedback, text=True, cwd=directory,
                                        capture_output=True, timeout=240, env=env)
            except subprocess.TimeoutExpired as error:
                raise TimeoutError(f"Codex {role} timed out before returning an answer") from error
            if result.returncode or not output.is_file():
                raise RuntimeError(f"Codex {role} unavailable (exit {result.returncode}). Check CLI authentication, model and quota.")
            response = None
            try:
                response = json.loads(output.read_text())
                validate(schema, response)
                return check(response) if check else response
            except ValueError as error:
                if attempt+1==attempts:
                    raise AgentRejected(role,attempts,error) from error
                feedback = "\n" + json.dumps({"prior":response,
                    "repair_required": str(error),
                    "instruction":"Fix the specific issue. Preserve the valid evidence and return the complete corrected object."})
