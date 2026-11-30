"""Testes da skill do agente (M5, ADR-T09).

A skill é o texto que explica ao modelo as regras e o formato de resposta. Estes
testes garantem que ela existe, tem as seções esperadas e cita todos os valores
válidos de resultado e de motivo.
"""

from ml_skills_reembolso.agente.skill import SKILL_PATH, carregar_skill
from ml_skills_reembolso.dominio.entidades import Motivo, Resultado


def test_arquivo_da_skill_existe_na_raiz_do_projeto() -> None:
    assert SKILL_PATH.is_file()
    assert SKILL_PATH.name == "skill_reembolso.md"


def test_carregar_skill_devolve_texto_nao_vazio() -> None:
    texto = carregar_skill()

    assert isinstance(texto, str)
    assert texto.strip()


def test_skill_tem_as_secoes_esperadas() -> None:
    texto = carregar_skill()

    for secao in ("## Regras", "## Exemplos", "## Formato de resposta"):
        assert secao in texto, secao


def test_skill_cita_todos_os_resultados_validos() -> None:
    texto = carregar_skill()

    for resultado in Resultado:
        assert f"`{resultado.value}`" in texto, resultado.value


def test_skill_cita_todos_os_motivos_validos() -> None:
    texto = carregar_skill()

    for motivo in Motivo:
        assert f"`{motivo.value}`" in texto, motivo.value
