"""
PetVerde - API REST com FastAPI

Expõe os dados do PetVerde (produtos, indicadores, notícias e o corpus de
textos preparado para LLMs) por meio de rotas HTTP. A aplicação Streamlit
consome esta API na página "🔌 API PetVerde".

Como executar (a partir da raiz do repositório):
    uvicorn Code.Deployment.api:app --reload

Documentação interativa gerada automaticamente pelo FastAPI:
    http://127.0.0.1:8000/docs   (Swagger UI)
    http://127.0.0.1:8000/redoc  (ReDoc)

TP4: a rota POST /processar_texto usa um LLM da HuggingFace executado
localmente (Code/Modeling/llm_local.py). O modelo é carregado em segundo
plano quando a API sobe; acompanhe em GET /llm/status.

Detalhes de cada rota em Code/Deployment/README.md.
"""

import os
import pathlib
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Optional, Union

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.exceptions import HTTPException as StarletteHTTPException

# Permite importar os módulos tanto com "uvicorn Code.Deployment.api:app"
# quanto com "uvicorn api:app" dentro da pasta.
_RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_RAIZ / "Code" / "Modeling"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import dados_petverde as dados  # noqa: E402
import llm_local  # noqa: E402
import tarefas_llm  # noqa: E402

# Textos maiores que isso são recusados com 413 (o modelo tem janela de contexto
# limitada e textos enormes deixam a geração lenta demais na CPU).
LIMITE_CARACTERES = int(os.environ.get("PETVERDE_LLM_MAX_CARACTERES", 6000))

# Um único serviço (e um único modelo em memória) para toda a API.
servico_llm = llm_local.ServicoLLM()


def obter_servico_llm() -> llm_local.ServicoLLM:
    """Dependência do FastAPI: nos testes é trocada por um modelo falso."""
    return servico_llm


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    # Carrega o modelo em segundo plano: a API já responde enquanto os pesos
    # são lidos (ou baixados na primeira vez). Até lá, /processar_texto dá 503.
    if os.environ.get("PETVERDE_LLM_CARREGAR", "1") != "0":
        servico_llm.carregar_em_segundo_plano()
    yield

DESCRICAO = """
API de dados do **PetVerde** — consumo consciente no mercado pet (ODS 12 e ODS 15).

* **Produtos**: consultar (GET) e cadastrar (POST) produtos com indicadores de sustentabilidade.
* **Indicadores**: estatísticas agregadas de sustentabilidade por categoria.
* **Notícias**: manchetes coletadas por scraping (Beautiful Soup + Selenium).
* **Corpus LLM**: textos já fatiados e prontos para resumos, sentimento e perguntas e respostas.
* **IA (LLM local)**: `POST /processar_texto` faz resumo, sentimento, perguntas e respostas (RAG) e
  relatório com um modelo da HuggingFace rodando na própria máquina, sem nuvem.

Todos os erros seguem o mesmo formato (`ErroAPI`): `erro` (código curto), `mensagem`, `dica`
e `detail` (mantido por compatibilidade).
"""

TAGS = [
    {"name": "Status", "description": "Verificação de funcionamento da API."},
    {"name": "Produtos", "description": "Consulta e cadastro de produtos pet."},
    {"name": "Indicadores", "description": "Estatísticas de sustentabilidade."},
    {"name": "Notícias", "description": "Notícias coletadas via web scraping."},
    {"name": "Corpus LLM", "description": "Textos preparados para a etapa de IA (LLMs)."},
    {"name": "IA (LLM local)", "description": "Processamento de texto com um LLM da HuggingFace rodando localmente."},
]

app = FastAPI(
    title="PetVerde API",
    description=DESCRICAO,
    version="4.0.0",
    openapi_tags=TAGS,
    lifespan=ciclo_de_vida,
)

