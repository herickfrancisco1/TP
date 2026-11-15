"""
PetVerde - Teste de ponta a ponta da API com o LLM real (TP4)

Com a API ligada (python -m uvicorn Code.Deployment.api:app), este script:
1. espera GET /llm/status ficar "pronto";
2. chama os 4 tipos de análise e os casos de erro de entrada (422, 413);
3. opcionalmente (--url-erros), demonstra 503 e 504 numa 2a instância da API;
4. grava as respostas em Docs/Model/exemplos_api_real.json.

Uso:
    python Code/Deployment/testar_api_real.py [--url http://127.0.0.1:8000]

    # Para demonstrar 503 e 504 (PowerShell), em outro terminal:
    #   $env:PETVERDE_LLM_CARREGAR="0"; $env:PETVERDE_LLM_TIMEOUT="3"
    #   python -m uvicorn Code.Deployment.api:app --port 8001
    python Code/Deployment/testar_api_real.py --url-erros http://127.0.0.1:8001
"""

import argparse
import json
import pathlib
import time

import requests

RAIZ = pathlib.Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "Docs" / "Model" / "exemplos_api_real.json"

CASOS = [
    ("sentimento negativo", {"tipo": "sentimento", "texto": "Número de animais abandonados no Brasil segue alarmante"}),
    ("sentimento positivo", {"tipo": "sentimento", "texto": "Feira de adoção reúne cerca de 30 cães e gatos neste sábado"}),
    ("sentimento neutro", {"tipo": "sentimento", "texto": "Marcopolo transforma 3 mil garrafas pets em tecido sustentável para poltronas"}),
    ("resumo", {"tipo": "resumo", "n_topicos": 3, "texto": (
        "Consumo sustentável ou Consumo responsável é um comportamento que incorpora o fato de que os recursos "
        "são limitados, e corresponde a um engajamento ativo cívica para a qualidade de vida pessoal e coletiva. "
        "O consumo sustentável baseia-se na ideia de que o planeta não pode suportar os velhos padrões utilizados "
        "nas últimas décadas para a extração, produção, comercialização e descarte de bens.")}),
    ("pergunta (RAG)", {"tipo": "pergunta", "texto": "Qual é o problema do abandono de animais no Brasil?", "k": 3}),
    ("pergunta sem contexto", {"tipo": "pergunta", "texto": "Quem ganhou a Copa de 1970?"}),
    ("relatorio", {"tipo": "relatorio", "texto": "embalagens dos petiscos"}),
    ("erro 422 tipo inválido", {"tipo": "traducao", "texto": "olá mundo"}),
    ("erro 422 sem texto", {"tipo": "resumo"}),
    ("erro 413 texto longo", {"tipo": "resumo", "texto": "palavra " * 1000}),
]


def demonstrar_503_e_504(url: str) -> list[dict]:
    """Usa uma 2a instância da API iniciada com PETVERDE_LLM_CARREGAR=0 e PETVERDE_LLM_TIMEOUT=3:
    sem modelo carregado => 503; depois de carregar, um relatório longo passa de 3 s => 504."""
    registros = []
    corpo = {"tipo": "sentimento", "texto": "teste com o modelo desligado"}
    r = requests.post(f"{url}/processar_texto", json=corpo, timeout=30)
    registros.append({"caso": "erro 503 modelo não carregado", "requisicao": corpo, "status": r.status_code,
                      "cabecalho_retry_after": r.headers.get("retry-after"), "resposta": r.json()})
    print(f"[{r.status_code}] modelo não carregado: {r.json()['erro']} — {r.json()['mensagem'][:120]}")
    requests.post(f"{url}/llm/carregar", timeout=10)
    corpo_status = requests.get(f"{url}/llm/status", timeout=10).json()
    r = requests.post(f"{url}/processar_texto", json=corpo, timeout=30)
    if r.status_code == 503:
        registros.append({"caso": "erro 503 modelo carregando", "requisicao": corpo, "status": r.status_code,
                          "resposta": r.json()})
        print(f"[{r.status_code}] modelo carregando ({corpo_status['estado']}): {r.json()['mensagem'][:120]}")
    while requests.get(f"{url}/llm/status", timeout=10).json()["estado"] not in ("pronto", "erro"):
        time.sleep(2)
    corpo = {"tipo": "relatorio", "max_novos_tokens": 1024}
    r = requests.post(f"{url}/processar_texto", json=corpo, timeout=60)
    registros.append({"caso": "erro 504 tempo esgotado (timeout de 3 s)", "requisicao": corpo,
                      "status": r.status_code, "resposta": r.json()})
    print(f"[{r.status_code}] relatório com timeout de 3 s: {r.json().get('erro')} — {r.json().get('mensagem', '')[:120]}")
    return registros


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--url-erros", default=None,
                        help="2a instância com PETVERDE_LLM_CARREGAR=0 e PETVERDE_LLM_TIMEOUT=3 (demonstra 503 e 504)")
    args = parser.parse_args()
    url = args.url.rstrip("/")
    registros = []

    # 2) Espera ficar pronto
    inicio = time.time()
    while True:
        status = requests.get(f"{url}/llm/status", timeout=10).json()
        if status["estado"] in ("pronto", "erro"):
            break
        time.sleep(2)
    print(f"modelo {status['estado']} em ~{time.time() - inicio:.0f}s de espera: {status}")
    registros.append({"caso": "status do modelo", "status": 200, "resposta": status})

    # 3) Casos
    for nome, corpo in CASOS:
        r = requests.post(f"{url}/processar_texto", json=corpo, timeout=200)
        resposta = r.json()
        registros.append({"caso": nome, "requisicao": corpo, "status": r.status_code, "resposta": resposta})
        if r.ok:
            res = resposta["resultado"]
            resumo = {k: v for k, v in res.items() if k not in ("indicadores_usados", "contexto")}
            print(f"[{r.status_code}] {nome} ({resposta['metricas']['tempo_segundos']}s): "
                  f"{json.dumps(resumo, ensure_ascii=False)[:400]}")
        else:
            print(f"[{r.status_code}] {nome}: {resposta['erro']} — {resposta['mensagem'][:150]}")

    if args.url_erros:
        registros += demonstrar_503_e_504(args.url_erros.rstrip("/"))

    SAIDA.write_text(json.dumps(registros, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"\nSalvo em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
