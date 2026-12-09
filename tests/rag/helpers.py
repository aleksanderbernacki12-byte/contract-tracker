import hashlib
import re
from collections.abc import Sequence

DIMENSIONS = 64


class HashingEmbedder:
    """Deterministic stand-in for the real model: texts that share words get similar vectors."""

    def __init__(self, name: str = "test-hashing") -> None:
        self._name = name
        self.queries: list[str] = []

    @property
    def name(self) -> str:
        return self._name

    def _vector(self, text: str) -> list[float]:
        vector = [0.0] * DIMENSIONS
        for word in re.findall(r"\w+", text.lower()):
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % DIMENSIONS] += 1.0
        return vector

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return self._vector(text)


class ReverseReranker:
    """Scores the pool in reverse, so a test can see the reranker's order win over fusion."""

    @property
    def name(self) -> str:
        return "test-reverse"

    def score(self, query: str, texts: Sequence[str]) -> list[float]:
        return [float(position) for position in range(len(texts))]


ELEVATOR = """SERVICEAVTAL – HISSAR

§ 1 Parter
Beställare: Fastighets AB Exempelgården. Entreprenör: Hisservice Nord AB.

§ 4 Garanti
Utfört arbete omfattas av garanti i 12 månader. Reservdelar omfattas av garanti i 24 månader.

§ 7 Försäkring
Entreprenören ska hålla ansvarsförsäkring med ett försäkringsbelopp om lägst 10 000 000 kr per skadetillfälle.

§ 9 Avtalstid och uppsägning
Avtalet gäller i tre år och sägs upp skriftligen senast sex (6) månader före avtalstidens utgång.
"""

SAAS = """SOFTWARE SUBSCRIPTION AGREEMENT

1. SERVICES
The Provider grants the Customer access to the fleet platform.

4. DATA
4.1 Customer Data shall be hosted within the European Economic Area.
4.2 Upon termination, Customer Data is available for export for thirty (30) days.

9. TERM AND TERMINATION
9.1 Either party may give notice of non-renewal at least ninety (90) days before the end of the term.
"""