Categoria = Literal["Ração", "Petisco", "Higiene", "Acessório", "Brinquedo"]
TipoEmbalagem = Literal["Plástico não reciclável", "Plástico reciclável", "Papel/Kraft", "Refil", "Vidro"]
Ods = Literal["ODS 12", "ODS 15", "ODS 12 e 15"]
FonteCorpus = Literal["wikipedia", "noticias", "produtos"]


# ---------------------------------------------------------------------------
# Modelos (validação automática dos dados de entrada e saída)
# ---------------------------------------------------------------------------
class ProdutoEntrada(BaseModel):
    nome_produto: str = Field(..., min_length=3, max_length=120, examples=["Ração Natural Refil 3kg"])
    categoria: Categoria = Field(..., examples=["Ração"])
    marca: str = Field(..., min_length=2, max_length=60, examples=["EcoBicho"])
    tipo_embalagem: TipoEmbalagem = Field(..., examples=["Refil"])
    certificacao: str = Field("Nenhuma", max_length=60, examples=["Selo Cruelty-Free"])
    preco_reais: float = Field(..., gt=0, le=10_000, examples=[89.9])
    pegada_carbono_kgco2: float = Field(..., ge=0, le=100, examples=[2.4])
    ods_relacionado: Ods = Field("ODS 12", examples=["ODS 12"])
    nota_sustentabilidade: Optional[float] = Field(
        None, ge=0, le=10,
        description="Opcional. Se omitida, a API calcula a nota a partir da embalagem, "
                    "certificação e pegada de carbono.",
    )


class Produto(BaseModel):
    id_produto: int
    nome_produto: str
    categoria: str
    marca: str
    tipo_embalagem: str
    embalagem_reciclavel: bool
    certificacao: str
    nota_sustentabilidade: float
    preco_reais: float
    pegada_carbono_kgco2: float
    ods_relacionado: str
    origem: str = Field(..., description="'amostra' (dataset base) ou 'api' (enviado via POST)")


class ListaProdutos(BaseModel):
    total_encontrado: int
    retornados: int
    produtos: list[Produto]


# ---------------------------------------------------------------------------
# Rotas
# ---------------------------------------------------------------------------
@app.get("/", tags=["Status"], summary="Informações da API")
def raiz():
    """Mostra o nome da API, a versão e os links da documentação."""
    return {
        "api": "PetVerde API",
        "versao": app.version,
        "documentacao": {"swagger": "/docs", "redoc": "/redoc"},
        "rotas": ["/saude", "/produtos", "/produtos/{id_produto}", "/estatisticas", "/noticias",
                  "/corpus", "/corpus/busca", "/llm/status", "/llm/carregar", "/processar_texto"],
    }


@app.get("/saude", tags=["Status"], summary="Health check")
def saude():
    """Confirma que a API está no ar e quais arquivos de dados foram encontrados."""
    return {
        "status": "ok",
        "arquivos": {
            "produtos": dados.ARQ_PRODUTOS_BASE.exists(),
            "noticias": dados.ARQ_NOTICIAS.exists(),
            "noticias_detalhadas_selenium": dados.ARQ_NOTICIAS_DETALHADAS.exists(),
            "corpus_llm": dados.ARQ_CORPUS.exists(),
        },
        "llm": servico_llm.estado.value,
    }


@app.get("/produtos", tags=["Produtos"], response_model=ListaProdutos, summary="Consultar produtos")
def listar_produtos(
    categoria: Optional[Categoria] = Query(None, description="Filtra por categoria"),
    reciclavel: Optional[bool] = Query(None, description="true = só embalagens recicláveis"),
    nota_min: Optional[float] = Query(None, ge=0, le=10, description="Nota mínima de sustentabilidade"),
    nota_max: Optional[float] = Query(None, ge=0, le=10, description="Nota máxima de sustentabilidade"),
    busca: Optional[str] = Query(None, min_length=2, description="Trecho do nome do produto"),
    ordenar_por: Literal["nota_sustentabilidade", "preco_reais", "pegada_carbono_kgco2", "id_produto"] = "nota_sustentabilidade",
    decrescente: bool = True,
    limite: int = Query(20, ge=1, le=200),
    deslocamento: int = Query(0, ge=0, description="Para paginação"),
):
    """Lista produtos (base de amostra + enviados via POST), com filtros e paginação."""
    df = dados.carregar_produtos()
    filtrados = dados.filtrar_produtos(
        df, categoria, reciclavel, nota_min, nota_max, busca,
        ordenar_por=ordenar_por, decrescente=decrescente, limite=len(df) or 1,
    )
    pagina = filtrados.iloc[deslocamento: deslocamento + limite]
    registros = dados.df_para_registros(pagina)
    return {"total_encontrado": len(filtrados), "retornados": len(registros), "produtos": registros}


