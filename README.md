# 🐾 PetVerde — Consumo Consciente para o Mercado Pet

Dashboard e API de dados a serviço de um petshop sustentável, alinhados à Agenda 2030
(ODS 12 e 15).

**TP4 · Projeto de Bloco (PB)**
**Repositório:** https://github.com/herickfrancisco1/TP

## Objetivo e motivação

O mercado pet brasileiro cresce rapidamente, mas esse crescimento carrega custos
socioambientais pouco visíveis ao consumidor final: embalagens plásticas não recicláveis, alta
pegada de carbono na cadeia produtiva de ração e uma das maiores populações de animais
abandonados do mundo.

O **PetVerde** reúne dados sobre produtos pet, traduz esses dados em indicadores simples de
sustentabilidade (ambiental e social), coleta conteúdo público da web (notícias e artigos) e
disponibiliza tudo por uma API, para ajudar tutores de pets e pequenos petshops a tomar
decisões de compra e gestão mais conscientes.

- **ODS 12 — Consumo e Produção Responsáveis** (primário)
- **ODS 15 — Vida Terrestre** (secundário)

## O que há de novo no TP4 — LLM local integrado à API

1. **Modelo de linguagem local escolhido com medições**: **Qwen/Qwen2.5-1.5B-Instruct**,
   executado com a biblioteca Transformers da HuggingFace **na própria máquina**, sem nuvem.
   Ele foi comparado com o Qwen2.5-0.5B, com o Qwen2.5-3B e com um classificador estilo BERT
   (`Code/Modeling/avaliar_modelos.py`), medindo acurácia, tempo e memória. A justificativa
   está em [Docs/Model/escolha_modelo_llm.md](Docs/Model/escolha_modelo_llm.md).
2. **Rota `POST /processar_texto`** (`Code/Deployment/api.py`), com 4 tipos de análise:
   `resumo`, `sentimento`, `pergunta` (RAG sobre o corpus, citando as fontes) e `relatorio`
   (a partir de `/estatisticas`). Também foram criadas as rotas `GET /llm/status` e
   `POST /llm/carregar`.
3. **Response Models** em Pydantic: `ProcessarTextoResposta` traz a entrada, o tipo de análise,
   a saída bruta, o **resultado estruturado** (um modelo por tipo, numa união discriminada), o
   modelo usado, o dispositivo e as métricas (tokens e tempo).
4. **Tratamento robusto de erros**: todas as rotas usam o mesmo formato de erro (`ErroAPI`:
   `erro`, `mensagem`, `dica`, `detalhes`).
   - **503**: modelo carregando, com falha ou ocupado (com `Retry-After`);
   - **504**: tempo esgotado;
   - **413**: texto longo demais;
   - **422**: entrada inválida, campo a campo;
   - **502**: o modelo respondeu fora do formato;
   - **500**: falha na geração, como falta de memória na GPU.
5. **Página 🤖 Assistente IA** no Streamlit, que chama a rota nova e mostra os erros de forma
   amigável.
6. **35 testes automatizados**: 25 novos para a IA, com um modelo falso, para rodarem sem GPU.
7. **Correções pedidas no feedback do TP3**:
   - os CSVs do Selenium (`noticias_detalhadas_selenium.csv`) e do Open Pet Food Facts
     (`openpetfoodfacts_produtos.csv`) agora estão versionados em `Data/Raw`, então as abas
     que dependem deles já abrem preenchidas;
   - a pasta `legacy_turismo_tp3/`, de outra disciplina, foi removida do repositório.

Os scrapers com Beautiful Soup (`scrape_noticias.py`, `scrape_wikipedia.py`) são os mesmos do
TP2. As novidades de coleta do TP3 foram o Selenium e a API do Open Pet Food Facts.

### Páginas do dashboard

| Seção | Página | Função |
|---|---|---|
| Visão geral | 🏠 Início | Problema de negócio, ODS, resumo dos dados e status da API |
| Análises | 🛒 Produtos & Filtros | Tabela, filtros, upload de CSV, download CSV/XLSX, gráficos |
| Análises | 📊 Indicadores de Sustentabilidade | KPIs e gráficos (amostra) + produtos reais do Open Pet Food Facts |
| Análises | 📰 Notícias & NLP | Nuvem de palavras, estatísticas de texto, notícias com descrição (Selenium) |
| Integrações | 🔌 API PetVerde | Consulta (GET) e cadastro (POST) de dados pela API FastAPI |
| Inteligência Artificial | 🤖 Assistente IA (LLM local) | Resumo, sentimento, perguntas e respostas e relatório com o LLM local |

## Estrutura do projeto (TDSP)

