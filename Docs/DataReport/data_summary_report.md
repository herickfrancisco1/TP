# Data Summary Report — PetVerde

**Autor:** Herick Francisco
**Repositório:** https://github.com/herickfrancisco1/TP
**Versão:** 1.0 (Consolidada)

Este relatório documenta todas as fontes de dados utilizadas no projeto **PetVerde**, detalhando origem, volume, esquema de atributos, pipeline de tratamento, limitações conhecidas e os resultados gerados pela camada de Inteligência Artificial.

---

## 1. Visão Geral das Fontes de Dados

| # | Fonte | Natureza | Método de Coleta | Arquivos (`Raw` → `Processed`) | Volume |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Produtos Pet (Amostra)** | Sintética (seed fixa) | Script Python (`gerar_dados_amostra.py`) | `sample_products.csv` → `produtos_tratados.csv` | 120 produtos |
| 2 | **Artigos da Wikipédia** | Real | Web Scraping estático (`Beautiful Soup`) | `wiki_consumo_sustentavel.txt`, `wiki_abandono_animais.txt` | 2 artigos (~6,3 mil caracteres) |
| 3 | **Notícias (Google Notícias)** | Real | Web Scraping XML/RSS (`Beautiful Soup`) | `noticias_petverde.csv` → `noticias_tratadas.csv` | 45 notícias (39 veículos) |
| 4 | **Notícias Detalhadas** | Real | Web Scraping dinâmico (`Selenium` headless) | `noticias_detalhadas_selenium.csv` → `noticias_detalhadas.csv` | 45 registros enriquecidos |
| 5 | **Produtos Reais (OPFF)** | Real | API REST (`Open Pet Food Facts`) | `openpetfoodfacts_produtos.csv` → `produtos_reais_opff.csv` | Até 300 produtos (cães e gatos) |
| 6 | **Produtos via API PetVerde** | Usuário / Sistema | Endpoint `POST /produtos` (`FastAPI`) | `produtos_enviados_api.csv` | Dinâmico |
| 7 | **Corpus Unificado para LLM** | Derivada (Fontes 1–4) | Pipeline NLP (`preparar_corpus_llm.py`) | `corpus_llm.jsonl`, `noticias_para_sentimento.csv` | 174 trechos (~10,8 mil tokens) |
| 8 | **Upload de CSV** | Usuário | Interface Streamlit (`st.session_state`) | Memória da sessão | Dinâmico |

**Fluxo do Pipeline:** `Code/DataAcquisition/` grava dados brutos em `Data/Raw/` → `Code/DataPreparation/prepare_data.py` limpa, normaliza e grava em `Data/Processed/` → `Code/Modeling/preparar_corpus_llm.py` gera o corpus textual → FastAPI e Streamlit consomem os dados tratados.

---

## 2. Detalhamento das Fontes e Esquemas

### 2.1 Produtos Pet (Base de Amostra)
- **Script:** `Code/DataAcquisition/gerar_dados_amostra.py`
- **Atributos principais:** `id_produto` (int), `nome_produto` (str), `categoria` (Ração, Petisco, Higiene, Acessório, Brinquedo), `marca` (str), `tipo_embalagem` (Plástico não reciclável, Plástico reciclável, Papel/Kraft, Refil, Vidro), `embalagem_reciclavel` (bool), `certificacao` (str), `nota_sustentabilidade` (float, 0 a 10), `preco_reais` (float), `pegada_carbono_kgco2` (float), `ods_relacionado` (ODS 12, ODS 15 ou ambos).
- **Tratamento:** remoção de duplicatas por `id_produto`, coerção booleana, truncamento da nota no intervalo `[0, 10]` e limpeza de espaços.
- **Limitações e Uso:** base sintética criada para suprir a ausência de dados públicos brasileiros com preço e pegada de carbono por SKU. Alimenta os indicadores de categoria, o cálculo de correlação preço × sustentabilidade e as fichas textuais do corpus.

### 2.2 Artigos da Wikipédia (ODS 12 e ODS 15)
- **Script:** `Code/DataAcquisition/scrape_wikipedia.py`
- **URLs:** `pt.wikipedia.org/wiki/Consumo_sustentável` e `pt.wikipedia.org/wiki/Abandono_de_animais`.
- **Tratamento:** extração dos parágrafos do corpo principal (`#mw-content-text p`), remoção de referências numéricas (`[1]`, `[2]`) e segmentação em trechos de até 900 caracteres (`corpus_llm.jsonl`).
- **Uso:** geração de nuvem de palavras, sumarização automática e base factual para perguntas e respostas (9 trechos indexados).