@app.get("/produtos/{id_produto}", tags=["Produtos"], response_model=Produto, summary="Detalhar um produto")
def obter_produto(id_produto: int):
    """Retorna um único produto pelo seu `id_produto` (404 se não existir)."""
    produto = dados.buscar_produto(id_produto)
    if produto is None:
        raise HTTPException(status_code=404, detail=f"Produto {id_produto} não encontrado.")
    return produto


@app.post(
    "/produtos", tags=["Produtos"], response_model=Produto,
    status_code=status.HTTP_201_CREATED, summary="Cadastrar produto",
)
def criar_produto(produto: ProdutoEntrada):
    """Cadastra um novo produto. Ele é gravado em `Data/Processed/produtos_enviados_api.csv`
    e passa a aparecer nas consultas e nos indicadores. A nota de sustentabilidade é
    calculada automaticamente quando não for informada."""
    return dados.adicionar_produto(produto.model_dump())


@app.get("/estatisticas", tags=["Indicadores"], summary="Indicadores de sustentabilidade")
def estatisticas():
    """Nota média, % de embalagens recicláveis, pegada de carbono e preço médio,
    no geral e por categoria."""
    return dados.estatisticas_produtos()


@app.get("/noticias", tags=["Notícias"], summary="Consultar notícias")
def listar_noticias(
    termo: Optional[str] = Query(None, description="Termo usado na coleta, ex.: 'consumo consciente pet'"),
    busca: Optional[str] = Query(None, min_length=2, description="Palavra no título"),
    limite: int = Query(20, ge=1, le=200),
):
    """Notícias coletadas do Google Notícias (com descrição obtida via Selenium, quando disponível)."""
    df = dados.filtrar_noticias(termo, busca, limite)
    return {"retornadas": len(df), "noticias": dados.df_para_registros(df)}


@app.get("/corpus", tags=["Corpus LLM"], summary="Listar trechos do corpus")
def listar_corpus(
    fonte: Optional[FonteCorpus] = None,
    limite: int = Query(20, ge=1, le=500),
):
    """Trechos de texto (com metadados e estimativa de tokens) prontos para envio a um LLM."""
    corpus = dados.carregar_corpus()
    if fonte:
        corpus = [c for c in corpus if c["fonte"] == fonte]
    return {"total": len(corpus), "trechos": corpus[:limite]}


@app.get("/corpus/busca", tags=["Corpus LLM"], summary="Buscar trechos relevantes (base do RAG)")
def buscar_corpus(
    q: str = Query(..., min_length=3, description="Pergunta ou palavras-chave"),
    k: int = Query(3, ge=1, le=10, description="Quantidade de trechos"),
    fonte: Optional[FonteCorpus] = None,
):
    """Recupera os `k` trechos mais relevantes para uma pergunta. É o primeiro passo de um
    sistema de Perguntas e Respostas com LLM (RAG), a ser concluído na próxima etapa."""
    return {"pergunta": q, "trechos": dados.buscar_trechos(q, k, fonte)}


