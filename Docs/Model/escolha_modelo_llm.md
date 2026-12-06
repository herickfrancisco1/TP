# Escolha do modelo LLM e integração local — PetVerde (TP4)

**Autor:** Herick Francisco · **Etapa:** TP4 · **Versão:** 1.0 · **Data:** 15/11/2026
**Repositório:** https://github.com/herickfrancisco1/TP

**Modelo escolhido:** [`Qwen/Qwen2.5-1.5B-Instruct`](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct),
executado com a biblioteca **Transformers** da HuggingFace na própria máquina, sem nenhuma
chamada a serviços na nuvem.

## 1. O que o modelo precisa fazer no PetVerde

O plano do TP3 (`Docs/Model/plano_llm.md`) definiu quatro tarefas, todas em **português do
Brasil**:

| Tarefa | Entrada | Saída esperada |
|---|---|---|
| Resumo automático | Trechos da Wikipedia (~900 caracteres) | 3 a 7 tópicos |
| Classificação de sentimento | Notícias (título + descrição do Selenium) | JSON `{"sentimento", "justificativa"}` |
| Perguntas e respostas (RAG) | Pergunta + 1 a 6 trechos do corpus | Resposta curta citando os ids dos trechos |
| Relatório | JSON de `GET /estatisticas` | Texto em 3 partes com recomendações do ODS 12 |

Isso já elimina boa parte das opções. Um classificador estilo **BERT** só resolve o
sentimento. Um modelo **T5** de resumo só resolve o resumo e exigiria um segundo modelo para
o resto. O **GPT-2** gera texto, mas não segue instruções nem domina o português. O ideal é um
**único modelo instrucional** (decoder, da família GPT) que entenda português e faça as quatro
tarefas com os templates de `Code/Modeling/prompts.py`, carregado uma vez só na memória.

## 2. Critérios

1. **Desempenho:** precisão no sentimento (acurácia e F1 macro contra 45 notícias rotuladas),
   qualidade do resumo e do RAG, obediência ao formato JSON e tempo de resposta.
2. **Custo computacional local:** memória de GPU (VRAM) ou RAM, tempo de carregamento e
   viabilidade de rodar **só em CPU** (o professor ou outro avaliador pode não ter GPU).
3. **Acessibilidade local:** pesos baixáveis com `from_pretrained` sem login nem aceite de
   termos (modelos "gated" exigem conta e token da HuggingFace), licença aberta e
   compatibilidade com Transformers e PyTorch no Windows.

## 3. Candidatos e como foram avaliados

Todos os números abaixo foram **medidos na máquina de desenvolvimento** com o script
`Code/Modeling/avaliar_modelos.py`. Os resultados brutos, com exemplos de saída de cada modelo,
estão em `Docs/Model/avaliacao_modelos.json`.

- **Máquina:** Windows 11, AMD Ryzen 5 5500 (6 núcleos), 32 GB de RAM, NVIDIA RTX 3060 com 12 GB.
- **Software:** Python 3.12, PyTorch 2.11 (CUDA 12.8) e Transformers 5.23.
- **Precisão numérica:** float16 na GPU e float32 na CPU.
- **Geração:** decodificação gulosa (sem amostragem), para que os resultados possam ser
  reproduzidos.
- **Base de avaliação do sentimento:** as 45 notícias de
  `Data/Processed/noticias_para_sentimento.csv` (manchetes), rotuladas em positivo (32),
  neutro (9) e negativo (4). A base é **desbalanceada**, então o **F1 macro** (média do F1 das
  três classes) é mais informativo que a acurácia.

| Modelo | Tipo | Licença / acesso | Parâmetros |
|---|---|---|---|
| Qwen/Qwen2.5-0.5B-Instruct | Decoder instrucional (GPT) | Apache 2.0, sem login | 0,5 B |
| **Qwen/Qwen2.5-1.5B-Instruct** | Decoder instrucional (GPT) | Apache 2.0, sem login | 1,5 B |
| Qwen/Qwen2.5-3B-Instruct | Decoder instrucional (GPT) | Qwen Research (uso não comercial), sem login | 3 B |
| lxyuan/distilbert-base-multilingual-cased-sentiments-student | Encoder classificador (BERT) | Apache 2.0, sem login | 0,135 B |

Também foram considerados, mas **não medidos**:

- **Llama 3.2 1B/3B** e **Gemma 2 2B**: são "gated", ou seja, exigem conta na HuggingFace,
  aceite de licença e token. Isso piora a acessibilidade para quem for rodar o projeto.
