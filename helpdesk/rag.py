"""Policy search: one vector per policy section, stored in Qdrant."""

import asyncio
import hashlib
import logging
import re
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

import yaml
from fastembed import TextEmbedding
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from helpdesk.config import settings

log = logging.getLogger(__name__)

TOP_K = 3
# Drops clearly unrelated sections. It can't decide alone whether a policy answers the question:
# "relocation allowance" (no policy) scores 0.68 but "VPN keeps disconnecting" (has one) scores 0.66.
# The agent makes that call, which is why its prompt tells it to say when nothing fits.
MIN_SCORE = 0.60


@dataclass
class Section:
    ref: str  # citation label, e.g. LEAVE-2
    policy: str
    heading: str
    text: str
    file: str


def load_sections(folder: str) -> list[Section]:
    sections = []
    for path in sorted(Path(folder).glob("*.md")):
        _, front_matter, body = path.read_text(encoding="utf-8").split("---", 2)
        meta = yaml.safe_load(front_matter)
        for number, part in enumerate(re.split(r"^## ", body, flags=re.M)[1:], start=1):
            heading, text = part.split("\n", 1)
            sections.append(Section(f"{meta['id']}-{number}", meta["title"], heading.strip(), text.strip(), path.name))
    return sections


class PolicyIndex:
    def __init__(self) -> None:
        self.client = AsyncQdrantClient(url=settings.qdrant_url)
        self.embedder = TextEmbedding(settings.embedding_model, cache_dir=f"{settings.model_dir}/fastembed")
        self.collection = ""

    async def build(self) -> None:
        """Index the policies. The collection name holds a content hash, so edits trigger a re-index."""
        sections = load_sections(settings.policy_dir)
        texts = [f"{s.policy}: {s.heading}\n{s.text}" for s in sections]
        digest = hashlib.sha256("\0".join([settings.embedding_model, *texts]).encode()).hexdigest()[:12]
        self.collection = f"policies_{digest}"
        if await self.client.collection_exists(self.collection):
            if (await self.client.count(self.collection)).count == len(sections):
                return
            await self.client.delete_collection(self.collection)

        vectors = await asyncio.to_thread(lambda: list(self.embedder.embed(texts)))
        await self.client.create_collection(
            self.collection, vectors_config=VectorParams(size=len(vectors[0]), distance=Distance.COSINE)
        )
        await self.client.upsert(
            self.collection,
            [
                PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, s.ref)), vector=v.tolist(), payload=asdict(s))
                for s, v in zip(sections, vectors, strict=True)
            ],
            wait=True,
        )
        for old in (await self.client.get_collections()).collections:
            if old.name.startswith("policies_") and old.name != self.collection:
                await self.client.delete_collection(old.name)
        log.info("Indexed %d policy sections", len(sections))

    async def search(self, query: str, limit: int = TOP_K, min_score: float = MIN_SCORE) -> list[tuple[Section, float]]:
        vector = await asyncio.to_thread(lambda: next(iter(self.embedder.query_embed(query))))
        result = await self.client.query_points(
            self.collection, query=vector.tolist(), limit=limit, score_threshold=min_score
        )
        return [(Section(**p.payload), p.score) for p in result.points]