# ===========================================================================
# TP4 — Tratamento padronizado de erros
# ===========================================================================
class ErroAPI(BaseModel):
    """Formato único de erro devolvido por todas as rotas."""
    erro: str = Field(..., description="Código curto e estável do erro", examples=["modelo_indisponivel"])
    mensagem: str = Field(..., description="Explicação legível para o usuário")
    dica: Optional[str] = Field(None, description="O que fazer para resolver")
    detalhes: Optional[Any] = Field(None, description="Informações extras (ex.: campos inválidos)")
    detail: Any = Field(..., description="Igual a `mensagem`; mantido por compatibilidade com o FastAPI")


CODIGOS_PADRAO = {
    400: "requisicao_invalida", 404: "nao_encontrado", 405: "metodo_nao_permitido",
    413: "texto_muito_longo", 422: "entrada_invalida", 500: "erro_interno",
    502: "saida_invalida_do_modelo", 503: "servico_indisponivel", 504: "tempo_esgotado",
}


def erro_http(status_code: int, erro: str, mensagem: str, dica: Optional[str] = None,
              detalhes: Any = None, headers: Optional[dict] = None) -> HTTPException:
    return HTTPException(status_code=status_code, headers=headers,
                         detail={"erro": erro, "mensagem": mensagem, "dica": dica, "detalhes": detalhes})


def _corpo_erro(status_code: int, detail: Any) -> dict:
    if isinstance(detail, dict) and "mensagem" in detail:
        corpo = dict(detail)
    else:
        corpo = {"erro": CODIGOS_PADRAO.get(status_code, "erro_http"), "mensagem": str(detail),
                 "dica": None, "detalhes": None}
    corpo["detail"] = corpo["mensagem"]
    return jsonable_encoder(corpo)


@app.exception_handler(StarletteHTTPException)
async def tratar_http(_request: Request, exc: StarletteHTTPException):
    return JSONResponse(_corpo_erro(exc.status_code, exc.detail), status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def tratar_validacao(_request: Request, exc: RequestValidationError):
    campos = [
        {"campo": ".".join(str(p) for p in e["loc"] if p != "body"),
         "problema": e["msg"].removeprefix("Value error, ")}
        for e in exc.errors()
    ]
    resumo = "; ".join(f"{c['campo'] or 'corpo'}: {c['problema']}" for c in campos)
    corpo = {"erro": "entrada_invalida", "mensagem": f"Dados de entrada inválidos — {resumo}",
             "dica": "Confira os campos e tipos na documentação em /docs.", "detalhes": campos}
    corpo["detail"] = corpo["mensagem"]
    return JSONResponse(jsonable_encoder(corpo), status_code=422)


@app.exception_handler(Exception)
async def tratar_inesperado(_request: Request, exc: Exception):
    corpo = {"erro": "erro_interno", "mensagem": "Erro inesperado no servidor.",
             "dica": "Tente novamente; se persistir, verifique o terminal da API.",
             "detalhes": type(exc).__name__}
    corpo["detail"] = corpo["mensagem"]
    return JSONResponse(corpo, status_code=500)


# ===========================================================================
# TP4 — Modelos de entrada e de resposta da rota /processar_texto
# ===========================================================================
TipoAnalise = Literal["resumo", "sentimento", "pergunta", "relatorio"]
class MensagemChat(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1)

class ProcessarTextoEntrada(BaseModel):
    historico: list[MensagemChat] = Field(
        default_factory=list,
        description="Só para `pergunta`: turnos anteriores da conversa para memória conversacional.",
    )
    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={"examples": [
            {"tipo": "sentimento", "texto": "Número de animais abandonados no Brasil segue alarmante"},
            {"tipo": "resumo", "n_topicos": 3, "texto": "Consumo sustentável é um comportamento que incorpora "
             "o fato de que os recursos são limitados ..."},
            {"tipo": "pergunta", "texto": "Qual é o problema do abandono de animais no Brasil?", "k": 3},
            {"tipo": "relatorio"},
        ]},
    )

    tipo: TipoAnalise = Field(..., description="resumo | sentimento | pergunta | relatorio")
    texto: Optional[str] = Field(
        None, min_length=3,
        description="Texto a processar. Em `pergunta` é a pergunta do usuário. Opcional em `relatorio` "
                    f"(vira um foco extra). Máximo de {LIMITE_CARACTERES} caracteres (acima disso: 413).",
    )
    n_topicos: int = Field(5, ge=3, le=7, description="Só para `resumo`: quantidade de tópicos")
    k: int = Field(3, ge=1, le=6, description="Só para `pergunta`: trechos de contexto recuperados do corpus")
    fonte: Optional[FonteCorpus] = Field(None, description="Só para `pergunta`: restringe a busca a uma fonte")
    max_novos_tokens: Optional[int] = Field(None, ge=16, le=1024,
                                            description="Limite de tokens gerados (padrão depende do tipo)")

    @model_validator(mode="after")
    def exigir_texto(self):
        if self.tipo != "relatorio" and not self.texto:
            raise ValueError(f"o campo 'texto' é obrigatório quando tipo = '{self.tipo}'")
        return self


