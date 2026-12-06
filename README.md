# 🐾 PetVerde — Consumo Consciente para o Mercado Pet

Dashboard analítico, API REST e Assistente de Inteligência Artificial local a serviço de um petshop sustentável, alinhados à **Agenda 2030 da ONU (ODS 12 e ODS 15)**.

**Repositório:** https://github.com/herickfrancisco1/TP

---

## 1. Objetivo e Motivação

O mercado pet brasileiro cresce aceleradamente, mas gera impactos socioambientais pouco visíveis ao consumidor: embalagens plásticas não recicláveis, pegada de carbono na cadeia de rações e altos índices de abandono de animais.

O **PetVerde** resolve esse problema integrando coleta de dados públicos, indicadores de sustentabilidade, uma API REST e um modelo de linguagem local (**`Qwen/Qwen2.5-1.5B-Instruct`**) para apoiar decisões conscientes de tutores e pequenos petshops:

- **ODS 12 — Consumo e Produção Responsáveis** (primário: metas 12.5 e 12.8)
- **ODS 15 — Vida Terrestre** (secundário: bem-estar animal e adoção responsável)

---

## 2. Funcionalidades Principais

1. **Dashboard Interativo Multipáginas (`app/`):**
   - **🏠 Início:** problema de negócio, alinhamento aos ODS, volume das bases e status da API.
   - **🛒 Produtos & Filtros:** tabela filtrável, upload de CSV complementar, exportação (CSV/XLSX) e gráficos interativos.
   - **📊 Indicadores de Sustentabilidade:** KPIs ambientais e comparação entre a base de amostra e produtos reais do **Open Pet Food Facts**.
   - **📰 Notícias & NLP:** nuvem de palavras, frequência lexical e notícias enriquecidas via **Selenium**.
   - **🔌 API PetVerde:** cliente integrado para consultas (`GET`) e cadastro de novos produtos (`POST`).
   - **🤖 Assistente IA (LLM Local):** sumarização, classificação de sentimento em JSON, **chat conversacional com RAG e memória de sessão (`st.session_state`)** e geração de relatórios gerenciais.
2. **API REST FastAPI (`Code/Deployment/api.py`):**
   - 12 rotas documentadas (`/docs` e `/redoc`), validação com Pydantic e formato único de erro (`ErroAPI`: HTTP 404, 413, 422, 500, 502, 503 e 504).
3. **LLM Local via HuggingFace Transformers (`Code/Modeling/`):**
   - Execução 100% local do modelo **`Qwen/Qwen2.5-1.5B-Instruct`** (sem dependência de nuvem ou Ollama), com suporte a GPU (`float16`) e CPU (`float32`), seleção fundamentada por benchmark (`avaliar_modelos.py`).

---

## 3. Estrutura do Projeto (TDSP)

```text
TP/
├── app/
│   ├── app.py                   # Ponto de entrada e navegação (st.navigation)
│   ├── comum.py                 # Caminhos, cache e cliente HTTP da API
│   └── pages/                   # Páginas do dashboard (0 a 5)
├── Code/
│   ├── DataAcquisition/         # Coleta: amostra, Wikipédia, Google Notícias (BS4), Selenium e Open Pet Food Facts
│   ├── DataPreparation/         # Limpeza e integração (Data/Raw -> Data/Processed)
│   ├── Modeling/                # Corpus JSONL, prompts, LLM local (llm_local.py, tarefas_llm.py) e benchmark
│   └── Deployment/              # API FastAPI (api.py) e camada de dados (dados_petverde.py)
├── Data/
│   ├── Raw/                     # Dados brutos coletados
│   └── Processed/               # Dados tratados e corpus_llm.jsonl
├── Docs/
│   ├── Project/                 # Project Charter (project_charter.md)
│   ├── DataReport/              # Data Summary Report (data_summary_report.md)
│   └── Model/                   # Plano, benchmark e escolha do modelo LLM
├── tests/                       # Suíte de testes automatizados (pytest)
├── requirements.txt
└── README.md
