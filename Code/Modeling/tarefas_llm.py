"""
PetVerde - Tarefas de linguagem natural com o LLM local (TP4)

Liga os templates de `prompts.py` ao modelo de `llm_local.py`:
1. monta as mensagens (instrução de sistema + prompt da tarefa);
2. chama o modelo;
3. interpreta a saída de texto livre num resultado estruturado
   (lista de tópicos, rótulo de sentimento, fontes citadas, parágrafos).

Se a saída do modelo não puder ser interpretada (ex.: o JSON de sentimento
vier quebrado), é levantada `SaidaInvalida`, que a API devolve como 502.
"""

from __future__ import annotations

import json
import re

import prompts

TIPOS = {
    "resumo": "Resumo automático em tópicos",
    "sentimento": "Classificação de sentimento (positivo, negativo ou neutro)",
    "pergunta": "Perguntas e respostas com contexto do corpus (RAG)",
    "relatorio": "Relatório de sustentabilidade a partir dos indicadores",
}

# Limite de tokens a gerar por tarefa (o usuário pode reduzir na requisição).
MAX_TOKENS_PADRAO = {"resumo": 320, "sentimento": 80, "pergunta": 320, "relatorio": 450}

SENTIMENTOS = ("positivo", "negativo", "neutro")


class SaidaInvalida(Exception):
    """O modelo respondeu, mas fora do formato esperado."""

    def __init__(self, mensagem: str, saida_bruta: str):
        super().__init__(mensagem)
        self.saida_bruta = saida_bruta


def montar_mensagens(prompt_usuario: str) -> list[dict]:
    return [
        {"role": "system", "content": prompts.INSTRUCAO_SISTEMA},
        {"role": "user", "content": prompt_usuario},
    ]


# ---------------------------------------------------------------------------
# Interpretação das saídas
# ---------------------------------------------------------------------------
_MARCADOR = re.compile(r"^\s*(?:[-*•]\s+|\d+[.)]\s+|t[óo]pico\s*\d+\s*[:.)-]\s*)", re.IGNORECASE)


def extrair_topicos(texto: str) -> list[str]:
    """Linhas que começam com '-', '*', '•' ou '1.' viram tópicos; sem marcadores, usa as linhas."""
    linhas = [linha.strip() for linha in texto.splitlines() if linha.strip()]
    topicos = [_MARCADOR.sub("", linha) for linha in linhas if _MARCADOR.match(linha)]
    if not topicos:
        topicos = linhas
    return [re.sub(r"\*\*(.+?)\*\*", r"\1", t).strip() for t in topicos if len(t.strip()) > 2]


def _normalizar_rotulo(valor: str) -> str | None:
    valor = valor.strip().lower()
    for rotulo in SENTIMENTOS:
        if valor.startswith(rotulo[:5]):  # aceita "positiva", "negativa", "neutra"
            return rotulo
    return None


def extrair_sentimento(texto: str) -> dict:
    """Lê o JSON {"sentimento": ..., "justificativa": ...} pedido no prompt.

    Modelos pequenos às vezes envolvem o JSON em ```json ... ``` ou escrevem algo
    antes; por isso procura o primeiro objeto {...} no texto. Se não houver JSON
    válido, aceita um rótulo escrito por extenso. Senão, SaidaInvalida.
    """
    achado = re.search(r"\{.*?\}", texto, flags=re.DOTALL)
    if achado:
        try:
            dados = json.loads(achado.group(0))
            rotulo = _normalizar_rotulo(str(dados.get("sentimento", "")))
            if rotulo:
                return {"sentimento": rotulo, "justificativa": str(dados.get("justificativa", "")).strip(),
                        "formato": "json"}
        except json.JSONDecodeError:
            pass
    rotulos = {r for r in SENTIMENTOS if re.search(rf"\b{r[:5]}\w*", texto.lower())}
    if len(rotulos) == 1:
        return {"sentimento": rotulos.pop(), "justificativa": texto.strip()[:200], "formato": "texto"}
    raise SaidaInvalida("O modelo não devolveu um sentimento reconhecível (positivo, negativo ou neutro).", texto)


def extrair_citacoes(texto: str, ids_validos: set[str]) -> list[str]:
    """Ids de trechos citados entre colchetes na resposta, ex.: [wiki-...-002]."""
    citados = re.findall(r"\[([^\[\]]+)\]", texto)
    vistos: list[str] = []
    for bloco in citados:
        for parte in re.split(r"[,;]\s*", bloco):
            parte = parte.strip()
            if parte in ids_validos and parte not in vistos:
                vistos.append(parte)
    return vistos


def extrair_paragrafos(texto: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", texto) if p.strip()]


# ---------------------------------------------------------------------------
# Prompts de cada tipo
# ---------------------------------------------------------------------------
def prompt_resumo(texto: str, n_topicos: int) -> str:
    return prompts.montar_prompt("resumo", texto=texto, n_topicos=n_topicos)


def prompt_sentimento(texto: str) -> str:
    return prompts.montar_prompt("sentimento", texto=texto)


def prompt_pergunta(pergunta: str, trechos: list[dict]) -> str:
    return prompts.montar_prompt("perguntas_respostas", pergunta=pergunta,
                                 contexto=prompts.formatar_contexto(trechos))


def prompt_relatorio(indicadores: dict, foco: str | None = None) -> str:
    prompt = prompts.montar_prompt("relatorio", indicadores_json=json.dumps(indicadores, ensure_ascii=False, indent=2))
    if foco:
        prompt += f"\n\nDê atenção especial a: {foco}"
    return prompt