class ResultadoResumo(BaseModel):
    tipo: Literal["resumo"] = "resumo"
    topicos: list[str] = Field(..., description="Tópicos extraídos da resposta do modelo")


class ResultadoSentimento(BaseModel):
    tipo: Literal["sentimento"] = "sentimento"
    sentimento: Literal["positivo", "negativo", "neutro"]
    justificativa: str
    formato_saida: Literal["json", "texto"] = Field(
        ..., description="'json' se o modelo seguiu o formato pedido; 'texto' se o rótulo foi lido do texto livre")


class TrechoContexto(BaseModel):
    id: str
    fonte: str
    titulo: str
    pontuacao: int


class ResultadoPergunta(BaseModel):
    tipo: Literal["pergunta"] = "pergunta"
    resposta: str
    fontes_citadas: list[str] = Field(..., description="Ids dos trechos que o modelo citou entre colchetes")
    contexto: list[TrechoContexto] = Field(..., description="Trechos recuperados do corpus e enviados ao modelo")
    contexto_encontrado: bool


class ResultadoRelatorio(BaseModel):
    tipo: Literal["relatorio"] = "relatorio"
    paragrafos: list[str]
    indicadores_usados: dict


Resultado = Annotated[
    Union[ResultadoResumo, ResultadoSentimento, ResultadoPergunta, ResultadoRelatorio],
    Field(discriminator="tipo"),
]


class InfoModelo(BaseModel):
    nome: str
    dispositivo: Optional[str]
    execucao: Literal["local"] = "local"


class Metricas(BaseModel):
    tokens_entrada: int
    tokens_gerados: int
    tempo_segundos: float
    truncado: bool = Field(..., description="true se a resposta parou por atingir max_novos_tokens")


class ProcessarTextoResposta(BaseModel):
    tipo_analise: TipoAnalise
    descricao: str
    texto_entrada: Optional[str]
    texto_gerado: str = Field(..., description="Saída bruta do modelo (antes da interpretação)")
    resultado: Resultado
    modelo: InfoModelo
    metricas: Metricas
    processado_em: datetime


class StatusLLM(BaseModel):
    modelo: str
    estado: Literal["nao_carregado", "carregando", "pronto", "erro"]
    dispositivo: Optional[str]
    tempo_carregamento_s: Optional[float]
    memoria_gpu_mb: Optional[float]
    timeout_s: float
    ocupado: bool
    erro: Optional[str]


RESPOSTAS_ERRO = {
    413: {"model": ErroAPI, "description": "Texto maior que o limite"},
    422: {"model": ErroAPI, "description": "Entrada inválida"},
    502: {"model": ErroAPI, "description": "O modelo respondeu fora do formato esperado"},
    503: {"model": ErroAPI, "description": "Modelo não carregado, carregando ou ocupado"},
    504: {"model": ErroAPI, "description": "A geração passou do tempo limite"},
    500: {"model": ErroAPI, "description": "Falha inesperada na geração"},
}


