"""
Função:
    Executa o fluxo completo de processamento de um lote de imagens: baixa cada imagem,
    executa o pipeline de inspeção, gera as imagens anotadas, envia ao armazenamento e
    monta o resultado final no formato esperado pela API.

Uso:
    Instancie ProcessadorDeLote passando as implementações dos contratos abstratos
    e chame processar_lote(imagens_entrada).

Avisos:
    - Princípio da Inversão de Dependência (DIP): esta classe depende exclusivamente
      das interfaces definidas em contratos.py, permitindo trocar MinIO ou OpenCV em
      testes automatizados sem alterar nenhuma regra de fluxo.
"""

from dataclasses import dataclass

from analise import GeradorDeImagensAnotadas, PipelineDeInspecao
from contratos import (
    CodificadorDeImagem,
    EscritorDeBytes,
    FormatadorDeResultado,
    LeitorDeBytes,
    ResolvedorDeUrlPublica,
)


@dataclass(frozen=True)
class ImagemRecebida:
    nome_arquivo: str
    caminho_armazenamento: str
    sha256: str
    carimbo_tempo: str


class ProcessadorDeLote:
    def __init__(
        self,
        leitor_arquivos: LeitorDeBytes,
        escritor_arquivos: EscritorDeBytes,
        resolvedor_url: ResolvedorDeUrlPublica,
        codificador_imagem: CodificadorDeImagem,
        pipeline_inspecao: PipelineDeInspecao,
        gerador_imagens: GeradorDeImagensAnotadas,
        formatador_resultado: FormatadorDeResultado,
    ) -> None:
        self._leitor_arquivos = leitor_arquivos
        self._escritor_arquivos = escritor_arquivos
        self._resolvedor_url = resolvedor_url
        self._codificador_imagem = codificador_imagem
        self._pipeline_inspecao = pipeline_inspecao
        self._gerador_imagens = gerador_imagens
        self._formatador_resultado = formatador_resultado

    def processar_lote(self, imagens_recebidas: list[ImagemRecebida]) -> dict:
        resultados: list[dict] = []
        for item in imagens_recebidas:
            resultado_item = self._processar_uma_imagem(item)
            resultados.append(resultado_item)

        return {
            "success": True,
            "processed_count": len(resultados),
            "results": resultados,
        }

    def _processar_uma_imagem(self, item: ImagemRecebida) -> dict:
        bytes_originais = self._leitor_arquivos.baixar_bytes(item.caminho_armazenamento)
        imagem_original = self._codificador_imagem.decodificar(
            bytes_originais,
            item.caminho_armazenamento,
        )

        resultado_inspecao = self._pipeline_inspecao.inspecionar(imagem_original)
        imagens_anotadas = self._gerador_imagens.gerar(imagem_original, resultado_inspecao)

        urls_imagens_anotadas: dict[str, str] = {}
        for chave_etapa, imagem_anotada in imagens_anotadas.items():
            caminho_destino = f"{item.carimbo_tempo}/{item.sha256}/processed_{chave_etapa}.png"
            bytes_png = self._codificador_imagem.codificar_png(imagem_anotada)
            self._escritor_arquivos.enviar_bytes(caminho_destino, bytes_png, "image/png")
            urls_imagens_anotadas[f"{chave_etapa}_url"] = self._resolvedor_url.obter_url_publica(caminho_destino)

        resumo_formatado = self._formatador_resultado.formatar(resultado_inspecao)
        url_original = self._resolvedor_url.obter_url_publica(item.caminho_armazenamento)

        resposta_imagem = {
            "filename": item.nome_arquivo,
            "sha256": item.sha256,
            "timestamp": item.carimbo_tempo,
            "original_url": url_original,
        }
        resposta_imagem.update(urls_imagens_anotadas)
        resposta_imagem.update(resumo_formatado)
        return resposta_imagem