```
TP/
├── app/
│   ├── app.py                   # Ponto de entrada + menu de navegação (st.navigation)
│   ├── comum.py                 # Caminhos, cache e cliente da API compartilhados
│   └── pages/                   # Uma página por arquivo (0 a 5)
├── Code/
│   ├── DataAcquisition/         # Coleta: amostra, Wikipedia e notícias (BS4), Selenium, Open Pet Food Facts
│   ├── DataPreparation/         # Limpeza e junção dos dados (Raw -> Processed)
│   ├── Modeling/                # Corpus, prompts, LLM local (llm_local.py, tarefas_llm.py) e avaliação
│   └── Deployment/              # API FastAPI + camada de dados
├── Data/
│   ├── Raw/                     # Dados brutos coletados
│   └── Processed/               # Dados tratados, usados pelo app e pela API
├── Docs/
│   ├── Project/                 # Project Charter
│   ├── DataReport/              # Data Summary Report
│   └── Model/                   # Plano de LLMs, escolha do modelo e avaliação
├── tests/                       # Testes da API e da rota de IA (pytest)
├── requirements.txt
└── README.md
```

## Como executar

Requisitos: **Python 3.10 ou mais recente** e **Git**. Para a coleta com Selenium (opcional),
também é preciso ter o **Google Chrome** instalado.

Requisitos do LLM local (TP4):

| Recurso | Mínimo (CPU) | Recomendado (GPU) |
|---|---|---|
| Memória | 8 GB de RAM (o modelo ocupa ~6 GB em float32) | GPU NVIDIA com 4 GB de VRAM ou mais (o modelo ocupa ~3,5 GB em float16) |
| Disco | ~3,5 GB para os pesos (baixados uma vez para `~/.cache/huggingface`) | igual |
| Internet | Só no primeiro carregamento, para baixar os pesos | igual |

Em máquinas mais fracas, defina `PETVERDE_LLM_MODELO=Qwen/Qwen2.5-0.5B-Instruct` (cerca de 1 GB).

Os comandos abaixo são para o **PowerShell (Windows)**. No Linux/Mac, veja a observação em cada
passo.

### 1. Baixar o projeto e criar o ambiente virtual

```powershell
git clone https://github.com/herickfrancisco1/TP.git
cd TP
python -m venv venv
venv\Scripts\Activate.ps1
# Só se tiver GPU NVIDIA: PyTorch com CUDA (sem esta linha, instala a versão para CPU)
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r requirements.txt
```

