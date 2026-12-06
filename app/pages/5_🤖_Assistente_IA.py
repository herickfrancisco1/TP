"""Página do Assistente IA : usa o LLM local pela rota POST /processar_texto da API."""

import json

import pandas as pd
import plotly.express as px
import streamlit as st

from comum import (API_URL, COMANDO_API, RAIZ, carregar_corpus, carregar_csv,  # importar primeiro: ajusta o sys.path
                   chamar_api)

import prompts  # noqa: E402  (Code/Modeling)

TIMEOUT_LLM = 150  # segundos: na CPU a geração pode levar mais de um minuto

st.title("🤖 Assistente IA (LLM local)")
st.caption("Resumos, classificação de sentimento, perguntas e respostas e relatórios gerados por um modelo "
           "da HuggingFace que roda **na própria máquina**, sem nuvem, via `POST /processar_texto` da API.")

# ---------------------------------------------------------------------------
# Estado do modelo
# ---------------------------------------------------------------------------
ok, status_llm, _ = chamar_api("GET", "/llm/status")
if not ok:
    st.error(f"A API PetVerde não está respondendo em `{API_URL}`.")
    st.markdown("Abra **outro terminal** na raiz do projeto e inicie a API (ela carrega o modelo sozinha):")
    st.code(COMANDO_API, language="bash")
    st.stop()

ROTULOS_ESTADO = {"pronto": "🟢 pronto", "carregando": "🟡 carregando", "nao_carregado": "⚪ não carregado",
                  "erro": "🔴 erro"}
c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
c1.metric("Modelo", status_llm["modelo"].split("/")[-1])
c2.metric("Estado", ROTULOS_ESTADO.get(status_llm["estado"], status_llm["estado"]))
c3.metric("Dispositivo", (status_llm["dispositivo"] or "—").upper())
c4.metric("Carregou em", f"{status_llm['tempo_carregamento_s']} s" if status_llm["tempo_carregamento_s"] else "—")

if status_llm["estado"] != "pronto":
    if status_llm["estado"] == "carregando":
        st.info("O modelo está carregando. Na primeira execução os pesos (~3 GB) são baixados da HuggingFace; "
                "depois ficam em cache e o carregamento leva poucos segundos.")
    elif status_llm["estado"] == "erro":
        st.error(f"O modelo falhou ao carregar: `{status_llm['erro']}`")
    b1, b2 = st.columns(2)
    if b1.button("🔄 Atualizar estado"):
        st.rerun()
    if status_llm["estado"] in ("nao_carregado", "erro") and b2.button("⬇️ Carregar modelo"):
        chamar_api("POST", "/llm/carregar")
        st.rerun()


def mostrar_erro(corpo, codigo):
    """Exibe os erros padronizados da API (ErroAPI) de forma amigável."""
    if isinstance(corpo, dict) and "mensagem" in corpo:
        icone = {503: "⏳", 504: "⌛", 413: "📏", 422: "✏️", 502: "🧩"}.get(codigo, "⚠️")
        st.error(f"{icone} **HTTP {codigo} — {corpo['erro']}**: {corpo['mensagem']}")
        if corpo.get("dica"):
            st.caption(f"💡 {corpo['dica']}")
        if corpo.get("detalhes"):
            with st.expander("Detalhes técnicos"):
                st.json(corpo["detalhes"])
    else:
        st.error(f"HTTP {codigo or '—'}: {corpo}")


def processar(corpo_requisicao: dict):
    with st.spinner("O modelo está gerando a resposta..."):
        return chamar_api("POST", "/processar_texto", json=corpo_requisicao, timeout=TIMEOUT_LLM)


def mostrar_metricas(resposta: dict):
    m = resposta["metricas"]
    st.caption(f"⏱️ {m['tempo_segundos']} s · {m['tokens_entrada']} tokens de entrada · "
               f"{m['tokens_gerados']} gerados{' (truncado)' if m['truncado'] else ''} · "
               f"{resposta['modelo']['nome']} em {(resposta['modelo']['dispositivo'] or '').upper()}")
    with st.expander("JSON completo da resposta (ProcessarTextoResposta)"):
        st.json(resposta)


corpus = carregar_corpus()

# ---------------------------------------------------------------------------
st.divider()
aba_resumo, aba_sent, aba_qa, aba_rel = st.tabs(
    ["📝 Resumo", "🙂 Sentimento", "❓ Perguntas e respostas", "📄 Relatório"])

