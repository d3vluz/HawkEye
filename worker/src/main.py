"""
Função:
    Servidor HTTP FastAPI do worker de visão computacional.
    Expõe as rotas POST /process e GET /health e faz a montagem das dependências
    para injetar no caso de uso ProcessadorDeLote.

Uso:
    uvicorn main:app --host 0.0.0.0 --port 8000

Avisos:
    - As classes ImagemRequisicao e PedidoProcessamento mantêm os campos em inglês
      por fazerem parte do contrato HTTP com a API NestJS.
    - O uso de Depends() do FastAPI aplica Injeção de Dependência nas rotas HTTP,
      facilitando substituir componentes em testes de integração.
"""

from functools import lru_cache

from fastapi import Depends, FastAPI
from pydantic import BaseModel

from analise import criar_gerador_imagens_padrao, criar_pipeline_padrao
from armazenamento import ArmazenamentoMinio
from codificacao_imagem import CodificadorOpenCV
from configuracao import ConfiguracaoArmazenamento
from formatacao_api import FormatadorResumoApi
from processamento_lote import ImagemRecebida, ProcessadorDeLote

aplicacao = FastAPI(title="HawkEye Worker")
app = aplicacao


class ImagemRequisicao(BaseModel):
    filename: str
    storage_path: str
    sha256: str
    timestamp: str


class PedidoProcessamento(BaseModel):
    images: list[ImagemRequisicao]


@lru_cache(maxsize=1)
def criar_processador_de_lote() -> ProcessadorDeLote:
    configuracao_armazenamento = ConfiguracaoArmazenamento.a_partir_do_ambiente()
    armazenamento_minio = ArmazenamentoMinio(configuracao_armazenamento)
    codificador_imagem = CodificadorOpenCV()
    pipeline_inspecao = criar_pipeline_padrao()
    gerador_imagens = criar_gerador_imagens_padrao()
    formatador_resultado = FormatadorResumoApi()

    return ProcessadorDeLote(
        leitor_arquivos=armazenamento_minio,
        escritor_arquivos=armazenamento_minio,
        resolvedor_url=armazenamento_minio,
        codificador_imagem=codificador_imagem,
        pipeline_inspecao=pipeline_inspecao,
        gerador_imagens=gerador_imagens,
        formatador_resultado=formatador_resultado,
    )


@aplicacao.post("/process")
def processar_imagens(
    pedido: PedidoProcessamento,
    processador: ProcessadorDeLote = Depends(criar_processador_de_lote),
) -> dict:
    imagens_recebidas: list[ImagemRecebida] = []
    for item in pedido.images:
        imagens_recebidas.append(
            ImagemRecebida(
                nome_arquivo=item.filename,
                caminho_armazenamento=item.storage_path,
                sha256=item.sha256,
                carimbo_tempo=item.timestamp,
            )
        )
    return processador.processar_lote(imagens_recebidas)


@aplicacao.get("/health")
def verificar_saude() -> dict[str, str]:
    return {"status": "ok"}