- Linux/Mac: ative o ambiente com `source venv/bin/activate`.
- Se o PowerShell bloquear o `Activate.ps1` ("execução de scripts foi desabilitada"), rode uma
  vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` e ative de novo.
- Com o ambiente ativado, o terminal mostra `(venv)` no início da linha. **Ative o ambiente em
  todo terminal novo** antes de rodar os comandos dos próximos passos.

### 2. Rodar os testes da API

```powershell
python -m pytest -v
```

O resultado esperado é `35 passed`. Os testes usam uma cópia temporária da pasta `Data/`, então
não alteram os arquivos do repositório. Os testes da rota de IA usam um **modelo falso**, então
rodam em segundos e sem GPU.

### 3. Subir a API (terminal 1)

Na pasta raiz do projeto, com o ambiente ativado:

```powershell
python -m uvicorn Code.Deployment.api:app --reload
```

Deixe esse terminal aberto. A API fica em <http://127.0.0.1:8000>. A documentação interativa,
onde dá para testar cada rota com o botão **Try it out**, fica em
<http://127.0.0.1:8000/docs>.

Quando a API sobe, o LLM começa a carregar em segundo plano. Na primeira vez, os pesos (~3 GB)
são baixados, o que pode levar alguns minutos. Depois disso, o carregamento leva poucos
segundos. Acompanhe em <http://127.0.0.1:8000/llm/status>; quando aparecer `"estado": "pronto"`,
a rota `POST /processar_texto` passa a responder. Antes disso ela devolve **503** com uma
explicação.

### 4. Abrir o dashboard (terminal 2)

Abra **outro** terminal, entre na pasta do projeto, ative o ambiente (`venv\Scripts\Activate.ps1`)
e rode:

```powershell
python -m streamlit run app/app.py
```

O navegador abre em <http://localhost:8501>. Use o **menu lateral** para trocar de página. As
páginas **🔌 API PetVerde** e **🤖 Assistente IA** só funcionam com a API do passo 3 ligada; as
outras páginas funcionam mesmo sem ela.

Para encerrar a API ou o dashboard, pressione `Ctrl + C` no terminal correspondente.

### 5. (Opcional) Recoletar e preparar os dados

O repositório já traz **todos** os dados prontos em `Data/`, inclusive os CSVs gerados pelo
Selenium e pelo Open Pet Food Facts. Não é preciso rodar nada para as páginas ficarem completas.
Para coletar tudo de novo (precisa de internet), rode na ordem, com o ambiente ativado:

```powershell
python Code/DataAcquisition/gerar_dados_amostra.py
python Code/DataAcquisition/scrape_wikipedia.py
python Code/DataAcquisition/scrape_noticias.py
python Code/DataAcquisition/scrape_noticias_selenium.py     # páginas dinâmicas (usa o Chrome)
python Code/DataAcquisition/coletar_openpetfoodfacts.py    # produtos reais (API, leva ~1 min)
python Code/DataPreparation/prepare_data.py
python Code/Modeling/preparar_corpus_llm.py
```

- `scrape_noticias_selenium.py --limite 10` visita só 10 notícias, o que é útil para um teste
  rápido. Com `--mostrar-navegador`, a janela do Chrome fica visível.
- Depois de recoletar, reinicie o Streamlit (ou use **Clear cache** no menu ⋮ do canto superior
  direito) para ver os dados novos.

### Problemas comuns

| Sintoma | Solução |
|---|---|
| `streamlit`, `uvicorn` ou `pytest` "não é reconhecido como comando" | O ambiente não está ativado. Rode `venv\Scripts\Activate.ps1` ou use a forma `python -m ...` dos comandos acima |
| `ModuleNotFoundError` ao rodar algum script | Rode os comandos a partir da **pasta raiz** do projeto (onde está o `README.md`) e confira se o ambiente está ativado |
| Página **API PetVerde** mostra "A API não está respondendo" | Suba a API (passo 3) em outro terminal e clique em **Testar conexão** |
| `[Errno 10048]` ou "address already in use" ao subir a API | A porta 8000 já está em uso. Feche o outro terminal da API ou rode com `--port 8001` e defina `$env:PETVERDE_API_URL="http://127.0.0.1:8001"` antes de abrir o Streamlit |
| Selenium falha ao abrir o navegador | Instale o Google Chrome. O Selenium 4 baixa o driver sozinho na primeira execução (precisa de internet) |
| Abas "Produtos reais" ou "Com descrição (Selenium)" vazias | Os CSVs já vêm no repositório; se você apagou `Data/`, rode a coleta (passo 5) e depois `prepare_data.py` |
| `/processar_texto` devolve **503** `modelo_indisponivel` | O modelo ainda está carregando (veja `/llm/status`). Se o estado for `erro`, a mensagem diz o motivo; corrija e use `POST /llm/carregar` |
| `/processar_texto` devolve **504** `tempo_esgotado` | Comum na CPU com textos longos. Reduza o texto ou `max_novos_tokens`, aumente `PETVERDE_LLM_TIMEOUT` ou use o modelo 0.5B |
| `torch.cuda.is_available()` é `False` mesmo com GPU NVIDIA | Instale o PyTorch com CUDA (comando do passo 1) dentro do ambiente virtual |

## Fontes de dados

Detalhamento completo (campos, limitações e uso com LLMs) em
[Docs/DataReport/data_summary_report.md](Docs/DataReport/data_summary_report.md).

- Produtos pet de amostra (sintéticos), gerados localmente;
- Artigos da Wikipedia (Consumo sustentável; Abandono de animais) — Beautiful Soup;
- Notícias do Google Notícias — Beautiful Soup (RSS) + **Selenium** (página dinâmica);
- Produtos reais do **Open Pet Food Facts** — API REST;
- Produtos cadastrados pelos usuários — **API PetVerde** (`POST /produtos`).

## Documentação do projeto

- [Project Charter (v3.0)](Docs/Project/project_charter.md)
- [Data Summary Report (v2.0)](Docs/DataReport/data_summary_report.md)
- [Documentação da API](Code/Deployment/README.md)
- [Plano de uso de LLMs](Docs/Model/plano_llm.md)
- [Escolha do modelo LLM e integração local (TP4)](Docs/Model/escolha_modelo_llm.md)

## Próxima etapa (TP5)

Finalizar o projeto: refinar as respostas do assistente (busca vetorial com embeddings no RAG e
cache das respostas), polir a interface e entregar a aplicação completa, pronta para
apresentação.

## Autor

Herick Francisco

## Uso de IA

Este projeto foi desenvolvido com apoio de IA (Claude, da Anthropic) para estruturação e
implementação do código, conforme a política de Sinal Verde do curso. No TP4, a IA também
ajudou a rotular as 45 notícias usadas na avaliação de sentimento; os rótulos estão em
`Data/Processed/noticias_para_sentimento.csv` para conferência. O modelo usado **pela
aplicação** é o Qwen2.5 local, não o Claude.
