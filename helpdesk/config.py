from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    groq_api_key: str

    # "provider:model", as understood by LangChain's init_chat_model.
    agent_model: str = "groq:openai/gpt-oss-120b"
    agent_fallback_model: str = "groq:qwen/qwen3.8-27b"
    guard_model: str = "groq:openai/gpt-oss-20b"
    injection_model: str = "meta-llama/llama-prompt-guard-2-86m"
    stt_model: str = "whisper-large-v3-turbo"

    qdrant_url: str = "http://qdrant:6333"
    mcp_url: str = "http://mcp-server:8001/mcp"
    mcp_auth_token: str

    policy_dir: str = "data/policies"
    model_dir: str = "/models"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    piper_voice: str = "en_US-lessac-medium"


settings = Settings()

# Stand-in for single sign-on: the UI picks one of these as the signed-in employee.
DEMO_USERS = {
    "E101": "Ananya Rao, Engineering Manager (manages E102 and E103)",
    "E102": "Rahul Mehta, Software Engineer",
    "E103": "Sara Khan, Product Designer",
    "E104": "Vikram Iyer, HR (can view everyone)",
    "E105": "Neha Gupta, IT Support (assets and tickets only)",
}
