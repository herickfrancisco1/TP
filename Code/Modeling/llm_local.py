"""
PetVerde - Execução local de um LLM da HuggingFace (TP4)

Carrega um modelo de linguagem com a biblioteca Transformers, na própria
máquina, sem chamar nenhum serviço na nuvem. Depois do primeiro download, os
pesos ficam no cache local da HuggingFace (~/.cache/huggingface) e o modelo
funciona offline (defina HF_HUB_OFFLINE=1 para garantir).

Modelo padrão: Qwen/Qwen2.5-1.5B-Instruct (justificativa em Docs/Model/escolha_modelo_llm.md).

Configuração por variáveis de ambiente:
    PETVERDE_LLM_MODELO       id do modelo na HuggingFace ou caminho de uma pasta local
    PETVERDE_LLM_DISPOSITIVO  "auto" (padrão), "cuda" ou "cpu"
    PETVERDE_LLM_TIMEOUT      tempo máximo de geração, em segundos (padrão 90)
    PETVERDE_LLM_CARREGAR     "1" (padrão) carrega o modelo quando a API sobe; "0" não carrega

Uso direto (sem API):
    python Code/Modeling/llm_local.py "Resuma: consumo consciente é ..."
"""

from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from dataclasses import dataclass
from enum import Enum

MODELO_PADRAO = "Qwen/Qwen2.5-1.5B-Instruct"


class EstadoModelo(str, Enum):
    NAO_CARREGADO = "nao_carregado"
    CARREGANDO = "carregando"
    PRONTO = "pronto"
    ERRO = "erro"


# ---------------------------------------------------------------------------
# Exceções do serviço (a API converte cada uma num código HTTP adequado)
# ---------------------------------------------------------------------------
class ErroLLM(Exception):
    """Base das falhas do serviço de LLM."""


class ModeloIndisponivel(ErroLLM):
    """O modelo não está carregado (ainda carregando, desligado ou falhou ao carregar)."""


class ModeloOcupado(ErroLLM):
    """Já existe uma geração em andamento e a fila de espera estourou."""


class TempoEsgotado(ErroLLM):
    """A geração passou do tempo limite."""


class FalhaGeracao(ErroLLM):
    """Erro inesperado durante a geração (ex.: falta de memória na GPU)."""


@dataclass
class Geracao:
    texto: str
    tokens_prompt: int
    tokens_gerados: int
    tempo_segundos: float
    truncado: bool  # True se parou por atingir max_novos_tokens


