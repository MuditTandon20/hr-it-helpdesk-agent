import os

# Lets the offline tests import the app without real credentials.
os.environ.setdefault("GROQ_API_KEY", "test")
os.environ.setdefault("MCP_AUTH_TOKEN", "change-me-token")
