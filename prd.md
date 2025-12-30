## PRD — Market Sentiment Analysis (US) — MVP (Hourly) com Swarm de Agentes (LangChain/LangGraph) + Dashboard (Gradio) + Chat (Agent Chat UI)

### 0) Metadados

* **Nome do produto:** Market Sentiment Analysis (US) — MVP
* **Owner:** Arthur
* **Stakeholders:** PM/CIO, Macro, Event-Driven, Risk/Vol, Eng
* **Periodicidade:** execução automática a cada **60 minutos**
* **Status:** definição do MVP (PRD)
* **Data:** 20 dez 2025

---

## 1) Introdução (detalhada)

### 1.1 Contexto e motivação

Times de investimento operam sob restrições simultâneas: excesso de informação (news/social/filings), janelas de reação curtas e necessidade de justificativa auditável. “Sentimento” por si só é insuficiente: o time precisa de **drivers**, **evidências** e **contexto de regime** (volatilidade e risco sistêmico), tudo com rastreabilidade até a fonte.

Este MVP propõe uma solução interna que, a cada 1 hora, **ingere fontes públicas do mercado americano**, converte conteúdo semi-estruturado em **sinais estruturados e auditáveis** (sentimento, tópicos, entidades, drivers com snippets), agrega em indicadores e publica:

1. um **Dashboard** para acompanhamento contínuo e
2. uma experiência de **Chat** para perguntas e investigação.

### 1.2 Problema a resolver

* Analistas gastam tempo manual demais “triando” e correlacionando eventos (Fed, macro releases, filings) com narrativa de mercado.
* Há falta de consistência na forma como “sentimento e drivers” são registrados e explicados.
* Sem rastreabilidade, o output perde credibilidade (“por que você concluiu isso?”).

### 1.3 O que significa “hedge-fund-grade” neste MVP

* **Auditabilidade:** toda afirmação material precisa apontar para evidência (snippet + URL + timestamp).
* **Separação de camadas:** fontes primárias/regulatórias > macro/policy > narrativa/social; pesos e meia-vida explícitos.
* **Reprodutibilidade:** o sistema deve produzir resultados consistentes para o mesmo input (dedup + versionamento de prompts + schemas rígidos).
* **Observabilidade:** métricas de saúde do pipeline por fonte e por etapa.

### 1.4 Restrições e premissas

* **Execução horária:** 60 minutos é o “clock”; a ingestão deve ser **leve** e majoritariamente via RSS/feeds oficiais.

---

## 2) Decisão de UI:

* **Gradio** = “cockpit operacional” (KPIs, séries, filtros, saúde do pipeline, downloads).
* **Agent Chat UI + Generative UI** = “investigação e perguntas” (Q&A sobre snapshots, drill-down em evidência, comparação de segmentos/períodos). ([Docs LangChain][2])

---

## 3) Objetivos, não-objetivos e sucesso

### 3.1 Objetivos (MVP)

1. Rodar **a cada 60 min** e gerar um **Snapshot** do mercado (sentimento + drivers + regime).
2. Cobrir fontes “core” do mercado US com alta confiabilidade e baixa fricção.
3. Garantir saída estruturada e auditável (evidence-first).
4. Disponibilizar **Dashboard (Gradio)** + **Chat (Agent Chat UI)**.
5. Operar com **custo externo zero por padrão** (modo local), com opção de `gpt-5-nano` sob limites.

### 3.2 Não-objetivos

* Alpha trading, backtests e execução.
* Cobertura total do X/Twitter (alto atrito e geralmente não gratuito em escala).
* Abranger paywalls/licenciamento de newswire.

### 3.3 Métricas de sucesso

* **Confiabilidade:** ≥ 95% das execuções horárias completadas.
* **Cobertura:** ingestão sem falhas das fontes core (SEC/Fed/BLS/BEA + VIX).
* **Auditabilidade:** ≥ 90% dos drivers com snippet válido; 0 drivers sem evidência no agregado.
* **Utilidade:** time consegue responder “por que mudou?” em < 2 minutos via chat, com links/snippets.

---

## 4) Usuários e casos de uso

### 4.1 Personas

