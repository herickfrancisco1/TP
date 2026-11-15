# Modeling — LLM local (TP3 + TP4)

| Arquivo | O que faz |
|---|---|
| `preparar_corpus_llm.py` | Junta Wikipedia, notícias e fichas de produtos em `Data/Processed/corpus_llm.jsonl` (trechos de até ~900 caracteres, com metadados e estimativa de tokens) e gera `noticias_para_sentimento.csv` (preserva rótulos já feitos) |
| `prompts.py` | Instrução de sistema e templates de prompt das 4 tarefas (resumo, sentimento, perguntas e respostas, relatório) + `montar_prompt()` |
| `llm_local.py` | **TP4** — `ServicoLLM`: carrega o modelo da HuggingFace com Transformers (GPU em float16 ou CPU em float32), gera respostas com limite de tempo e uma geração por vez, e expõe o estado (carregando/pronto/erro) |
| `tarefas_llm.py` | **TP4** — monta as mensagens de cada tarefa e interpreta a saída do modelo (tópicos, JSON de sentimento, citações, parágrafos) |
| `avaliar_modelos.py` | **TP4** — compara os modelos candidatos na máquina local e grava `Docs/Model/avaliacao_modelos.json` |

```bash
python Code/Modeling/preparar_corpus_llm.py
python Code/Modeling/llm_local.py "Explique consumo consciente no mercado pet."   # testa o modelo sem a API
python Code/Modeling/avaliar_modelos.py                                            # comparação (≈20 min com GPU)
```

Escolha do modelo em [Docs/Model/escolha_modelo_llm.md](../../Docs/Model/escolha_modelo_llm.md).
A rota que usa estes módulos é `POST /processar_texto` (`Code/Deployment/api.py`).