- **Phi-3.5-mini (3,8 B)**: ocupa ~7,6 GB e tem português mais fraco.
- **T5/mT5 e PTT5**: precisariam de *fine-tuning* para cada tarefa.
- **GPT-2**: não segue instruções.

## 4. Resultados

### 4.1 Classificação de sentimento (45 notícias, GPU)

| Modelo | Acurácia | F1 macro | F1 positivo | F1 negativo | F1 neutro | JSON válido | Tempo/notícia |
|---|---|---|---|---|---|---|---|
| Qwen2.5-0.5B | 0,667 | 0,525 | 0,787 | 0,333 | 0,455 | 95,6 % (1 saída inválida) | 2,4 s |
| **Qwen2.5-1.5B** | **0,822** | 0,693 | **0,912** | 0,667 | 0,500 | **100 %** | 2,7 s |
| Qwen2.5-3B | 0,733 | **0,728** | 0,792 | **0,800** | **0,593** | 100 % | 2,6 s |
| DistilBERT multilíngue | 0,689 | 0,428 | 0,824 | 0,462 | **0,000** | — | **0,006 s** |

### 4.2 Custo computacional

| Modelo | VRAM (pico) | Carregamento (do cache) | Velocidade do resumo (GPU) | Disco |
|---|---|---|---|---|
| Qwen2.5-0.5B | 1,0 GB | ~5 s | 24,6 tokens/s | ~1 GB |
| **Qwen2.5-1.5B** | **3,0 GB** | **~8 s** | 19,8 tokens/s | ~3,1 GB |
| Qwen2.5-3B | 6,1 GB | não medido* | 15,8 tokens/s | ~6,2 GB |
| DistilBERT | não medida (modelo pequeno) | 1,2 s | — | ~0,5 GB |

\* Na primeira execução, o tempo de carregamento inclui o download: foram 123 s para o 1.5B e
192 s para o 3B nesta rede. Depois os pesos ficam em `~/.cache/huggingface` e o carregamento
leva segundos. Na API, com o modelo em cache, o 1.5B ficou pronto em **7,8 s**.

**Somente CPU** (Qwen2.5-1.5B em float32, mesma máquina, sem GPU):

| Tarefa | Tempo |
|---|---|
| Sentimento (por notícia) | 15,8 s |
| Resumo em 3 tópicos | 16,0 s (3,4 tokens/s) |
| Pergunta e resposta (RAG) | 60,8 s |
| Memória | ~6 GB de RAM (1,5 bilhão de parâmetros × 4 bytes) |

Nos testes só com CPU, o 1.5B ficou abaixo do tempo limite padrão da API (90 s). Na medição de
CPU, as 10 primeiras notícias eram todas positivas, então a acurácia de 100% nessa amostra não
indica qualidade: serve só para medir o tempo. A qualidade é a mesma do teste na GPU.

### 4.3 Avaliação qualitativa (mesmo trecho e mesma pergunta para todos)

- **Resumo** (trecho "Consumo sustentável" da Wikipedia):
  - o **0.5B** produziu frases confusas ("É o uso de recursos que seja limitado");
  - o **1.5B** fez três tópicos corretos e curtos;
  - o **3B** fez tópicos melhores e mais voltados ao petshop, porém longos (11 s contra 2,7 s).
