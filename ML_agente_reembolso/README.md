# ML Skills Reembolso

Assistente que analisa pedidos de reembolso. Um motor determinístico decide. Um
agente com Gemini (LangChain) propõe uma decisão e confere com o motor antes de
registrar. A API mock de reembolsos guarda os pedidos e os registros.

Gerenciado com UV e Python 3.12+.

## Status dos marcos

| Marco | Entrega | Estado |
|---|---|---|
| M0 | Fundação, CI e pre-commit | concluído |
| M1 | Política e gabarito | concluído |
| M2 | Motor determinístico | concluído |
| M3 | API mock em FastAPI | concluído |
| M4 | Agente determinístico com cliente HTTP | concluído |
| M5 | Gemini via LangChain e comparação com o motor | concluído |
| M6 | Fechamento: cobertura, documentação e roteiro | concluído |

Veja o roteiro de uso em [`docs/roteiro.md`](docs/roteiro.md) e a arquitetura em
[`docs/arquitetura.md`](docs/arquitetura.md).

## Ambiente

```powershell
uv sync
```

Para o agente Gemini, crie o `.env` a partir do modelo:

```powershell
copy .env.example .env
```

Preencha `GOOGLE_API_KEY`. O `.env` não vai para o Git.

## Como rodar

Validar a política padrão:

```powershell
uv run ml-skills-reembolso
uv run ml-skills-reembolso --policy caminho\para\politica.yaml
```

Subir a API mock em `http://127.0.0.1:8000` (documentação em `/docs`):

```powershell
uv run reembolso-api
```

Os pedidos de exemplo têm códigos numéricos, de `1` a `9`. O código `10` não existe e
serve para testar o erro de pedido inexistente.

### Frontend

Interface em `frontend/` para buscar um pedido, ver a análise e registrar a decisão.
Ela precisa da API rodando na porta 8000. Com Docker:

```bash
cd frontend
docker compose up --build
```

Abra `http://localhost:8080`. O `docker-compose.yml` usa `network_mode: host`, então
só funciona no Linux. No Windows ou no Mac, a API e o nginx do container não se
enxergam por `127.0.0.1`.

## Fluxo de uma solicitação

1. **Buscar o pedido:** `GET /pedidos/{id}` devolve os dados do pedido.
2. **Analisar:** `POST /pedidos/{id}/analise` roda o motor de regras e, se houver
   `GOOGLE_API_KEY`, pede a opinião do Gemini. A análise não grava nada.
3. **Registrar:** `POST /reembolsos` grava a decisão. A API recusa com 404 pedido
   inexistente e com 409 pedido já reembolsado.

A análise devolve `confirmacao`:
- `confirmada`: o modelo concorda com o motor.
- `divergente`: o modelo discorda. O registro não deve ser feito.
- `somente_motor`: o modelo não está configurado ou não respondeu a tempo.

O passo a passo completo, com o agente, está em [`docs/roteiro.md`](docs/roteiro.md).

## Testes

```powershell
uv run pytest
```

Os testes ficam em `tests/`. Eles não chamam o Gemini: usam modelos fake, e a API é
testada com o cliente de testes do FastAPI. O teste contra o modelo real só roda com
`RUN_LIVE_GEMINI=1`:

```powershell
$env:RUN_LIVE_GEMINI="1"; uv run pytest tests/test_gemini_real.py
```

Para medir a cobertura:

```powershell
uv run pytest --cov=ml_skills_reembolso --cov-report=term-missing
```

## Política de reembolso

Use `load_policy` para carregar `politica.yaml`. A função usa `yaml.safe_load`,
valida a estrutura com Pydantic e devolve os valores monetários como `Decimal`.
Arquivos inválidos geram `PolicyLoadError` com o caminho e os campos inválidos.
Na aplicação, carregue a política no início e passe o objeto validado aos
componentes que precisarem dela.

```python
from pathlib import Path

from ml_skills_reembolso.policy import load_policy

policy = load_policy(Path("politica.yaml"))
```

## Agente com Gemini

O agente usa o Gemini para propor a decisão. O motor continua sendo a referência: se
o modelo propõe outra coisa, `DivergenciaModelo` é levantada e nada é registrado. A
skill do agente está em [`skill_reembolso.md`](skill_reembolso.md) e vai no prompt de
sistema. A chave vem do `.env`, em `GOOGLE_API_KEY`. O modelo pode ser trocado em
`GEMINI_MODEL`. O padrão é `gemini-3.5-flash-lite`, que responde em cerca de 1 segundo.

Cada chamada ao modelo tem limite de 10 segundos e uma tentativa (ver
`TEMPO_LIMITE_MODELO` e `TENTATIVAS_MODELO` em `agente/gemini.py`). Se o modelo falhar
ou demorar, a análise segue só com o motor, e a resposta informa isso em `modelo`.

## Qualidade de código

```powershell
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pre-commit run --all-files   # a partir da raiz do repositório
```

As dependências de desenvolvimento ficam no grupo `dev` do `pyproject.toml`. O mypy
roda em modo estrito sobre `src/` e `tests/`.

A integração contínua (`.github/workflows/ci.yml`) roda os hooks do pre-commit a cada
push e pull request. Ela nunca chama o Gemini: não usa chave nem cota.

## Pendências

- **Pedido já reembolsado (Q1-09)**: o gabarito pede decisão `recusado/duplicado` com
  registro, mas a API responde 409 ao registrar. Falta decidir o comportamento. Detalhes
  em [`docs/roteiro.md`](docs/roteiro.md).
