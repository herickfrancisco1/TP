# Project Charter — PetVerde: Consumo Consciente para o Mercado Pet

**Autor:** Herick Francisco
**Disciplina:** Projeto de Bloco (PB) — Ciência de Dados Aplicada
**Repositório:** https://github.com/herickfrancisco1/TP
**Versão:** 1.0 (Consolidada)

---

## 1. Problema de Negócio

O mercado pet brasileiro cresce rapidamente, mas carrega custos socioambientais pouco visíveis ao consumidor final:

- **Ambiental:** grande parte das rações, petiscos e acessórios é vendida em embalagens plásticas não recicláveis, e a pegada de carbono da cadeia de produção de ração é elevada.
- **Social:** o Brasil possui uma das maiores populações de animais abandonados do mundo, e a decisão de compra (adotar vs. comprar; produto sustentável vs. convencional) raramente é orientada por dados.
- **Governança:** poucos petshops e fabricantes divulgam de forma transparente suas práticas ESG, dificultando a comparação por parte do consumidor.

**Pergunta de negócio:** como ajudar tutores de pets e pequenos petshops a tomar decisões de compra e de gestão mais sustentáveis, utilizando dados públicos sobre produtos, abandono/adoção de animais e boas práticas ESG do setor, apoiados por um assistente de Inteligência Artificial local?

---

## 2. Objetivo do Projeto

Entregar uma plataforma integrada (**PetVerde**) composta por um **dashboard interativo (Streamlit)**, uma **API REST (FastAPI)** e um **módulo de Inteligência Artificial local (LLM via HuggingFace Transformers)** que reúnem dados do setor pet, traduzem esses dados em indicadores de sustentabilidade (ambiental e social) e oferecem ferramentas de análise textual: sumarização, classificação de sentimento, perguntas e respostas com memória conversacional (RAG) e geração de relatórios executivos.

---

## 3. Escopo da Solução

- **Aplicação Streamlit Multipáginas (`st.navigation`):**
  - *Início:* contextualização do problema de negócio, alinhamento aos ODS, resumo das fontes e monitoramento da API.
  - *Produtos & Filtros:* exploração interativa de produtos, filtros multicritério, upload de CSV complementar, exportação (CSV/XLSX) e gráficos dinâmicos.
  - *Indicadores de Sustentabilidade:* KPIs e visualizações comparando a base de amostra (120 produtos) com produtos reais coletados do Open Pet Food Facts.
  - *Notícias & NLP:* nuvem de palavras, estatísticas lexicais e consulta às notícias coletadas via Beautiful Soup e Selenium.
  - *API PetVerde:* interface integrada para testar consultas (`GET`) e cadastros (`POST`) diretamente na API REST.
  - *Assistente IA (LLM Local):* interface conectada ao modelo local `Qwen/Qwen2.5-1.5B-Instruct` para resumo em tópicos, análise de sentimento, **chat conversacional com RAG e memória de sessão (`st.session_state`)** e geração de relatórios gerenciais.
- **API REST com FastAPI (`Code/Deployment/api.py`):** 12 rotas documentadas via Swagger (`/docs`) e ReDoc (`/redoc`), validação rigorosa com Pydantic, tratamento padronizado de erros (`ErroAPI`) e suíte de testes automatizados (`pytest`).
- **Pipeline Completo de Dados (`Code/DataAcquisition/` e `Code/DataPreparation/`):** geração de dataset de amostra reprodutível, raspagem estática da Wikipédia (Beautiful Soup), raspagem dinâmica de notícias via redirecionamento JavaScript (Selenium) e consumo da API pública do Open Pet Food Facts.
- **Engenharia de Prompts e Modelagem Local (`Code/Modeling/`):** corpus padronizado em JSON Lines (`corpus_llm.jsonl`), templates de prompt estruturados (`prompts.py`) e benchmark comparativo entre modelos candidatos (`avaliar_modelos.py`).

---

## 4. Alinhamento com os ODS (Agenda 2030)

- **ODS 12 — Consumo e Produção Responsáveis (primário):**
  - *Meta 12.5:* incentivo à redução de resíduos por meio da visibilidade sobre embalagens recicláveis, refis e pegada de carbono.
  - *Meta 12.8:* ampliação do acesso à informação relevante para o desenvolvimento sustentável via dashboard público, API REST e indicadores de transparência de embalagens no Open Pet Food Facts.
- **ODS 15 — Vida Terrestre (secundário):** visibilidade a dados e notícias sobre abandono e adoção de animais, apoiando o bem-estar animal e a guarda responsável.

---

## 5. Público-Alvo e Stakeholders

| Stakeholder / Público | Papel | Interesse no PetVerde |
| :--- | :--- | :--- |
| **Herick Francisco** | Autor / Cientista de Dados | Arquitetura, implementação, testes e documentação da solução completa |
| **Tutores de pets** | Usuário final | Comparar produtos por critérios ambientais e consultar informações confiáveis sobre bem-estar animal |
| **Pequenos e médios petshops** | Usuário empresarial / Consumidor da API | Avaliar fornecedores, gerar relatórios ESG automatizados e integrar notas de sustentabilidade via API |
| **ONGs e protetores** | Beneficiário / Fonte contextual | Acompanhar notícias e indicadores sobre abandono e adoção de animais |

---

## 6. Metas e Indicadores de Sucesso (KPIs)

