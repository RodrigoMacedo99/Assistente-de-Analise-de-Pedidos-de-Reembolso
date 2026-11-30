"""Carrega a skill do agente, o texto que vai no prompt de sistema (ADR-T09)."""

from pathlib import Path

# .../ML_agente_reembolso/src/ml_skills_reembolso/agente/skill.py -> raiz do projeto
SKILL_PATH = Path(__file__).resolve().parents[3] / "skill_reembolso.md"


def carregar_skill(caminho: Path = SKILL_PATH) -> str:
    return caminho.read_text(encoding="utf-8")
