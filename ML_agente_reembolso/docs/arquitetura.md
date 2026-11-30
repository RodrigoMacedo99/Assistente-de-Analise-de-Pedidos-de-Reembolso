# Arquitetura mínima do assistente de reembolso

Esta é a versão mais simples que atende aos RF01–RF13, RNF01–RNF09 e às ADR-T01 a T11.
O diagrama de classes está em [`diagrama-classes.puml`](diagrama-classes.puml).

## 1. Pastas

Cada pasta responde a uma pergunta. Dependências apontam sempre para dentro: `dominio` não importa nada das outras.

```
src/ml_skills_reembolso/
├── dominio/   # regras de negócio puras: sem FastAPI, sem HTTP, sem LangChain
│   ├── entidades.py    # Pedido, Politica, Decisao (dataclass frozen), Resultado, Motivo
│   ├── motor.py        # avaliar(pedido, politica) -> Decisao (determinístico, sem relógio: prazo usa a data da solicitação)
│   └── erros.py        # hierarquia de exceções do projeto
├── agente/    # orquestração: consulta, decide, confere, registra
│   ├── portas.py       # Protocol PedidoRepositorio e Protocol PropostaModelo
│   ├── agente.py       # AgenteReembolso (fachada do fluxo)
│   └── gemini.py       # AgenteGemini via LangChain (só a partir da M5)
├── api/       # API mock em FastAPI: fronteira de servidor
│   ├── schemas.py      # Pydantic: PedidoOut, ReembolsoIn, ReembolsoOut (contrato)
│   ├── armazenamento.py# repositório em memória, carregado dos JSON fixos
│   └── app.py          # GET /pedidos/{id}, POST /reembolsos
├── dados/     # dados e adaptadores de saída
│   ├── cliente_http.py # ClienteApiHttp: httpx com tempo limite (ADR-T04)
│   ├── tradutor.py     # Pydantic <-> domínio (ADR-T03)
│   └── politica.py     # carregar_politica: YAML seguro + validação
ML_agente_reembolso/   (raiz do projeto)
├── politica.yaml      # regras editáveis (RF12), com campo de versão
├── tests/fixtures/
│   ├── pedidos.json   # pedidos fictícios (RNF08), validados por test_pedidos.py
│   └── gabarito.json  # decisão esperada de cada pedido (RNF02), validado por test_gabarito.py
├── docs/              # arquitetura e diagramas
└── skill_reembolso.md # skill do agente (M5): regras, exemplos e formato de resposta (ADR-T09)
tests/
├── test_policy.py     # carregador da política (válida, inválida, versão)
├── test_gabarito.py   # cobertura e coerência do gabarito
├── test_pedidos.py    # estrutura dos pedidos de exemplo
└── ...                # motor (M2), API (M3), agente (M4) e integração (M5)
```

Observação: `politica.yaml` fica na raiz do projeto e os JSON de exemplo em
`tests/fixtures/`, para que o projeto rode sem caminhos externos (RNF05). A
pasta `dados/` do pacote é um alvo para o M2 em diante, se os arquivos precisarem
ser empacotados. Em `agente/` fica a orquestração. A API mock não conhece o
motor: só valida, armazena e responde.

## 2. Classes principais

| Classe / função | Papel | Onde |
|---|---|---|
| `Pedido`, `Politica`, `Decisao` | Valores imutáveis (`@dataclass(frozen=True)`). `valor` é `Decimal`, nunca `float`. | `dominio/entidades.py` |
| `avaliar` | Função pura, sem relógio: o prazo (RF04) é contado entre a entrega e a data da solicitação, que já está no pedido. Devolve a lista completa de motivos (RF09). | `dominio/motor.py` |
| `AgenteReembolso` | Consulta, avalia, confere com o modelo (se houver) e registra. Única porta de entrada do fluxo. | `agente/agente.py` |
| `PedidoRepositorio` (Protocol) | Contrato que o agente usa para falar com a API. | `agente/portas.py` |
| `ClienteApiHttp` | Implementa o contrato via HTTP. Troca de API = trocar a URL base (ADR-T04). | `dados/cliente_http.py` |
| `Armazenamento` | Guarda pedidos fixos e reembolsos em memória; detecta duplicidade (RF03). | `api/armazenamento.py` |
| `AgenteGemini` | Proposta do modelo, via LangChain, com saída estruturada (M5). Recebe a skill no prompt de sistema. | `agente/gemini.py` |
| `skill_reembolso.md` | Skill do agente: regras em linguagem natural, exemplos e formato de resposta. Lida como texto e colocada no prompt de sistema. Não contém regra de negócio com efeito: a regra vale pelo YAML e pelo motor. | `skill_reembolso.md` (raiz do projeto; local definitivo no M5) |

## 3. Fluxo

```
AgenteReembolso.processar(id, hoje)
  1. repositorio.buscar(id)            -> Pedido (ou PedidoInexistente / ApiIndisponivel / RespostaInvalida)
  2. motor.avaliar(pedido, politica) -> Decisao de referência
  3. [M5] modelo.propor(pedido)        -> Decisao proposta; se diferir da referência -> DivergenciaModelo, nada é registrado
  4. repositorio.registrar(decisao)    -> só ocorre se nenhuma exceção foi lançada
```

Qualquer erro nos passos 1 a 3 interrompe o fluxo antes do passo 4 (RNF07).

