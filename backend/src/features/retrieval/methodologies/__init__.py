"""Per-methodology retrieval behavior: baseline, HyDE, HyPE."""

from __future__ import annotations

from types import ModuleType

from src.features.retrieval.methodologies import baseline, hyde, hype

_REGISTRY: dict[str, ModuleType] = {
    baseline.NAME: baseline,
    hyde.NAME: hyde,
    hype.NAME: hype,
}


def resolve_methodology(name: str | None) -> ModuleType:
    key = (name or hype.NAME).strip().lower()
    return _REGISTRY.get(key) or hype
