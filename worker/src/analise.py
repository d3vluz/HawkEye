"""
Função:
    Orquestra o pipeline de inspeção e a geração de imagens anotadas usando apenas
    os contratos abstratos de etapas e desenhistas.

Uso:
    Utilize criar_pipeline_padrao() para rodar a inspeção matemática e
    criar_gerador_imagens_padrao() quando também precisar gerar as imagens marcadas.

Avisos:
    - Princípio Aberto/Fechado (OCP): novas etapas ou desenhistas podem ser adicionados
      passando uma lista nova no construtor de PipelineDeInspecao ou GeradorDeImagensAnotadas,
      sem alterar o código destas classes.
    - Princípio da Segregação de Interfaces (ISP): quem precisa apenas dos defeitos
      (como scripts de avaliação) executa somente o pipeline, sem gastar tempo gerando imagens.
"""

import numpy

from configuracao import (
    ConfiguracaoCompartimentos,
    ConfiguracaoGrade,
    ConfiguracaoHastes,
    ConfiguracaoPinos,
)
from contratos import DesenhistaDeEtapa, EtapaDeInspecao
from etapas.compartimentos import EtapaContarCompartimentos
from etapas.grade import EtapaDetectarGrade
from etapas.hastes import EtapaMedirHastes
from etapas.pinos import EtapaDetectarPinos
from modelos import ContextoInspecao, ResultadoInspecao
from visualizacao.desenhista_compartimentos import DesenhistaCompartimentos
from visualizacao.desenhista_grade import DesenhistaGrade
from visualizacao.desenhista_hastes import DesenhistaHastes
from visualizacao.desenhista_pinos import DesenhistaPinos


class PipelineDeInspecao:
    def __init__(self, etapas: list[EtapaDeInspecao]) -> None:
        self._etapas = etapas

    def inspecionar(self, imagem: numpy.ndarray) -> ResultadoInspecao:
        contexto = ContextoInspecao(imagem=imagem)
        for etapa in self._etapas:
            etapa.executar(contexto)

        return ResultadoInspecao(
            grade=contexto.grade,
            pinos=contexto.pinos,
            medidas_tipicas=contexto.medidas_tipicas,
            compartimentos=contexto.compartimentos,
            hastes=contexto.hastes,
        )


class GeradorDeImagensAnotadas:
    def __init__(self, desenhistas: list[DesenhistaDeEtapa]) -> None:
        self._desenhistas = desenhistas

    def gerar(
        self,
        imagem_original: numpy.ndarray,
        resultado: ResultadoInspecao,
    ) -> dict[str, numpy.ndarray]:
        imagens_geradas: dict[str, numpy.ndarray] = {}
        for desenhista in self._desenhistas:
            imagens_geradas[desenhista.chave_imagem] = desenhista.desenhar(
                imagem_original,
                resultado,
            )
        return imagens_geradas


def criar_pipeline_padrao() -> PipelineDeInspecao:
    etapas: list[EtapaDeInspecao] = [
        EtapaDetectarGrade(ConfiguracaoGrade()),
        EtapaDetectarPinos(ConfiguracaoPinos()),
        EtapaContarCompartimentos(),
        EtapaMedirHastes(ConfiguracaoHastes()),
    ]
    return PipelineDeInspecao(etapas)


def criar_gerador_imagens_padrao() -> GeradorDeImagensAnotadas:
    desenhistas: list[DesenhistaDeEtapa] = [
        DesenhistaGrade(ConfiguracaoGrade()),
        DesenhistaPinos(ConfiguracaoPinos()),
        DesenhistaCompartimentos(ConfiguracaoCompartimentos()),
        DesenhistaHastes(ConfiguracaoHastes()),
    ]
    return GeradorDeImagensAnotadas(desenhistas)