# ===========================================================================
# TP4 — Rotas de IA
# ===========================================================================
@app.get("/llm/status", tags=["IA (LLM local)"], response_model=StatusLLM, summary="Estado do modelo local")
def status_llm(servico: llm_local.ServicoLLM = Depends(obter_servico_llm)):
    """Mostra qual modelo está configurado, se já carregou, em que dispositivo (GPU/CPU)
    e quanto tempo levou. Útil para saber quando `/processar_texto` fica disponível."""
    return servico.status()


@app.post("/llm/carregar", tags=["IA (LLM local)"], response_model=StatusLLM,
          status_code=status.HTTP_202_ACCEPTED, summary="Carregar (ou recarregar após erro) o modelo")
def carregar_llm(servico: llm_local.ServicoLLM = Depends(obter_servico_llm)):
    """Dispara o carregamento em segundo plano. Use quando a API foi iniciada com
    `PETVERDE_LLM_CARREGAR=0` ou para tentar de novo depois de uma falha."""
    if servico.estado in (llm_local.EstadoModelo.NAO_CARREGADO, llm_local.EstadoModelo.ERRO):
        servico.estado = llm_local.EstadoModelo.NAO_CARREGADO
        servico.carregar_em_segundo_plano()
    return servico.status()


@app.post("/processar_texto", tags=["IA (LLM local)"], response_model=ProcessarTextoResposta,
          responses=RESPOSTAS_ERRO, summary="Processar texto com o LLM local")