### 2.3 Notícias do Google Notícias (Beautiful Soup + Selenium)
- **Scripts:** `scrape_noticias.py` (RSS) e `scrape_noticias_selenium.py` (navegador Chrome headless).
- **Termos monitorados:** *"consumo consciente pet"*, *"sustentabilidade petshop"* e *"abandono de animais adoção"*.
- **Por que Selenium foi necessário:** os links do feed RSS apontam para páginas intermediárias (`news.google.com/rss/articles/...`) que dependem de execução de JavaScript para redirecionar ao portal de origem. O Selenium aguarda o redirecionamento (`WebDriverWait`) e extrai `url_final`, `titulo_pagina`, `descricao` (via metatags `og:description` / `description`) e `status_coleta`.
- **Tratamento:** deduplicação por título, conversão de datas para UTC e *left join* pelo link original, preservando todas as 45 notícias mesmo quando um portal bloqueia raspagem ou possui paywall.

### 2.4 Produtos Reais — Open Pet Food Facts (API REST)
- **Script:** `Code/DataAcquisition/coletar_openpetfoodfacts.py`
- **Fonte:** `https://world.openpetfoodfacts.org/api/v2/search` (licença aberta ODbL).
- **Atributos:** `codigo_barras`, `nome_produto`, `marcas`, `especie` (Cão/Gato), `embalagem`, `embalagem_reciclavel` (classificada em *Sim*, *Não* ou *Sem informação* a partir das tags de material), `selos`, `vendido_no_brasil`, `ecoscore` e `url`.
- **Achado analítico (ODS 12 — Meta 12.8):** a elevada proporção de produtos reais classificados como *"Sem informação"* de embalagem evidencia a lacuna de transparência ambiental na rotulagem comercial do setor pet.

### 2.5 Corpus Unificado para Inteligência Artificial
- **Script:** `Code/Modeling/preparar_corpus_llm.py`
- **Estrutura (`Data/Processed/corpus_llm.jsonl`):** 174 documentos padronizados (9 da Wikipédia, 45 de notícias e 120 fichas descritivas de produtos), totalizando ~10.800 tokens estimados. Cada registro contém `id`, `fonte`, `tarefa_sugerida`, `titulo`, `texto`, `metadados` (`dados_sinteticos: true` nos produtos de amostra) e contagem de tokens.

---

## 3. Resultados da Aplicação dos Modelos de IA nos Dados

Os dados tratados alimentam diretamente o modelo local **`Qwen/Qwen2.5-1.5B-Instruct`** (executado via HuggingFace Transformers na rota `POST /processar_texto`):

1. **Classificação de Sentimento (`noticias_para_sentimento.csv`):**
   - Nas 45 notícias reais avaliadas, o modelo atingiu **82,2% de acurácia**, **0,693 de F1-macro** e **100% de aderência ao esquema JSON** (`{"sentimento": ..., "justificativa": ...}`).
   - *Exemplo real:* *"Número de animais abandonados no Brasil segue alarmante"* → `negativo` (*"Abandonamento de animais é um problema grave."*).
2. **Sumarização em Tópicos (Wikipédia):**
   - Condensa artigos sobre consumo sustentável em 3 a 7 tópicos objetivos voltados à gestão de petshops e hábitos de tutores.
3. **Chat Conversacional com RAG e Memória de Sessão (`st.session_state`):**
   - Recupera os *k* trechos mais relevantes do corpus e mantém o histórico dos últimos 6 turnos da conversa, permitindo perguntas de acompanhamento sem perda de contexto e exigindo citação explícita das fontes (`[wiki-wiki_abandono_animais-001]`).
   - Quando a consulta não possui correspondência no corpus, a API retorna resposta negativa controlada sem acionar o gerador, eliminando alucinações.
4. **Relatório Executivo Automatizado:**
   - Consome `GET /estatisticas` e sintetiza diagnósticos por categoria (identificando, por exemplo, a categoria *Petisco* como ponto de atenção com 57,9% de embalagens recicláveis na base de amostra) acompanhados de recomendações alinhadas ao ODS 12.