class ServicoLLM:
    """Mantém um único modelo carregado em memória e serializa as gerações.

    Carregar o modelo leva alguns segundos (e baixa os pesos na primeira vez),
    então isso é feito uma vez, em segundo plano, quando a API inicia.
    """

    def __init__(self, nome_modelo: str | None = None, dispositivo: str | None = None,
                 timeout_s: float | None = None):
        self.nome_modelo = nome_modelo or os.environ.get("PETVERDE_LLM_MODELO", MODELO_PADRAO)
        self.dispositivo_pedido = (dispositivo or os.environ.get("PETVERDE_LLM_DISPOSITIVO", "auto")).lower()
        self.timeout_s = float(timeout_s or os.environ.get("PETVERDE_LLM_TIMEOUT", 90))
        self.estado = EstadoModelo.NAO_CARREGADO
        self.erro_carregamento: str | None = None
        self.dispositivo: str | None = None
        self.tempo_carregamento_s: float | None = None
        self.memoria_gpu_mb: float | None = None
        self._modelo = None
        self._tokenizer = None
        self._lock_geracao = threading.Lock()
        self._lock_carga = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="llm")

    # ------------------------------------------------------------------ carga
    def carregar(self) -> None:
        """Baixa (se preciso) e carrega o modelo. Erros ficam em `erro_carregamento`."""
        with self._lock_carga:
            if self.estado in (EstadoModelo.PRONTO, EstadoModelo.CARREGANDO):
                return
            self.estado = EstadoModelo.CARREGANDO
            self.erro_carregamento = None
        inicio = time.perf_counter()
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer

            if self.dispositivo_pedido == "auto":
                dispositivo = "cuda" if torch.cuda.is_available() else "cpu"
            else:
                dispositivo = self.dispositivo_pedido
            if dispositivo == "cuda" and not torch.cuda.is_available():
                raise RuntimeError("PETVERDE_LLM_DISPOSITIVO=cuda, mas nenhuma GPU CUDA foi encontrada.")
            # float16 na GPU (metade da memória); float32 na CPU (float16 é lento/instável em CPU).
            dtype = torch.float16 if dispositivo == "cuda" else torch.float32

            tokenizer = AutoTokenizer.from_pretrained(self.nome_modelo)
            modelo = AutoModelForCausalLM.from_pretrained(self.nome_modelo, dtype=dtype)
            modelo.to(dispositivo)
            modelo.eval()

            self._tokenizer, self._modelo, self.dispositivo = tokenizer, modelo, dispositivo
            if dispositivo == "cuda":
                self.memoria_gpu_mb = round(torch.cuda.memory_allocated() / 2**20, 1)
            self.tempo_carregamento_s = round(time.perf_counter() - inicio, 1)
            self.estado = EstadoModelo.PRONTO
        except Exception as erro:  # noqa: BLE001 - qualquer falha vira estado "erro" com mensagem
            self.erro_carregamento = f"{type(erro).__name__}: {erro}"
            self.estado = EstadoModelo.ERRO

    def carregar_em_segundo_plano(self) -> threading.Thread:
        thread = threading.Thread(target=self.carregar, name="carregar-llm", daemon=True)
        thread.start()
        return thread

    @property
    def pronto(self) -> bool:
        return self.estado == EstadoModelo.PRONTO

    def status(self) -> dict:
        return {
            "modelo": self.nome_modelo,
            "estado": self.estado.value,
            "dispositivo": self.dispositivo,
            "tempo_carregamento_s": self.tempo_carregamento_s,
            "memoria_gpu_mb": self.memoria_gpu_mb,
            "timeout_s": self.timeout_s,
            "ocupado": self._lock_geracao.locked(),
            "erro": self.erro_carregamento,
        }

    def contar_tokens(self, texto: str) -> int:
        """Tokens reais (tokenizer do modelo) ou estimativa de ~4 caracteres por token."""
        if self._tokenizer is not None:
            return len(self._tokenizer.encode(texto))
        return max(1, len(texto) // 4)

    # --------------------------------------------------------------- geração
    def gerar(self, mensagens: list[dict], max_novos_tokens: int = 256, temperatura: float = 0.0) -> Geracao:
        """Gera a resposta para uma conversa no formato [{"role": ..., "content": ...}]."""
        if not self.pronto:
            raise ModeloIndisponivel(self.mensagem_indisponivel())
        # Uma geração por vez: o modelo ocupa a GPU/CPU inteira.
        if not self._lock_geracao.acquire(timeout=self.timeout_s):
            raise ModeloOcupado("O modelo está ocupado com outra requisição. Tente novamente em instantes.")
        try:
            futuro = self._executor.submit(self._gerar_sincrono, mensagens, max_novos_tokens, temperatura)
            try:
                # +5 s de folga: o próprio generate() já para em max_time.
                return futuro.result(timeout=self.timeout_s + 5)
            except FuturesTimeout as erro:
                raise TempoEsgotado(f"A geração passou de {self.timeout_s:.0f} s.") from erro
        finally:
            self._lock_geracao.release()

    def _gerar_sincrono(self, mensagens, max_novos_tokens, temperatura) -> Geracao:
        import torch

        inicio = time.perf_counter()
        try:
            prompt = self._tokenizer.apply_chat_template(mensagens, tokenize=False, add_generation_prompt=True)
            entradas = self._tokenizer(prompt, return_tensors="pt").to(self.dispositivo)
            parametros = dict(max_new_tokens=max_novos_tokens, max_time=self.timeout_s,
                              pad_token_id=self._tokenizer.eos_token_id)
            if temperatura > 0:
                parametros.update(do_sample=True, temperature=temperatura, top_p=0.9)
            else:
                parametros.update(do_sample=False, temperature=None, top_p=None, top_k=None)
            with torch.inference_mode():
                saida = self._modelo.generate(**entradas, **parametros)
        except torch.cuda.OutOfMemoryError as erro:
            torch.cuda.empty_cache()
            raise FalhaGeracao("Memória da GPU insuficiente para este texto. Envie um texto menor.") from erro
        except Exception as erro:  # noqa: BLE001
            raise FalhaGeracao(f"{type(erro).__name__}: {erro}") from erro

        duracao = time.perf_counter() - inicio
        n_prompt = entradas["input_ids"].shape[1]
        novos = saida[0][n_prompt:]
        if duracao >= self.timeout_s:
            raise TempoEsgotado(f"A geração passou de {self.timeout_s:.0f} s.")
        return Geracao(
            texto=self._tokenizer.decode(novos, skip_special_tokens=True).strip(),
            tokens_prompt=int(n_prompt),
            tokens_gerados=int(len(novos)),
            tempo_segundos=round(duracao, 2),
            truncado=len(novos) >= max_novos_tokens,
        )

    def mensagem_indisponivel(self) -> str:
        if self.estado == EstadoModelo.CARREGANDO:
            return (f"O modelo {self.nome_modelo} ainda está carregando. "
                    "Na primeira execução os pesos são baixados; aguarde e tente de novo.")
        if self.estado == EstadoModelo.ERRO:
            return f"O modelo {self.nome_modelo} falhou ao carregar: {self.erro_carregamento}"
        return (f"O modelo {self.nome_modelo} não foi carregado. Use POST /llm/carregar "
                "ou inicie a API com PETVERDE_LLM_CARREGAR=1.")


if __name__ == "__main__":
    import sys

    servico = ServicoLLM()
    print(f"Carregando {servico.nome_modelo}...")
    servico.carregar()
    print(servico.status())
    if servico.pronto:
        texto = " ".join(sys.argv[1:]) or "Explique em duas frases o que é consumo consciente no mercado pet."
        r = servico.gerar([{"role": "user", "content": texto}], max_novos_tokens=200)
        print(f"\n{r.texto}\n\n[{r.tokens_prompt} tokens de entrada, {r.tokens_gerados} gerados, {r.tempo_segundos}s]")
