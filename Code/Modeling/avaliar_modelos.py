"""
PetVerde - Comparação dos modelos candidatos (TP4)

Roda cada modelo candidato NA MÁQUINA LOCAL e mede:
- tempo de carregamento e memória (VRAM na GPU);
- acurácia e F1 macro na classificação de sentimento das 45 notícias
  rotuladas em Data/Processed/noticias_para_sentimento.csv;
- % de respostas no formato JSON pedido;
- tempo médio por resposta (GPU e, para o modelo escolhido, CPU);
- uma amostra de resumo e de pergunta e resposta, para avaliação qualitativa.

Resultado: Docs/Model/avaliacao_modelos.json (lido por Docs/Model/escolha_modelo_llm.md).

Uso:
    python Code/Modeling/avaliar_modelos.py            # todos os candidatos
    python Code/Modeling/avaliar_modelos.py --rapido   # só 10 notícias por modelo
"""

from __future__ import annotations

import argparse
import csv
import gc
import json
import pathlib
import platform
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "Code" / "Modeling"))
sys.path.insert(0, str(RAIZ / "Code" / "Deployment"))

import torch  # noqa: E402

import dados_petverde  # noqa: E402
import llm_local  # noqa: E402
import tarefas_llm  # noqa: E402

ARQ_ROTULOS = RAIZ / "Data" / "Processed" / "noticias_para_sentimento.csv"
SAIDA = RAIZ / "Docs" / "Model" / "avaliacao_modelos.json"

CANDIDATOS_LLM = [
    "Qwen/Qwen2.5-0.5B-Instruct",
    "Qwen/Qwen2.5-1.5B-Instruct",
    "Qwen/Qwen2.5-3B-Instruct",
]
# Classificador estilo BERT (encoder), só para comparação na tarefa de sentimento.
CLASSIFICADOR_BERT = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
MAPA_BERT = {"positive": "positivo", "negative": "negativo", "neutral": "neutro"}

PERGUNTA_TESTE = "Qual é o problema do abandono de animais no Brasil?"


def carregar_rotulos() -> list[dict]:
    with open(ARQ_ROTULOS, encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if r["sentimento_rotulo"]]


def metricas(reais: list[str], previstos: list[str]) -> dict:
    acuracia = sum(r == p for r, p in zip(reais, previstos)) / len(reais)
    f1s = {}
    for classe in tarefas_llm.SENTIMENTOS:
        vp = sum(r == p == classe for r, p in zip(reais, previstos))
        fp = sum(p == classe != r for r, p in zip(reais, previstos))
        fn = sum(r == classe != p for r, p in zip(reais, previstos))
        precisao = vp / (vp + fp) if vp + fp else 0.0
        revocacao = vp / (vp + fn) if vp + fn else 0.0
        f1s[classe] = 2 * precisao * revocacao / (precisao + revocacao) if precisao + revocacao else 0.0
    return {"acuracia": round(acuracia, 3), "f1_macro": round(sum(f1s.values()) / 3, 3),
            "f1_por_classe": {k: round(v, 3) for k, v in f1s.items()}}


def liberar_memoria():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()


def avaliar_llm(nome: str, noticias: list[dict], dispositivo: str, amostras: bool = True) -> dict:
    liberar_memoria()
    servico = llm_local.ServicoLLM(nome_modelo=nome, dispositivo=dispositivo, timeout_s=300)
    servico.carregar()
    if not servico.pronto:
        return {"modelo": nome, "dispositivo": dispositivo, "erro": servico.erro_carregamento}

    previstos, tempos, em_json, falhas, exemplos = [], [], 0, 0, []
    for n in noticias:
        g = servico.gerar(tarefas_llm.montar_mensagens(tarefas_llm.prompt_sentimento(n["texto"])),
                          max_novos_tokens=tarefas_llm.MAX_TOKENS_PADRAO["sentimento"])
        tempos.append(g.tempo_segundos)
        try:
            s = tarefas_llm.extrair_sentimento(g.texto)
            previstos.append(s["sentimento"])
            em_json += s["formato"] == "json"
        except tarefas_llm.SaidaInvalida:
            previstos.append("invalido")
            falhas += 1
        if len(exemplos) < 5:
            exemplos.append({"noticia": n["texto"], "rotulo": n["sentimento_rotulo"], "saida": g.texto})

    resultado = {
        "modelo": nome,
        "dispositivo": servico.dispositivo,
        "tempo_carregamento_s": servico.tempo_carregamento_s,
        "vram_pico_mb": round(torch.cuda.max_memory_allocated() / 2**20) if servico.dispositivo == "cuda" else None,
        "n_noticias": len(noticias),
        "sentimento": metricas([n["sentimento_rotulo"] for n in noticias], previstos),
        "pct_json_valido": round(100 * em_json / len(noticias), 1),
        "saidas_invalidas": falhas,
        "tempo_medio_sentimento_s": round(sum(tempos) / len(tempos), 2),
        "exemplos_sentimento": exemplos,
    }

    if amostras:
        wiki = [t for t in dados_petverde.carregar_corpus() if t["fonte"] == "wikipedia"][0]
        g = servico.gerar(tarefas_llm.montar_mensagens(tarefas_llm.prompt_resumo(wiki["texto"], 3)),
                          max_novos_tokens=tarefas_llm.MAX_TOKENS_PADRAO["resumo"])
        resultado["amostra_resumo"] = {"trecho": wiki["id"], "saida": g.texto, "tempo_s": g.tempo_segundos,
                                       "tokens_gerados": g.tokens_gerados,
                                       "tokens_por_s": round(g.tokens_gerados / max(g.tempo_segundos, 1e-6), 1)}
        trechos = dados_petverde.buscar_trechos(PERGUNTA_TESTE, 3)
        g = servico.gerar(tarefas_llm.montar_mensagens(tarefas_llm.prompt_pergunta(PERGUNTA_TESTE, trechos)),
                          max_novos_tokens=tarefas_llm.MAX_TOKENS_PADRAO["pergunta"])
        resultado["amostra_pergunta"] = {
            "pergunta": PERGUNTA_TESTE, "saida": g.texto, "tempo_s": g.tempo_segundos,
            "citacoes_validas": tarefas_llm.extrair_citacoes(g.texto, {t["id"] for t in trechos}),
        }

    del servico
    liberar_memoria()
    return resultado