with aba_resumo:
    st.markdown("Resume um texto em tópicos voltados a tutores e petshops.")
    wiki = corpus[corpus["fonte"] == "wikipedia"] if not corpus.empty else pd.DataFrame()
    origem = st.radio("Texto", ["Trecho da Wikipedia (corpus)", "Digitar texto"], horizontal=True)
    if origem.startswith("Trecho") and not wiki.empty:
        trecho_id = st.selectbox("Trecho", wiki["id"],
                                 format_func=lambda i: f"{i} — {wiki.set_index('id').loc[i, 'titulo']}")
        texto = wiki.set_index("id").loc[trecho_id, "texto"]
        st.text_area("Conteúdo", texto, height=150, disabled=True)
    else:
        texto = st.text_area("Cole o texto", height=150, placeholder="Texto com pelo menos 3 caracteres")
    n_topicos = st.slider("Tópicos", 3, 7, 4)
    if st.button("Gerar resumo", type="primary"):
        ok, corpo, codigo = processar({"tipo": "resumo", "texto": texto, "n_topicos": n_topicos})
        if ok:
            for topico in corpo["resultado"]["topicos"]:
                st.markdown(f"- {topico}")
            mostrar_metricas(corpo)
        else:
            mostrar_erro(corpo, codigo)

with aba_sent:
    st.markdown("Classifica uma notícia como **positiva**, **negativa** ou **neutra** para o bem-estar animal "
                "e o consumo consciente.")
    noticias = carregar_csv("noticias_para_sentimento.csv")
    modo = st.radio("Notícia", ["Escolher das coletadas", "Digitar manchete"], horizontal=True)
    if modo.startswith("Escolher") and not noticias.empty:
        idx = st.selectbox("Notícia", noticias.index, format_func=lambda i: noticias.loc[i, "texto"][:110])
        texto_noticia = noticias.loc[idx, "texto"]
        rotulo = noticias.loc[idx, "sentimento_rotulo"] if "sentimento_rotulo" in noticias else None
    else:
        texto_noticia = st.text_input("Manchete", "Número de animais abandonados no Brasil segue alarmante")
        rotulo = None
    if st.button("Classificar", type="primary"):
        ok, corpo, codigo = processar({"tipo": "sentimento", "texto": texto_noticia})
        if ok:
            r = corpo["resultado"]
            emoji = {"positivo": "🟢", "negativo": "🔴", "neutro": "⚪"}[r["sentimento"]]
            st.subheader(f"{emoji} {r['sentimento'].capitalize()}")
            st.write(r["justificativa"])
            if isinstance(rotulo, str) and rotulo:
                st.caption(f"Rótulo de referência: **{rotulo}** "
                           f"({'acertou ✅' if rotulo == r['sentimento'] else 'errou ❌'})")
            mostrar_metricas(corpo)
        else:
            mostrar_erro(corpo, codigo)
with aba_qa:
    st.markdown(
        "Converse com o assistente usando **memória conversacional** (`st.session_state`) e RAG: "
        "a API recupera trechos do corpus (`/corpus/busca`) e mantém o contexto dos turnos anteriores."
    )
    if "historico_qa" not in st.session_state:
        st.session_state.historico_qa = []

    q1, q2, q3 = st.columns([2, 2, 1])
    k = q1.slider("Trechos de contexto (k)", 1, 6, 3)
    fonte = q2.selectbox("Fonte", ["todas", "wikipedia", "noticias", "produtos"])
    with q3:
        st.write("")
        if st.button("🗑️ Limpar chat", use_container_width=True):
            st.session_state.historico_qa = []
            st.rerun()

    for turno in st.session_state.historico_qa:
        with st.chat_message(turno["role"]):
            st.markdown(turno["content"])
            if turno.get("contexto"):
                with st.expander("Fontes consultadas neste turno"):
                    tabela = pd.DataFrame(turno["contexto"])
                    tabela["citado"] = tabela["id"].isin(turno.get("fontes_citadas", [])).map({True: "✅", False: ""})
                    st.dataframe(tabela, width="stretch", hide_index=True)

    pergunta_chat = st.chat_input("Pergunte sobre sustentabilidade, bem-estar animal ou continue a conversa...")
    if pergunta_chat:
        with st.chat_message("user"):
            st.markdown(pergunta_chat)

        historico_envio = [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.historico_qa
        ]
        requisicao = {
            "tipo": "pergunta",
            "texto": pergunta_chat,
            "k": k,
            "historico": historico_envio,
        }
        if fonte != "todas":
            requisicao["fonte"] = fonte

        ok, corpo, codigo = processar(requisicao)
        if ok:
            r = corpo["resultado"]
            with st.chat_message("assistant"):
                st.markdown(r["resposta"])
                if r["contexto"]:
                    with st.expander("Fontes consultadas neste turno"):
                        tabela = pd.DataFrame(r["contexto"])
                        tabela["citado"] = tabela["id"].isin(r["fontes_citadas"]).map({True: "✅", False: ""})
                        st.dataframe(tabela, width="stretch", hide_index=True)
                mostrar_metricas(corpo)

            st.session_state.historico_qa.append({"role": "user", "content": pergunta_chat})
            st.session_state.historico_qa.append({
                "role": "assistant",
                "content": r["resposta"],
                "contexto": r["contexto"],
                "fontes_citadas": r["fontes_citadas"],
            })
        else:
            mostrar_erro(corpo, codigo)