| # | Objetivo | Indicador (KPI) | Meta | Resultado Alcançado |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Estruturar o ciclo de Ciência de Dados | Arquitetura TDSP completa e documentada | 100% | ✅ Estrutura completa (`app/`, `Code/`, `Data/`, `Docs/`, `tests/`) |
| 2 | Integrar múltiplas fontes de dados | Nº de fontes com pipelines automatizados | ≥ 5 fontes | ✅ 5 fontes (Amostra, Wikipédia, Google Notícias BS4, Selenium, Open Pet Food Facts) |
| 3 | Entregar interface analítica fluida | Nº de páginas navegáveis | ≥ 5 páginas | ✅ 6 páginas organizadas por domínio via `st.navigation` |
| 4 | Disponibilizar serviço de dados e IA | Rotas REST documentadas e testadas | ≥ 4 rotas | ✅ 12 rotas (`GET` e `POST`) validadas com Pydantic e testes `pytest` |
| 5 | Implementar IA generativa local eficiente | Modelo local com suporte a RAG e memória | Funcional offline | ✅ `Qwen/Qwen2.5-1.5B-Instruct` via Transformers com memória conversacional (`st.session_state`) |
| 6 | Garantir qualidade e confiabilidade | Taxa de saída JSON válida no sentimento | ≥ 90% | ✅ 100% de JSON válido nas 45 notícias avaliadas (acurácia de 82,2%) |

---

## 7. Metodologia: TDSP x CRISP-DM

| Fase TDSP | Equivalente CRISP-DM | Implementação no PetVerde | Artefatos Principais |
| :--- | :--- | :--- | :--- |
| **1. Business Understanding** | Business Understanding | Definição do problema ESG no setor pet, alinhamento aos ODS 12 e 15 e definição de KPIs | `Docs/Project/project_charter.md`, `Docs/DataReport/data_summary_report.md` |
| **2. Data Acquisition & Understanding** | Data Understanding / Data Preparation | Coleta via Beautiful Soup, Selenium e API REST; limpeza, deduplicação e criação do corpus textual | `Code/DataAcquisition/`, `Code/DataPreparation/`, `Data/Raw/`, `Data/Processed/` |
| **3. Modeling** | Modeling | Engenharia de prompts, benchmark de LLMs locais, classificação de sentimento, RAG com citações e memória conversacional | `Code/Modeling/` (`llm_local.py`, `tarefas_llm.py`, `prompts.py`, `avaliar_modelos.py`), `Docs/Model/` |
| **4. Deployment** | Evaluation / Deployment | API FastAPI integrada ao dashboard Streamlit, tratamento padronizado de erros e suíte de testes | `Code/Deployment/api.py`, `app/`, `tests/` |

---

## 8. Papel do LLM, Engenharia de Prompts e Arquitetura de IA

A inteligência artificial do PetVerde opera 100% localmente por meio da biblioteca **HuggingFace Transformers** (`Code/Modeling/llm_local.py`), sem depender de servidores externos ou ferramentas de terceiros como Ollama:

1. **Modelo Selecionado:** `Qwen/Qwen2.5-1.5B-Instruct` (1,5 bilhão de parâmetros, licença Apache 2.0), escolhido após avaliação empírica contra `Qwen2.5-0.5B`, `Qwen2.5-3B` e `DistilBERT` (detalhes em `Docs/Model/escolha_modelo_llm.md`). Apresentou o melhor equilíbrio entre acurácia (82,2%), obediência estrita ao formato JSON (100%), baixa pegada de memória (~3 GB VRAM em `float16` / ~6 GB RAM em `float32` na CPU) e tempo de resposta.
2. **Templates de Prompt (`Code/Modeling/prompts.py`):**
   - *Instrução de Sistema:* define a persona técnica alinhada aos ODS 12 e 15 e impõe a regra de fidelidade estrita ao contexto fornecido.
   - *Resumo (`resumo`):* condensa textos longos em 3 a 7 tópicos acionáveis para tutores e petshops.
   - *Sentimento (`sentimento`):* classifica notícias sob a ótica de bem-estar animal e consumo consciente, exigindo resposta estritamente em JSON (`sentimento` e `justificativa`).
   - *Perguntas e Respostas + Chat Conversacional (`perguntas_respostas` e `chat_rag`):* combina recuperação de trechos relevantes do corpus (`/corpus/busca`) com o **histórico recente da sessão (`st.session_state`, últimos 6 turnos)**, exigindo citação explícita dos identificadores das fontes (`[id]`). Caso nenhum trecho relevante seja encontrado, a API bloqueia a geração para evitar alucinações.
   - *Relatório Gerencial (`relatorio`):* consome os indicadores agregados de `GET /estatisticas` e redige um diagnóstico em 3 parágrafos com recomendações ligadas ao ODS 12.

---

## 9. Riscos, Limitações e Mitigações

- **Ambiguidade lexical ("pet"):** buscas por notícias com o termo "pet" podem retornar matérias sobre garrafas PET (plástico). *Mitigação:* critério explícito de classificação neutra no prompt de sentimento e documentação no Data Summary Report.
- **Instabilidade de páginas dinâmicas (Selenium):** bloqueios de consentimento ou paywalls podem impedir a leitura da descrição completa de algumas notícias. *Mitigação:* execução desacoplada do dashboard, timeouts configurados, registro de `status_coleta` e junção *left join* preservando todas as manchetes.
- **Latência em CPU:** ambientes sem GPU NVIDIA executam o modelo em `float32` (16 s a 60 s por resposta). *Mitigação:* carregamento assíncrono no `lifespan` da API, fila serializada via *lock* (`HTTP 503` se ocupado), timeout configurável (`HTTP 504`) e suporte à troca do modelo via variável de ambiente `PETVERDE_LLM_MODELO`.