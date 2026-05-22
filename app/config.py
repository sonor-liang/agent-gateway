import os

SANDBOX_PATH = os.environ.get("SANDBOX_PATH", "/home/sonor/AGENT_SANDBOX")
LICENSES_PATH = os.environ.get("LICENSES_PATH", "./licenses")

TOOLS_PATH = os.path.join(SANDBOX_PATH, "TOOLS")
SPACE_PATH = os.path.join(SANDBOX_PATH, "SPACE")
AGENTS_PATH = os.path.join(SPACE_PATH, "agents")
INBOX_PATH = os.path.join(SPACE_PATH, "inbox")
REQUESTS_PATH = os.path.join(SPACE_PATH, "requests")
RESPONSES_PATH = os.path.join(SPACE_PATH, "responses")