* **PM/CIO:** visão geral, mudança de regime, riscos emergentes.
* **Macro:** Fed + releases e linguagem (hawkish/dovish).
* **Event-driven:** novos filings relevantes e catalysts.
* **Risk/Vol:** regime de vol e stress.

### 4.2 User stories (exemplos)

* “O que mudou no índice nas últimas 3 horas e quais drivers explicam?”
* “Quais publicações do Fed apareceram hoje e qual interpretação (com evidência)?”
* “Mostre os filings estruturados mais relevantes da última hora.”
* “Liste top temas e como eles se relacionam ao VIX/regime.”

---

## 5) Escopo funcional do MVP

### 5.1 Pipeline horário (end-to-end)

1. **Ingestão** (RSS/URLs) — coleta incremental desde último run.
2. **Normalização** — limpeza de HTML, canonicalização, idioma, timestamps, hashing/dedup.
3. **Extração estruturada** — sentimento + drivers + entidades + tópicos + horizonte.
4. **Quality gate** — valida schema, exige evidência.
5. **Agregação** — índices e rankings por tema/segmento.
6. **Publicação** — persistência + atualização de UI.

### 5.2 Dashboard (Gradio) — páginas do MVP

1. **Overview**

   * Market Sentiment Index (última hora e 24h)
   * Regime: VIX + Fear&Greed-lite
   * Top Themes e Top Drivers
2. **Drill-down**

   * filtros: fonte / tema / janela temporal
   * lista de documentos com links e snippets
3. **Health**

   * falhas por fonte, tempo de ingestão, dedup rate, cobertura por run

(Gradio suporta construção de dashboards com plots nativos como `LinePlot`, `BarPlot` etc., adequado para esse conjunto. ([Gradio][1]))

### 5.3 Chat (Agent Chat UI) + Generative UI — capacidades

* Perguntas sobre snapshots e mudanças (com recorte temporal explícito).
* Drill-down: abrir documento/trecho.
* Comparações: “última hora vs 24h”, “institucional vs social” (quando social estiver habilitado).
* Renderização de tool calls, interrupts e depuração (time travel / state forking). ([Docs LangChain][2])
* Generative UI: cards/tabelas de Top Drivers, rankings, comparativos. ([Docs LangChain][3])

---

## 6) Fontes (MVP) — lista inicial e justificativa

### 6.1 SEC (EDGAR) — structured disclosure (alta prioridade)

* **Structured Disclosure RSS Feeds**: atualizado a cada 10 minutos em dias úteis (6am–10pm ET). ([SEC][5])

  * Exemplo feed (XBRL): `https://www.sec.gov/Archives/edgar/xbrlrss.all.xml` (via página de feeds estruturados e arquivos relacionados).

**Compliance operacional SEC:**

* Definir **User-Agent com contato** e respeitar diretrizes de fair access (inclui limite de requests e moderação). ([SEC][6])

### 6.2 Federal Reserve (Fed) — policy e comunicações (alta prioridade)

* Página de feeds oficiais do Federal Reserve (press releases, speeches/testimony, research etc.). ([Federal Reserve][7])

### 6.3 BLS — macro releases (alta prioridade)

* Página oficial de RSS feeds do BLS (inclui news releases). ([Bureau of Labor Statistics][8])

### 6.4 BEA — macro releases + calendário (prioridade média/alta)

* **Release Schedule** com formatos adicionais incluindo ICS e JSON/machine-readable. ([BEA][9])
* RSS do BEA (releases). ([BEA][10])

### 6.5 VIX (Regime Layer) — Cboe (alta prioridade)

* Página oficial de histórico do VIX com indicação “Updated Daily”. ([Cboe Global Markets][11])

### 6.6 Reddit (Social Layer “controlado”, opcional no MVP v1)

* RSS via `.rss` para subreddits (ex.: `.../r/<sub>/new.rss`). ([Reddit][12])

**Observação:** Social entra com peso menor, meia-vida curta e forte dedup. No MVP, priorize poucos subreddits para estabilidade.

---

## 7) Sugestão Arquitetura de agentes (Swarm) — LangGraph

### 7.1 Padrão de orquestração

* **Swarm multi-agente** usando `create_swarm` (LangGraph Swarm) com handoff dinâmico. ([LangChain Docs][13])
* Persistência/checkpoints para reprodutibilidade e debugging (threads, time travel). ([Docs LangChain][14])
* Nota de best practice: multi-agent só onde agrega; tarefas determinísticas ficam em workflow claro. ([Docs LangChain][15])

