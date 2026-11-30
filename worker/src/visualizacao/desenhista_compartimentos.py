"""
Função:
    Desenha na imagem os retângulos dos compartimentos da caixa e a quantidade de
    pinos encontrada dentro de cada um, colorindo por situação.

Uso:
    Instancie DesenhistaCompartimentos e chame desenhar(imagem_original, resultado).
"""

import cv2
import numpy

from configuracao import ConfiguracaoCompartimentos
from contratos import DesenhistaDeEtapa
from modelos import ResultadoInspecao


class DesenhistaCompartimentos(DesenhistaDeEtapa):
    def __init__(self, configuracao: ConfiguracaoCompartimentos | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoCompartimentos()
        self._cores_por_situacao = {
            "vazio": self._configuracao.cor_vazio,
            "certo": self._configuracao.cor_certo,
            "pino_a_mais": self._configuracao.cor_pino_a_mais,
        }

    @property
    def chave_imagem(self) -> str:
        return "boxes"

    def desenhar(self, imagem_original: numpy.ndarray, resultado: ResultadoInspecao) -> numpy.ndarray:
        imagem_anotada = imagem_original.copy()
        for compartimento in resultado.compartimentos:
            cor = self._cores_por_situacao[compartimento.situacao]
            canto_superior_esquerdo = (compartimento.posicao_x + 4, compartimento.posicao_y + 4)
            canto_inferior_direito = (
                compartimento.posicao_x + compartimento.largura - 4,
                compartimento.posicao_y + compartimento.altura - 4,
            )
            cv2.rectangle(imagem_anotada, canto_superior_esquerdo, canto_inferior_direito, cor, 2)

            posicao_texto = (
                compartimento.posicao_x + compartimento.largura // 2 - 10,
                compartimento.posicao_y + compartimento.altura // 2,
            )
            cv2.putText(
                imagem_anotada,
                str(compartimento.quantidade_pinos),
                posicao_texto,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                cor,
                2,
            )
        return imagem_anotada
