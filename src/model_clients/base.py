from __future__ import annotations

from typing import Protocol


class ModelClient(Protocol):
    name: str

    def complete(self, prompt: str, mode: str) -> str:
        ...