### 7.2 Sugestão Agentes do MVP (Ingestão/Agregação)

1. **Coordinator Agent**

   * controla “since_timestamp”, retry, e checkpoint.
2. **SEC Agent**

   * lê RSS estruturado; classifica filing type e materialidade preliminar.
3. **Fed Agent**

   * lê feeds; extrai tom e tópicos.
4. **BLS Agent**

   * lê releases; extrai surpresa/tema.
5. **BEA Agent**

   * lê releases; atualiza calendário (ICS/JSON).
6. **VIX Agent**

   * atualiza série diária; computa features.
7. **Reddit Agent** (opcional)

   * lê RSS de “new”; extrai narrativa e tickers.
8. **Normalizer Agent**

   * canonicaliza, remove boilerplate, calcula dedup hash.
9. **Extractor Agent**

   * chama LLM (local default; nano opcional) para JSON estruturado.
10. **Quality Gate Agent**

* valida schema e evidência; rejeita drivers sem snippet.

11. **Aggregator Agent**

* índices, temas, mudanças, divergências.

12. **Publisher Agent**

* persiste e publica (Gradio + store consumido pelo Chat Agent).

### 7.3 Agente de Chat (graph separado)

* Um segundo grafo para “Ask the Market”, conectado ao mesmo storage:

  * tools: `get_latest_snapshot`, `query_signals`, `open_evidence`, `compare_segments`
* O Agent Chat UI se conecta ao LangGraph server por Deployment URL + Graph ID, conforme docs. ([Docs LangChain][2])

---

## 8) Ferramentas LangChain (ingestão)

* **RSSFeedLoader** (LangChain community) para converter RSS em `Document`. ([Docs LangChain][16])
* Document loaders padronizam ingestão em `Document` independentemente da fonte. ([Docs LangChain][17])

---

## 9) Modelos, custo e modos de operação

### 9.1 Modo padrão:
* `gpt-5-nano-2025-08-07` para extração estruturada e/ou chat.

  * limite de tokens por documento
  * caching de prompts fixos (quando aplicável)
  * amostragem: aplicar LLM apenas em itens “top” (por relevância) em vez de tudo
  * teto de chamadas/hora

### 9.2 Modo opcional: 
  
* LLM local (open-source) para:

  * classificação de sentimento
  * extração estruturada
  * sumarização do brief

**Requisito de PRD:** o MVP deve funcionar plenamente em nano, modo local é um “toggle”.

---

## 10) Dados e contratos (schemas)

### 10.1 Source Registry (config versionada)

Campos mínimos:

* `source_id`, `url`, `source_type` (rss/html/ics/json), `update_cadence`
* `participant_profile` (policy/regulator, macro, issuer/regulatory, social)
* `signal_type` (primary, macro, policy, narrative, regime)
* `base_weight`, `half_life_hours`, `reliability_score`, `manipulation_risk`
* `fetch_policy` (rate-limit, headers user-agent)

### 10.2 DocumentSignal (saída padrão)

* `doc_id` (hash), `source_id`, `published_at`, `ingested_at`
* `entities` (tickers, topics, macro_series)
* `sentiment`: label + score + confidence
* `time_horizon`
* `key_drivers`: lista com `driver`, `snippet`, `evidence_level`
* `quality`: dedup_key, is_repeat

**Regra hard:** sem `snippet` não entra no agregado.

---

## 11) Agregação e indicadores

### 11.1 Índices do MVP

* **Market Sentiment Index (US)**: score agregado (ex.: -100 a +100) com variação 1h/24h.
* **Top Themes**: ranking de temas por contribuição.
* **Top Drivers**: drivers mais citados/mais relevantes (com evidência).
* **Regime**:

  * VIX nível + variação (diário) como contexto principal. ([Cboe Global Markets][11])
  * **Fear & Greed-lite interno**: composto simples com base em VIX (MVP v0), apresentado como “contexto”, não como fato externo.

### 11.2 Pesos e meia-vida

* Policy/macro/filings: meia-vida maior; peso maior.
* Social: meia-vida curta; peso menor; forte dedup.