## 4. Padrões de projeto usados, e por quê

| Padrão | Onde | Justificativa (tecnologia ou requisito) |
|---|---|---|
| **Portas e adaptadores** (hexagonal) | `PedidoRepositorio` + `ClienteApiHttp` | ADR-T04: o agente fala só com a API via HTTP. O contrato em `Protocol` permite fake nos testes unitários e troca de URL depois. |
| **Repositório** | `Armazenamento` (API) | Concentra dados fixos e a regra de duplicidade (RF03) em um lugar. Simples, sem ORM. |
| **Adaptador / tradutor** | `tradutor.py`, e as ferramentas do LangChain sobre o cliente | ADR-T03: Pydantic na borda, classes de domínio dentro. Mantém o domínio sem bibliotecas externas. |
| **Fachada** | `AgenteReembolso` | Esconde a ordem do fluxo e a falha segura atrás de um único método. |
| **Funções como estratégia** | regras dentro de `motor.py` | RF06 e RNF06: cada regra é uma função pura, lida de `Politica`. Adicionar um motivo é uma função nova, sem hierarquia de classes. |
| **Injeção por construtor** | `AgenteReembolso(repositorio, politica, modelo)` | RNF03: testes trocam o repositório e o modelo por fakes, sem mock de framework. |
| **Valor imutável** | `Pedido`, `Politica`, `Decisao` com `frozen=True` | RNF01 e RNF04: a decisão não muda depois de calculada, então pode ser auditada. |
| **Exceções com hierarquia** | `erros.py` | RNF07: cada falha tem nome próprio, e o agente nunca decide com dado parcial. |

## 5. O que foi descartado (e por quê)

- **Chain of Responsibility com classe por regra**: cinco regras viram cinco classes sem ganho; uma lista de funções basta.
- **Strategy com interface para cada regra**: mesma razão; o YAML já é o ponto de variação (RF12).
- **Fábrica e builder para `Decisao`**: a construção cabe em uma linha; dataclass resolve.
- **Repositório genérico com ORM**: os dados são fixos e fictícios; dicionário em memória basta (RNF08).
- **Event bus, observador ou LangGraph**: o fluxo é linear e curto (ADR-T11, alternativas).
- **Container de injeção de dependências**: o construtor é suficiente para três dependências.
- **Docker ou microsserviços**: ADR-T10.

## 6. Mapeamento para os marcos

| Marco | Componentes desta arquitetura |
|---|---|
| M0 Fundação | Pastas e `pyproject.toml`; nenhum código de domínio ainda. |
| M1 Política e gabarito | `politica.yaml`, `carregar_politica`, `pedidos.json`, `gabarito.json`. |
| M2 Motor | `entidades.py`, `motor.py`, testes do gabarito. |
| M3 API mock | `schemas.py`, `armazenamento.py`, `app.py`, testes com o cliente de teste do FastAPI. |
| M4 Agente determinístico | `cliente_http.py`, `tradutor.py`, `agente.py`, `erros.py`. |
| M5 Gemini + LangChain | `gemini.py`, `skill.py`, `skill_reembolso.md` no prompt de sistema, comparação com `Motor` (`DivergenciaModelo`). Ferramentas sobre `ClienteApiHttp` não foram necessárias: o pedido já vai no prompt. |
| M6 Fechamento | Cobertura, mypy, README, roteiro. Sem componentes novos. |

## 7. Pontos em aberto

- **Nomes das pastas**: o relatório fala em "domínio, agente, api, dados, testes". Os nomes acima seguem isso sem acentos, para evitar problemas de importação.
- **`politica.yaml` atual**: o do `develop` tem a estrutura `arrependimento`/`defeito`, diferente do que o documento descreve (prazo, categorias, valor máximo, teto). Precisa ser alinhado no M1.
- **Dependências**: o `pyproject.toml` atual inclui `torch`, `pandas`, `scikit-learn`, `matplotlib` e `seaborn`, que nenhum marco usa. Remover reduz muito o `uv sync`.
- **Skill do agente**: resolvido no M5. O arquivo `skill_reembolso.md` existe e é lido por `agente/skill.py`. Ele precisa ser revisado sempre que o YAML mudar.
- **Divergência com o Quadro 1, linha 7** ("valor exatamente igual ao máximo → aprovado"): o gabarito usa o caso `Q1-07` ("valor igual ao teto da categoria, 2500,00 → aprovado") no lugar dele. A razão é que o teto de aprovação automática por categoria (máximo 8000,00) é menor que o valor máximo reembolsável (15000,00), então um pedido de 15000,00 cairia em revisão humana, e não em aprovação. Decisão tomada: manter o caso atual e registrar a divergência. Se a regra mudar, criar um caso novo no gabarito (ex.: `Q1-11`) com o resultado escolhido.
- **Nome da função de criação do agente LangChain**: conferido no M5 na API instalada (`langchain-google-genai` 4.5.3): `ChatGoogleGenerativeAI` com `with_structured_output`. Os ADRs não estão no repositório, então a conferência foi pela biblioteca, não pela documentação oficial da ADR-T11.
- **Q1-09 (pedido já reembolsado)**: o gabarito pede registro de decisão `recusado/duplicado`, mas a API responde 409. Pendente de decisão. Detalhes em `docs/roteiro.md`.