with aba_rel:
    st.markdown("Gera um relatório para o gestor do petshop a partir dos indicadores de `GET /estatisticas`.")
    foco = st.text_input("Foco opcional", placeholder="ex.: embalagens dos petiscos")
    if st.button("Gerar relatório", type="primary"):
        requisicao = {"tipo": "relatorio"}
        if foco.strip():
            requisicao["texto"] = foco
        ok, corpo, codigo = processar(requisicao)
        if ok:
            for paragrafo in corpo["resultado"]["paragrafos"]:
                st.markdown(paragrafo)
            mostrar_metricas(corpo)
        else:
            mostrar_erro(corpo, codigo)

# ---------------------------------------------------------------------------
st.divider()
st.subheader("🧪 Como os erros aparecem")
st.caption("Cada botão envia uma requisição com problema, para ver o tratamento de erros da API.")
e1, e2, e3 = st.columns(3)
if e1.button("Tipo inválido (422)"):
    _, corpo, codigo = processar({"tipo": "traducao", "texto": "olá"})
    mostrar_erro(corpo, codigo)
if e2.button("Sem texto (422)"):
    _, corpo, codigo = processar({"tipo": "resumo"})
    mostrar_erro(corpo, codigo)
if e3.button("Texto enorme (413)"):
    _, corpo, codigo = processar({"tipo": "resumo", "texto": "palavra " * 2000})
    mostrar_erro(corpo, codigo)

# ---------------------------------------------------------------------------
st.divider()
with st.expander("📚 Corpus e prompts usados pelo modelo"):
    if corpus.empty:
        st.warning("Corpus não encontrado. Rode `python Code/Modeling/preparar_corpus_llm.py`.")
    else:
        resumo = corpus.groupby("fonte").agg(trechos=("id", "count"),
                                             tokens_estimados=("n_tokens_estimado", "sum")).reset_index()
        g1, g2 = st.columns(2)
        g1.dataframe(resumo, width="stretch", hide_index=True)
        g2.plotly_chart(px.histogram(corpus, x="n_tokens_estimado", color="fonte", nbins=30,
                                     title="Tamanho dos trechos (tokens estimados)"), width="stretch")
    st.markdown("**Instrução de sistema**")
    st.code(prompts.INSTRUCAO_SISTEMA, language=None, wrap_lines=True)
    tarefa = st.selectbox("Template", list(prompts.TEMPLATES), format_func=lambda t: prompts.TEMPLATES[t]["nome"])
    st.code(prompts.TEMPLATES[tarefa]["template"], language=None, wrap_lines=True)

with st.expander("📈 Avaliação dos modelos candidatos"):
    arquivo_avaliacao = RAIZ / "Docs" / "Model" / "avaliacao_modelos.json"
    try:
        avaliacao = json.loads(arquivo_avaliacao.read_text(encoding="utf-8"))
        linhas = [{"modelo": r["modelo"], "acurácia": r["sentimento"]["acuracia"],
                   "F1 macro": r["sentimento"]["f1_macro"], "JSON válido (%)": r.get("pct_json_valido"),
                   "s/resposta": r["tempo_medio_sentimento_s"], "VRAM (MB)": r.get("vram_pico_mb")}
                  for r in avaliacao["llms"] + [avaliacao["classificador_bert"]] if "sentimento" in r]
        st.dataframe(pd.DataFrame(linhas), width="stretch", hide_index=True)
        st.caption("Sentimento nas notícias rotuladas. Detalhes e justificativa em "
                   "`Docs/Model/escolha_modelo_llm.md`.")
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        st.caption("Rode `python Code/Modeling/avaliar_modelos.py` para gerar a comparação.")
