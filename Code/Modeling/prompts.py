"""
PetVerde - Modelos de prompt para as tarefas com LLM local

Cada tarefa tem um template com instruções fixas e espaços para os dados
do PetVerde, garantindo padronização entre a API FastAPI e o painel Streamlit.
"""

INSTRUCAO_SISTEMA = (
    "Você é o assistente do PetVerde, um painel de consumo consciente no mercado pet "
    "alinhado aos ODS 12 (Consumo e Produção Responsáveis) e 15 (Vida Terrestre). "
    "Responda em português do Brasil, de forma objetiva, e use somente as informações "
    "fornecidas. Se a informação não estiver no contexto, diga que não sabe."
)

TEMPLATES = {
    "resumo": {
        "nome": "Resumo automático",
        "descricao": "Resume textos longos (ex.: artigos da Wikipedia) em tópicos.",
        "template": (
            "Resuma o texto abaixo em até {n_topicos} tópicos curtos, destacando o que é "
            "relevante para tutores de pets e petshops que querem consumir de forma mais "
            "sustentável.\n\nTEXTO:\n\"\"\"\n{texto}\n\"\"\""
        ),
    },
    "sentimento": {
        "nome": "Classificação de sentimento",
        "descricao": "Classifica manchetes/notícias como positiva, negativa ou neutra.",
        "template": (
            "Classifique o sentimento da notícia abaixo do ponto de vista do bem-estar animal e do "
            "consumo consciente no mercado pet, usando estes critérios:\n"
            "- positivo: fatos bons para os animais ou para a sustentabilidade (adoção, campanhas, "
            "vacinação, castração, proteção animal, produtos e práticas sustentáveis, crescimento do setor "
            "sustentável);\n"
            "- negativo: problemas (abandono, maus-tratos, morte ou ferimento de animais, erros, crimes, "
            "aumento de danos);\n"
            "- neutro: notícia apenas informativa ou sem relação clara com animais de estimação "
            "(ex.: garrafas PET, agronegócio, celebridades).\n"
            "Responda APENAS com um JSON no formato "
            '{{"sentimento": "positivo" | "negativo" | "neutro", "justificativa": "<até 20 palavras>"}}.'
            "\n\nNOTÍCIA:\n\"\"\"\n{texto}\n\"\"\""
        ),
    },
    "perguntas_respostas": {
        "nome": "Perguntas e respostas (RAG)",
        "descricao": "Responde perguntas usando apenas os trechos recuperados do corpus.",
        "template": (
            "Use somente os trechos de contexto abaixo para responder à pergunta, em no máximo "
            "4 frases. Depois de cada informação, escreva entre colchetes o id do trecho de onde ela "
            "veio, exatamente como aparece no contexto (ex.: [wiki-wiki_abandono_animais-001]).\n\n"
            "CONTEXTO:\n{contexto}\n\n"
            "PERGUNTA: {pergunta}"
        ),
    },
    "chat_rag": {
        "nome": "Chat conversacional com RAG",
        "descricao": "Responde em modo conversacional mantendo o histórico da sessão e citando fontes.",
        "template": (
            "Considere o histórico recente da conversa para manter continuidade (ex.: pronomes ou "
            "continuações de assunto) e use somente os trechos de contexto abaixo para responder, "
            "em no máximo 4 frases. Cite entre colchetes o id do trecho usado (ex.: [wiki-wiki_abandono_animais-001]).\n\n"
            "HISTÓRICO DA CONVERSA:\n{historico}\n\n"
            "CONTEXTO RECUPERADO:\n{contexto}\n\n"
            "NOVA PERGUNTA: {pergunta}"
        ),
    },
    "relatorio": {
        "nome": "Geração de relatório",
        "descricao": "Transforma os indicadores numéricos em um relatório descritivo.",
        "template": (
            "Com base nos indicadores de sustentabilidade abaixo (dados em JSON), escreva um "
            "relatório curto (3 parágrafos) para o gestor de um petshop: 1) visão geral, "
            "2) categorias que mais precisam de atenção, 3) três recomendações práticas "
            "ligadas ao ODS 12.\n\nINDICADORES:\n{indicadores_json}"
        ),
    },
}


def formatar_contexto(trechos: list[dict]) -> str:
    """Formata trechos recuperados do corpus como contexto numerado para o prompt."""
    return "\n\n".join(f"[{t['id']}] ({t['fonte']}) {t['texto']}" for t in trechos)


def formatar_historico(historico: list[dict]) -> str:
    """Formata os turnos anteriores (últimas 6 mensagens) para memória conversacional."""
    if not historico:
        return "Início da conversa."
    linhas = []
    for msg in historico[-6:]:
        papel = "Usuário" if msg.get("role") == "user" else "Assistente"
        linhas.append(f"{papel}: {msg.get('content', '').strip()}")
    return "\n".join(linhas)


def montar_prompt(tarefa: str, **campos) -> str:
    """Preenche o template da tarefa com os dados informados."""
    if tarefa not in TEMPLATES:
        raise ValueError(f"Tarefa desconhecida: {tarefa}. Opções: {list(TEMPLATES)}")
    return TEMPLATES[tarefa]["template"].format(**campos)