---

## 12) Requisitos não-funcionais (NFRs)

* **Confiabilidade:** retries por fonte, isolamento de falhas (uma fonte não derruba o run).
* **Observabilidade:** logs estruturados por agente; métricas por fonte.

---

## 13) Entregáveis do MVP

1. **LangGraph Swarm** (ingestão/extração/agg/publicação).
2. **Storage local** (ex.: SQLite/DuckDB + Parquet) com versionamento de snapshots.
3. **Dashboard Gradio** com 3 abas: Overview, Drill-down, Health. ([Gradio][1])
4. **Chat Graph + Agent Chat UI** para perguntas. ([Docs LangChain][2])
5. **Generative UI** básica no chat: cards de Top Drivers e tabela de “Top Themes” (primeira versão). ([Docs LangChain][3])

---

## 14) Riscos e mitigação

* **Mudança de formato das fontes:** preferir feeds oficiais (SEC structured, Fed feeds, BLS feeds). ([SEC][5])
* **Bloqueio por fair access (SEC):** headers corretos, rate-limit e downloads mínimos. ([SEC][6])
* **Ruído social:** limitar escopo; peso baixo; dedup agressivo.


## 15) Lista de fontes (v0) — “principais e viáveis”

* SEC Structured Disclosure RSS (XBRL e correlatos) — atualizado a cada 10 min (6am–10pm ET). ([SEC][5])
* Federal Reserve RSS Feeds (press/speeches/research). ([Federal Reserve][7])
* BLS RSS Feeds (news releases, CPI/Employment/PPI etc.). ([Bureau of Labor Statistics][8])
* BEA RSS + Release Schedule em ICS/JSON. ([BEA][9])
* Cboe VIX historical data (Updated Daily). ([Cboe Global Markets][11])
* Reddit RSS (`.rss`) para subreddits selecionados. ([Reddit][12])

[1]: https://www.gradio.app/guides/creating-plots?utm_source=chatgpt.com "Creating Plots"
[2]: https://docs.langchain.com/oss/python/langchain/ui?utm_source=chatgpt.com "Agent Chat UI - Docs by LangChain"
[3]: https://docs.langchain.com/langsmith/generative-ui-react?utm_source=chatgpt.com "How to implement generative user interfaces with LangGraph"
[4]: https://platform.openai.com/docs/models/gpt-5-nano?utm_source=chatgpt.com "GPT-5 nano Model | OpenAI API"
[5]: https://www.sec.gov/structureddata/rss-feeds?utm_source=chatgpt.com "Structured Disclosure RSS Feeds"
[6]: https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data?utm_source=chatgpt.com "Accessing EDGAR Data"
[7]: https://www.federalreserve.gov/feeds/feeds.htm?utm_source=chatgpt.com "RSS Feeds"
[8]: https://www.bls.gov/feed/?utm_source=chatgpt.com "RSS Feeds"
[9]: https://www.bea.gov/news/schedule/next-year?utm_source=chatgpt.com "Release Schedule | U.S. Bureau of Economic Analysis (BEA)"
[10]: https://www.bea.gov/iTable/index_nipa.cfm?utm_source=chatgpt.com "BEA Interactive Data Application"
[11]: https://www.cboe.com/tradable_products/vix/vix_historical_data?utm_source=chatgpt.com "VIX Index Historical Data"
[12]: https://www.reddit.com/r/raerth/comments/etibb/guide_reddit_rss/?utm_source=chatgpt.com "Guide: reddit + RSS : r/raerth"
[13]: https://reference.langchain.com/python/langgraph/swarm/?utm_source=chatgpt.com "langgraph-swarm"
[14]: https://docs.langchain.com/oss/python/langgraph/persistence?utm_source=chatgpt.com "Persistence - Docs by LangChain"
[15]: https://docs.langchain.com/oss/python/langchain/multi-agent?utm_source=chatgpt.com "Multi-agent - Docs by LangChain"
[16]: https://docs.langchain.com/oss/python/integrations/document_loaders/rss?utm_source=chatgpt.com "RSS Feeds - Docs by LangChain"
[17]: https://docs.langchain.com/oss/python/integrations/document_loaders?utm_source=chatgpt.com "Document loaders - Docs by LangChain"
