"""
Testes da integração com o LLM (TP4): rota POST /processar_texto, Response
Models e tratamento de erros.

O modelo real é substituído por um modelo falso (dependency_overrides do
FastAPI), para que os testes rodem rápido, sem GPU e sem baixar pesos. O
teste com o modelo de verdade fica em test_llm_real.py e só roda com
PETVERDE_TESTAR_LLM_REAL=1.
"""

import pytest
from fastapi.testclient import TestClient

import llm_local
import tarefas_llm
from Code.Deployment.api import LIMITE_CARACTERES, app, obter_servico_llm


class ModeloFalso(llm_local.ServicoLLM):
    """Imita o ServicoLLM: devolve uma resposta fixa ou levanta um erro programado."""

    def __init__(self, resposta="", erro=None, estado=llm_local.EstadoModelo.PRONTO):
        super().__init__(nome_modelo="modelo-falso", dispositivo="cpu", timeout_s=5)
        self.estado = estado
        self.dispositivo = "cpu"
        self.resposta = resposta
        self.erro = erro
        self.mensagens_recebidas = None

    def carregar(self):
        self.estado = llm_local.EstadoModelo.PRONTO

    def gerar(self, mensagens, max_novos_tokens=256, temperatura=0.0):
        if not self.pronto:
            raise llm_local.ModeloIndisponivel(self.mensagem_indisponivel())
        self.mensagens_recebidas = mensagens
        if self.erro:
            raise self.erro
        return llm_local.Geracao(self.resposta, tokens_prompt=42, tokens_gerados=7, tempo_segundos=0.01,
                                 truncado=False)


@pytest.fixture
def usar_modelo():
    """Instala um ModeloFalso na API e devolve um TestClient."""
    def _instalar(**kwargs):
        falso = ModeloFalso(**kwargs)
        app.dependency_overrides[obter_servico_llm] = lambda: falso
        return TestClient(app), falso
    yield _instalar
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Respostas de sucesso (Response Models)
# ---------------------------------------------------------------------------
def test_sentimento_resposta_estruturada(usar_modelo):
    cliente, _ = usar_modelo(resposta='```json\n{"sentimento": "negativo", "justificativa": "Abandono cresce."}\n```')
    r = cliente.post("/processar_texto", json={"tipo": "sentimento",
                                               "texto": "Número de animais abandonados no Brasil segue alarmante"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["tipo_analise"] == "sentimento"
    assert corpo["resultado"] == {"tipo": "sentimento", "sentimento": "negativo",
                                  "justificativa": "Abandono cresce.", "formato_saida": "json"}
    assert corpo["modelo"] == {"nome": "modelo-falso", "dispositivo": "cpu", "execucao": "local"}
    assert corpo["metricas"]["tokens_entrada"] == 42
    assert set(corpo) >= {"descricao", "texto_entrada", "texto_gerado", "processado_em"}


def test_sentimento_aceita_rotulo_em_texto_livre(usar_modelo):
    cliente, _ = usar_modelo(resposta="A notícia é positiva, pois incentiva a adoção.")
    corpo = cliente.post("/processar_texto", json={"tipo": "sentimento", "texto": "Feira de adoção"}).json()
    assert corpo["resultado"]["sentimento"] == "positivo"
    assert corpo["resultado"]["formato_saida"] == "texto"


def test_resumo_vira_lista_de_topicos(usar_modelo):
    cliente, falso = usar_modelo(resposta="- Recursos são limitados\n- **Consumo** consciente\n2. Menos descarte\n- Extra")
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "n_topicos": 3,
                                               "texto": "Consumo sustentável é um comportamento..."})
    assert r.status_code == 200
    assert r.json()["resultado"]["topicos"] == ["Recursos são limitados", "Consumo consciente", "Menos descarte"]
    # A instrução de sistema e o template do PetVerde chegam ao modelo
    assert falso.mensagens_recebidas[0]["role"] == "system"
    assert "3 tópicos" in falso.mensagens_recebidas[1]["content"]


def test_pergunta_usa_corpus_e_identifica_citacoes(usar_modelo):
    trechos = __import__("dados_petverde").buscar_trechos("abandono de animais no Brasil", 3)
    id_citado = trechos[0]["id"]
    cliente, falso = usar_modelo(resposta=f"O abandono é um problema grave [{id_citado}] [id-inventado].")
    r = cliente.post("/processar_texto", json={"tipo": "pergunta", "texto": "abandono de animais no Brasil"})
    assert r.status_code == 200
    resultado = r.json()["resultado"]
    assert resultado["contexto_encontrado"] is True
    assert len(resultado["contexto"]) == 3
    assert resultado["fontes_citadas"] == [id_citado]  # ids inexistentes são descartados
    assert id_citado in falso.mensagens_recebidas[1]["content"]


def test_pergunta_sem_contexto_nao_chama_o_modelo(usar_modelo):
    cliente, falso = usar_modelo(resposta="não deveria ser usado")
    r = cliente.post("/processar_texto", json={"tipo": "pergunta", "texto": "xyzwq kkkkk"})
    assert r.status_code == 200
    assert r.json()["resultado"]["contexto_encontrado"] is False
    assert falso.mensagens_recebidas is None


def test_relatorio_usa_estatisticas(usar_modelo):
    cliente, falso = usar_modelo(resposta="Visão geral.\n\nCategorias críticas.\n\nRecomendações.")
    r = cliente.post("/processar_texto", json={"tipo": "relatorio"})
    assert r.status_code == 200
    resultado = r.json()["resultado"]
    assert len(resultado["paragrafos"]) == 3
    assert resultado["indicadores_usados"]["total_produtos"] >= 120
    assert "pct_embalagem_reciclavel" in falso.mensagens_recebidas[1]["content"]


