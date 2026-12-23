import asyncio
import base64
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import AfterValidator, BaseModel, Field

from helpdesk import voice
from helpdesk.agent import HelpdeskAgent
from helpdesk.config import DEMO_USERS

logging.basicConfig(level=logging.INFO)
for noisy in ("httpx", "mcp.client.streamable_http"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
log = logging.getLogger(__name__)

MAX_QUESTION = 1000
MAX_AUDIO_BYTES = 5_000_000
UNAVAILABLE = "The assistant is busy or its daily free quota is used up. Please try again in a few minutes."


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.agent = HelpdeskAgent()
    await app.state.agent.index.build()
    yield


app = FastAPI(title="HR/IT Helpdesk Agent", lifespan=lifespan)


def _known_user(user_id: str) -> str:
    if user_id not in DEMO_USERS:
        raise ValueError("unknown user")
    return user_id


UserId = Annotated[str, AfterValidator(_known_user)]
SessionId = Annotated[str, Field(pattern=r"^[\w-]{1,64}$")]


class ChatRequest(BaseModel):
    user_id: UserId
    session_id: SessionId
    message: str = Field(min_length=1, max_length=MAX_QUESTION)


async def _ask(question: str, user_id: str, session_id: str, *, spoken: bool) -> dict:
    try:
        return await app.state.agent.ask(question, user_id, session_id, voice=spoken)
    except Exception:
        log.exception("Agent failed")
        raise HTTPException(503, UNAVAILABLE)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(Path("web/index.html"))


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/users")
async def users() -> dict[str, str]:
    return DEMO_USERS


@app.post("/api/chat")
async def chat(body: ChatRequest) -> dict:
    return await _ask(body.message, body.user_id, body.session_id, spoken=False)


@app.post("/api/voice")
async def voice_chat(
    user_id: Annotated[UserId, Form()],
    session_id: Annotated[SessionId, Form()],
    audio: Annotated[UploadFile, File()],
) -> dict:
    data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "That recording is too long. Please keep it under a minute.")
    try:
        transcript = await voice.transcribe(data, audio.filename or "question.webm")
    except Exception:
        log.exception("Transcription failed")
        raise HTTPException(503, UNAVAILABLE)
    if not transcript:
        raise HTTPException(422, "I didn't hear anything. Please try again.")

    # From here a spoken question takes exactly the same path as a typed one, guardrails included.
    result = await _ask(transcript[:MAX_QUESTION], user_id, session_id, spoken=True)
    speech = await asyncio.to_thread(voice.synthesize, result["answer"])
    return {"transcript": transcript, "audio": base64.b64encode(speech).decode(), **result}