def avaliar_bert(noticias: list[dict]) -> dict:
    from transformers import pipeline

    liberar_memoria()
    inicio = time.perf_counter()
    clf = pipeline("text-classification", model=CLASSIFICADOR_BERT, device=0 if torch.cuda.is_available() else -1)
    carga = time.perf_counter() - inicio
    inicio = time.perf_counter()
    saidas = clf([n["texto"] for n in noticias])
    duracao = time.perf_counter() - inicio
    previstos = [MAPA_BERT.get(s["label"], s["label"]) for s in saidas]
    del clf
    liberar_memoria()
    return {
        "modelo": CLASSIFICADOR_BERT, "tipo": "classificador (encoder, estilo BERT)",
        "tempo_carregamento_s": round(carga, 1), "n_noticias": len(noticias),
        "sentimento": metricas([n["sentimento_rotulo"] for n in noticias], previstos),
        "tempo_medio_sentimento_s": round(duracao / len(noticias), 3),
        "observacao": "Só classifica sentimento; não gera resumo, respostas nem relatório.",
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rapido", action="store_true", help="Usa só 10 notícias")
    parser.add_argument("--modelos", nargs="*", default=CANDIDATOS_LLM)
    parser.add_argument("--cpu-modelo", default=llm_local.MODELO_PADRAO,
                        help="Modelo também medido em CPU (para quem não tem GPU)")
    parser.add_argument("--cpu-noticias", type=int, default=10)
    args = parser.parse_args()

    noticias = carregar_rotulos()
    if args.rapido:
        noticias = noticias[:10]

    gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    relatorio = {
        "data": time.strftime("%Y-%m-%d %H:%M"),
        "ambiente": {"sistema": platform.platform(), "python": platform.python_version(),
                     "torch": torch.__version__, "gpu": gpu, "cpu": platform.processor()},
        "observacao_rotulos": "Rótulos de sentimento das 45 notícias feitos com apoio de IA (Claude) "
                              "e revisados pelo autor; a distribuição é desbalanceada (maioria positiva).",
        "llms": [], "classificador_bert": None, "cpu": None,
    }
    for nome in args.modelos:
        print(f"\n=== {nome} ({'cuda' if gpu else 'cpu'}) ===", flush=True)
        r = avaliar_llm(nome, noticias, "auto")
        relatorio["llms"].append(r)
        print(json.dumps({k: v for k, v in r.items() if not k.startswith(("exemplos", "amostra"))},
                         ensure_ascii=False, indent=1), flush=True)

    print(f"\n=== {CLASSIFICADOR_BERT} ===", flush=True)
    relatorio["classificador_bert"] = avaliar_bert(noticias)
    print(json.dumps(relatorio["classificador_bert"], ensure_ascii=False, indent=1), flush=True)

    if args.cpu_modelo and args.cpu_noticias:
        print(f"\n=== {args.cpu_modelo} (cpu) ===", flush=True)
        r = avaliar_llm(args.cpu_modelo, noticias[: args.cpu_noticias], "cpu", amostras=True)
        relatorio["cpu"] = r
        print(json.dumps({k: v for k, v in r.items() if not k.startswith(("exemplos", "amostra"))},
                         ensure_ascii=False, indent=1), flush=True)

    SAIDA.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSalvo em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