def processar_texto(entrada: ProcessarTextoEntrada,
                    servico: llm_local.ServicoLLM = Depends(obter_servico_llm)):
    """Recebe um texto e devolve o processamento feito pelo LLM local:

    * **resumo** — resume o texto em `n_topicos` tópicos;
    * **sentimento** — classifica como positivo, negativo ou neutro, com justificativa;
    * **pergunta** — busca `k` trechos no corpus (`/corpus/busca`) e responde citando as fontes;
    * **relatorio** — escreve um relatório a partir de `/estatisticas` (`texto` é um foco opcional).

    Erros: 413 texto longo, 422 entrada inválida, 503 modelo indisponível/ocupado,
    504 tempo esgotado, 502 saída fora do formato, 500 falha na geração.
    """
    if entrada.texto and len(entrada.texto) > LIMITE_CARACTERES:
        raise erro_http(
            413, "texto_muito_longo",
            f"O texto tem {len(entrada.texto)} caracteres; o limite é {LIMITE_CARACTERES}.",
            dica="Divida o texto em partes menores (ex.: os trechos de /corpus) e envie uma por vez.",
            detalhes={"caracteres": len(entrada.texto), "limite": LIMITE_CARACTERES},
        )
    if not servico.pronto:
        raise erro_http(
            503, "modelo_indisponivel", servico.mensagem_indisponivel(),
            dica="Acompanhe GET /llm/status; quando o estado for 'pronto', repita a requisição.",
            detalhes=servico.status(), headers={"Retry-After": "30"},
        )

    tipo = entrada.tipo
    trechos: list[dict] = []
    indicadores: dict = {}
    if tipo == "resumo":
        prompt = tarefas_llm.prompt_resumo(entrada.texto, entrada.n_topicos)
    elif tipo == "sentimento":
        prompt = tarefas_llm.prompt_sentimento(entrada.texto)
    elif tipo == "pergunta":
        consulta_busca = entrada.texto
        if entrada.historico:
            ultimas_perguntas = [m.content for m in entrada.historico if m.role == "user"]
            if ultimas_perguntas:
                consulta_busca = f"{ultimas_perguntas[-1]} {entrada.texto}"
        trechos = dados.buscar_trechos(consulta_busca, entrada.k, entrada.fonte)
        hist_dicts = [m.model_dump() for m in entrada.historico]
        prompt = tarefas_llm.prompt_pergunta(entrada.texto, trechos, hist_dicts) if trechos else ""
    else:
        indicadores = dados.estatisticas_produtos()
        if not indicadores.get("total_produtos"):
            raise erro_http(503, "dados_indisponiveis", "Não há produtos para gerar o relatório.",
                            dica="Rode Code/DataPreparation/prepare_data.py para gerar Data/Processed.")
        prompt = tarefas_llm.prompt_relatorio(indicadores, entrada.texto)

    if tipo == "pergunta" and not trechos:
        # Sem contexto o modelo inventaria a resposta; melhor dizer que não sabe.
        geracao = llm_local.Geracao("Não encontrei no corpus do PetVerde informações sobre essa pergunta.",
                                    0, 0, 0.0, False)
    else:
        try:
            geracao = servico.gerar(
                tarefas_llm.montar_mensagens(prompt),
                max_novos_tokens=entrada.max_novos_tokens or tarefas_llm.MAX_TOKENS_PADRAO[tipo],
            )
        except llm_local.ModeloIndisponivel as e:
            raise erro_http(503, "modelo_indisponivel", str(e), headers={"Retry-After": "30"}) from e
        except llm_local.ModeloOcupado as e:
            raise erro_http(503, "modelo_ocupado", str(e), dica="Aguarde a requisição atual terminar.",
                            headers={"Retry-After": "10"}) from e
        except llm_local.TempoEsgotado as e:
            raise erro_http(504, "tempo_esgotado", str(e),
                            dica="Envie um texto menor, reduza max_novos_tokens ou aumente PETVERDE_LLM_TIMEOUT.") from e
        except llm_local.FalhaGeracao as e:
            raise erro_http(500, "falha_na_geracao", str(e),
                            dica="Veja o terminal da API; se for falta de memória, use um texto menor.") from e

    try:
        if tipo == "resumo":
            topicos = tarefas_llm.extrair_topicos(geracao.texto)
            if not topicos:
                raise tarefas_llm.SaidaInvalida("O modelo devolveu um resumo vazio.", geracao.texto)
            resultado = ResultadoResumo(topicos=topicos[: entrada.n_topicos])
        elif tipo == "sentimento":
            s = tarefas_llm.extrair_sentimento(geracao.texto)
            resultado = ResultadoSentimento(sentimento=s["sentimento"], justificativa=s["justificativa"],
                                            formato_saida=s["formato"])
        elif tipo == "pergunta":
            resultado = ResultadoPergunta(
                resposta=geracao.texto,
                fontes_citadas=tarefas_llm.extrair_citacoes(geracao.texto, {t["id"] for t in trechos}),
                contexto=[TrechoContexto(id=t["id"], fonte=t["fonte"], titulo=t.get("titulo", ""),
                                         pontuacao=t["pontuacao"]) for t in trechos],
                contexto_encontrado=bool(trechos),
            )
        else:
            paragrafos = tarefas_llm.extrair_paragrafos(geracao.texto)
            if not paragrafos:
                raise tarefas_llm.SaidaInvalida("O modelo devolveu um relatório vazio.", geracao.texto)
            resultado = ResultadoRelatorio(paragrafos=paragrafos, indicadores_usados=indicadores)
    except tarefas_llm.SaidaInvalida as e:
        raise erro_http(502, "saida_invalida_do_modelo", str(e),
                        dica="Tente novamente ou reformule o texto. A saída bruta está em 'detalhes'.",
                        detalhes={"saida_bruta": e.saida_bruta[:1000]}) from e

    return ProcessarTextoResposta(
        tipo_analise=tipo,
        descricao=tarefas_llm.TIPOS[tipo],
        texto_entrada=entrada.texto,
        texto_gerado=geracao.texto,
        resultado=resultado,
        modelo=InfoModelo(nome=servico.nome_modelo, dispositivo=servico.dispositivo),
        metricas=Metricas(tokens_entrada=geracao.tokens_prompt, tokens_gerados=geracao.tokens_gerados,
                          tempo_segundos=geracao.tempo_segundos, truncado=geracao.truncado),
        processado_em=datetime.now(timezone.utc),
    )