def test_status_do_llm(usar_modelo):
    cliente, _ = usar_modelo()
    corpo = cliente.get("/llm/status").json()
    assert corpo["estado"] == "pronto" and corpo["modelo"] == "modelo-falso"


# ---------------------------------------------------------------------------
# Tratamento de erros
# ---------------------------------------------------------------------------
def _checar_formato_erro(r, status, codigo):
    assert r.status_code == status, r.text
    corpo = r.json()
    assert corpo["erro"] == codigo
    assert corpo["mensagem"] and corpo["detail"] == corpo["mensagem"]
    return corpo


def test_503_modelo_nao_carregado(usar_modelo):
    cliente, _ = usar_modelo(estado=llm_local.EstadoModelo.NAO_CARREGADO)
    r = cliente.post("/processar_texto", json={"tipo": "sentimento", "texto": "teste de notícia"})
    corpo = _checar_formato_erro(r, 503, "modelo_indisponivel")
    assert r.headers["retry-after"] == "30"
    assert corpo["detalhes"]["estado"] == "nao_carregado"


def test_503_modelo_carregando(usar_modelo):
    cliente, _ = usar_modelo(estado=llm_local.EstadoModelo.CARREGANDO)
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "texto": "texto qualquer"})
    assert "carregando" in _checar_formato_erro(r, 503, "modelo_indisponivel")["mensagem"]


def test_503_modelo_com_erro_de_carga(usar_modelo):
    cliente, falso = usar_modelo(estado=llm_local.EstadoModelo.ERRO)
    falso.erro_carregamento = "OSError: modelo não encontrado"
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "texto": "texto qualquer"})
    assert "OSError" in _checar_formato_erro(r, 503, "modelo_indisponivel")["mensagem"]


def test_503_modelo_ocupado(usar_modelo):
    cliente, _ = usar_modelo(erro=llm_local.ModeloOcupado("ocupado"))
    r = cliente.post("/processar_texto", json={"tipo": "sentimento", "texto": "teste de notícia"})
    _checar_formato_erro(r, 503, "modelo_ocupado")


def test_504_tempo_esgotado(usar_modelo):
    cliente, _ = usar_modelo(erro=llm_local.TempoEsgotado("A geração passou de 5 s."))
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "texto": "texto qualquer"})
    assert _checar_formato_erro(r, 504, "tempo_esgotado")["dica"]


def test_500_falha_na_geracao(usar_modelo):
    cliente, _ = usar_modelo(erro=llm_local.FalhaGeracao("Memória da GPU insuficiente"))
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "texto": "texto qualquer"})
    _checar_formato_erro(r, 500, "falha_na_geracao")


def test_502_saida_fora_do_formato(usar_modelo):
    cliente, _ = usar_modelo(resposta="Não sei dizer.")
    r = cliente.post("/processar_texto", json={"tipo": "sentimento", "texto": "teste de notícia"})
    corpo = _checar_formato_erro(r, 502, "saida_invalida_do_modelo")
    assert corpo["detalhes"]["saida_bruta"] == "Não sei dizer."


def test_413_texto_muito_longo(usar_modelo):
    cliente, falso = usar_modelo(resposta="ok")
    r = cliente.post("/processar_texto", json={"tipo": "resumo", "texto": "a" * (LIMITE_CARACTERES + 1)})
    corpo = _checar_formato_erro(r, 413, "texto_muito_longo")
    assert corpo["detalhes"]["limite"] == LIMITE_CARACTERES
    assert falso.mensagens_recebidas is None


@pytest.mark.parametrize("corpo, campo", [
    ({"tipo": "traducao", "texto": "olá mundo"}, "tipo"),
    ({"tipo": "resumo"}, ""),                                # texto obrigatório
    ({"tipo": "sentimento", "texto": "   "}, "texto"),       # só espaços
    ({"tipo": "resumo", "texto": "texto ok", "n_topicos": 20}, "n_topicos"),
    ({"tipo": "pergunta", "texto": "pergunta ok", "k": 0}, "k"),
])
def test_422_entrada_invalida(usar_modelo, corpo, campo):
    cliente, _ = usar_modelo(resposta="ok")
    r = cliente.post("/processar_texto", json=corpo)
    resposta = _checar_formato_erro(r, 422, "entrada_invalida")
    assert any(d["campo"] == campo for d in resposta["detalhes"]), resposta["detalhes"]


def test_404_segue_o_mesmo_formato_de_erro():
    r = TestClient(app).get("/produtos/999999")
    _checar_formato_erro(r, 404, "nao_encontrado")


# ---------------------------------------------------------------------------
# Interpretação das saídas (funções puras)
# ---------------------------------------------------------------------------
def test_extrair_sentimento_normaliza_feminino():
    assert tarefas_llm.extrair_sentimento('{"sentimento": "Negativa", "justificativa": "x"}')["sentimento"] == "negativo"


def test_extrair_sentimento_ambiguo_e_invalido():
    with pytest.raises(tarefas_llm.SaidaInvalida):
        tarefas_llm.extrair_sentimento("Pode ser positivo ou negativo.")


def test_modelo_real_nao_carregado_da_503_sem_override():
    # Sem override, a API usa o ServicoLLM real, que nos testes não é carregado.
    r = TestClient(app).post("/processar_texto", json={"tipo": "sentimento", "texto": "teste de notícia"})
    _checar_formato_erro(r, 503, "modelo_indisponivel")


def test_extrair_topicos_formatos_do_qwen():
    saida = "Tópico 1: Recursos limitados.\nTópico 2: Novos hábitos.\n2.500 animais (linha solta)"
    assert tarefas_llm.extrair_topicos(saida) == ["Recursos limitados.", "Novos hábitos."]