- **RAG** ("Qual é o problema do abandono de animais no Brasil?"):
  - os três usaram os dados certos do trecho (12% e 13% das apreensões em São Paulo);
  - com o prompt original, só o **3B** citou o id do trecho;
  - depois de deixar a instrução de citação mais explícita, com um exemplo de id, o **1.5B**
    passou a citar a fonte;
  - no teste da API ele também acrescentou uma informação que não está no trecho ("região
    sul e centro-oeste"). É uma alucinação típica de modelos pequenos (ver §7).
- **DistilBERT:** nunca previu "neutro" (F1 = 0). Ele foi treinado com avaliações de
  produtos, não com notícias, e só faz classificação.

## 5. Decisão e justificativa

**Escolha: Qwen2.5-1.5B-Instruct.**

1. **Desempenho:**
   - teve a **maior acurácia** (82%) e o melhor F1 na classe dominante (positivo, 0,91);
   - **100% das respostas** vieram no formato JSON pedido, o que torna a API confiável;
   - faz as **quatro tarefas** com um só modelo e qualidade adequada.
   - O 3B tem F1 macro um pouco maior (0,73 contra 0,69), por acertar mais negativos e
     neutros. Essa diferença vem de poucas notícias: um acerto a mais em "negativo" muda muito
     o F1, porque há só 4 exemplos.
2. **Custo computacional local:**
   - ocupa metade da memória do 3B (**3 GB** contra 6 GB);
   - gera respostas mais rápido;
   - é **utilizável só em CPU** (de 16 a 60 s por resposta, com 8 GB de RAM). O 3B não foi
     medido na CPU, mas, com o dobro de parâmetros, a estimativa é que fique perto ou acima do
     tempo limite de 90 s no RAG.
   - Isso importa porque quem for avaliar o projeto pode não ter GPU.
3. **Acessibilidade local:**
   - licença **Apache 2.0**, sem login nem token;
   - carrega com `AutoModelForCausalLM.from_pretrained(...)` da Transformers e funciona
     **offline** depois do primeiro download (testado com `HF_HUB_OFFLINE=1`);
   - o 3B tem licença de pesquisa, não comercial, o que limitaria o PetVerde como produto.
4. **Flexibilidade:**
   - o modelo é configurado pela variável `PETVERDE_LLM_MODELO`;
   - em máquinas fracas, basta usar o **0.5B** (1 GB);
   - com GPU de sobra e uso não comercial, o **3B** pode ser usado sem mudar código.

## 6. Como a integração local foi feita

```
Streamlit (🤖 Assistente IA) ──HTTP──► FastAPI  POST /processar_texto
                                          │  ProcessarTextoEntrada (Pydantic) → valida (422) e tamanho (413)
                                          │  tarefas_llm.py → monta prompt (prompts.py) + busca no corpus (RAG)
                                          ▼
                              llm_local.ServicoLLM  (Transformers + PyTorch, na própria máquina)
                                          │  um modelo em memória, uma geração por vez, tempo limite
                                          ▼
                        saída do modelo → tarefas_llm.py interpreta → ProcessarTextoResposta (Pydantic)
```

1. **Carregamento** (`Code/Modeling/llm_local.py`):
   - quando a API sobe (`lifespan` do FastAPI), `ServicoLLM` carrega o modelo em uma
     *thread* separada, com `AutoTokenizer` e `AutoModelForCausalLM.from_pretrained`;
   - na GPU usa float16 e, sem GPU, float32;
   - a API responde enquanto o modelo carrega; nesse período, `/processar_texto` devolve
     **503** e `GET /llm/status` mostra o estado (`carregando`, `pronto` ou `erro`);
   - se o carregamento falhar, o erro fica registrado e pode ser tentado de novo com
     `POST /llm/carregar`.
2. **Geração:**
   - usa `apply_chat_template` com a instrução de sistema do PetVerde e o template da tarefa;
   - roda `model.generate` com decodificação gulosa e `max_time` igual ao tempo limite;
   - um *lock* garante uma geração por vez (o modelo ocupa a GPU inteira);
   - se a geração passar do limite, a API devolve **504**; se faltar memória na GPU, **500**,
     com uma mensagem clara.
3. **Tarefas** (`Code/Modeling/tarefas_llm.py`):
   - o resultado de cada tipo de análise é interpretado em campos estruturados: tópicos do
     resumo, JSON de sentimento (tolerante a ```` ```json ```` e a rótulos no feminino), ids
     citados no RAG (só os que existem no contexto) e parágrafos do relatório;
   - se não for possível interpretar, a API devolve **502** com a saída bruta em `detalhes`;
   - no RAG, se a busca não achar nenhum trecho, o modelo **não é chamado**, para evitar uma
     resposta inventada.
4. **Response Models** (`Code/Deployment/api.py`):
   - `ProcessarTextoResposta` traz `tipo_analise`, `descricao`, `texto_entrada`, a saída bruta
     (`texto_gerado`), o `resultado` (uma **união discriminada** pelo campo `tipo`, com um
     modelo Pydantic por tarefa), o `modelo` (nome, dispositivo e `execucao: "local"`), as
     `metricas` (tokens de entrada, tokens gerados, tempo e se a resposta foi truncada) e
     `processado_em`;
   - o FastAPI valida a resposta antes de enviar, então um campo fora do formato vira erro do
     servidor e nunca um JSON inconsistente para o cliente.
5. **Erros:**
   - todas as rotas usam o mesmo formato, `ErroAPI` (`erro`, `mensagem`, `dica`, `detalhes`
     e `detail`);
   - códigos: 413, 422 (com a lista de campos inválidos), 500, 502, 503 (com o cabeçalho
     `Retry-After`) e 504;
   - a tabela completa está em `Code/Deployment/README.md`.
6. **Testes:**
   - `tests/test_llm.py` tem 25 testes com um **modelo falso** (injetado com
     `app.dependency_overrides`), cobrindo cada tipo de análise e cada código de erro; com
     os testes antigos da API, são 35, e todos passam;
   - `Code/Deployment/testar_api_real.py` testou a API real, com o modelo na GPU, inclusive
     o 503 (modelo desligado e carregando) e o 504 (tempo limite de 3 s). As respostas estão
     em `Docs/Model/exemplos_api_real.json`.

### Exemplos reais (API com Qwen2.5-1.5B na RTX 3060)

| Requisição | Resultado | Tempo |
|---|---|---|
| sentimento: "Número de animais abandonados no Brasil segue alarmante" | `negativo`, "Abandonamento de animais é um problema grave." | 1,8 s |
| sentimento: "Feira de adoção reúne cerca de 30 cães e gatos neste sábado" | `positivo` | 3,4 s |
| sentimento: "Marcopolo transforma 3 mil garrafas pets em tecido sustentável..." | `positivo` (**erro**: o rótulo é neutro, porque "pets" são garrafas) | 3,6 s |
| resumo (3 tópicos) do trecho "Consumo sustentável" | "Conscientizar sobre recursos limitados e impacto ambiental"; "Engajamento ativo cívico..."; "Base da sustentabilidade: uso racional dos recursos naturais" | 4,1 s |
| pergunta: "Qual é o problema do abandono de animais no Brasil?" | Resposta com citação `[wiki-wiki_abandono_animais-001]` | 4,3 s |
| pergunta: "Quem ganhou a Copa de 1970?" | "Não encontrei no corpus do PetVerde..." (modelo não chamado) | 0 s |
| relatório com foco "embalagens dos petiscos" | Visão geral, Petisco como categoria crítica (57,9% recicláveis) e 3 recomendações do ODS 12 | 26 s |
| `{"tipo": "traducao"}` | **422** `entrada_invalida`: "tipo: Input should be 'resumo', 'sentimento', 'pergunta' or 'relatorio'" | — |
| texto com 7.999 caracteres | **413** `texto_muito_longo` | — |
| API iniciada com `PETVERDE_LLM_CARREGAR=0` | **503** `modelo_indisponivel` + `Retry-After: 30` | — |
| relatório com `PETVERDE_LLM_TIMEOUT=3` | **504** `tempo_esgotado`: "A geração passou de 3 s." | — |

## 7. Limitações e próximos passos (TP5)

- **Alucinação no RAG:** o 1.5B às vezes acrescenta fatos que não estão no contexto. Para
  reduzir isso:
  - a instrução de sistema já manda usar só o contexto;
  - as fontes citadas são conferidas contra o contexto;
  - a API não chama o modelo quando não há contexto.
  - No TP5, a busca por palavras pode ser trocada por **embeddings**, para recuperar trechos
    melhores.
- **Notícias ambíguas:** a busca por "pet" traz notícias de garrafas PET. O modelo confundiu
  uma delas. Um filtro de relevância antes da classificação resolveria.
- **Base de avaliação pequena e desbalanceada:**
  - são 45 notícias, com só 4 negativas;
  - os rótulos foram feitos com apoio de IA (Claude) e precisam ser **revisados pelo autor**
    (coluna `sentimento_rotulo`);
  - ampliar a base daria mais segurança na comparação entre o 1.5B e o 3B.
- **Relatório lento:** o relatório leva cerca de 26 s na GPU e mais de 1 minuto na CPU. No
  TP5, as respostas podem ser guardadas em cache e o texto pode ser exibido à medida que é
  gerado (*streaming*).

## 8. Uso de IA (política Sinal Verde)

Este trabalho usou o **Claude (Anthropic)**, via Claude Code, como assistente para:

- estruturar e escrever o código da integração (`llm_local.py`, `tarefas_llm.py`, rotas e
  Response Models);
- escrever os testes, o script de avaliação e esta documentação;
- fazer uma rotulagem inicial das 45 notícias.

Todos os números deste documento foram medidos executando os scripts do repositório. As
saídas brutas estão em `Docs/Model/avaliacao_modelos.json` e
`Docs/Model/exemplos_api_real.json`. O modelo de linguagem **usado pela aplicação** é o Qwen2.5,
executado localmente. O Claude não é chamado pela aplicação.

## Referências

- Qwen Team. *Qwen2.5 Technical Report*, 2024. https://arxiv.org/abs/2412.15115
- Model cards no HuggingFace Hub: https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct ·
  https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct · https://huggingface.co/Qwen/Qwen2.5-3B-Instruct ·
  https://huggingface.co/lxyuan/distilbert-base-multilingual-cased-sentiments-student
- HuggingFace Transformers — documentação de geração de texto e *chat templates*:
  https://huggingface.co/docs/transformers
- FastAPI — Response Model, tratamento de erros, *lifespan* e *dependency overrides*:
  https://fastapi.tiangolo.com
