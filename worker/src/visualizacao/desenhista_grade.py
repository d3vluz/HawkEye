"""
Função:
    Desenha na imagem as linhas da grade detectada e destaca os trechos de
    divisória que estão ausentes.

Uso:
    Instancie DesenhistaGrade e chame desenhar(imagem_original, resultado).
"""

import cv2
import numpy

from configuracao import ConfiguracaoGrade
from contratos import DesenhistaDeEtapa
from modelos import ResultadoInspecao


class DesenhistaGrade(DesenhistaDeEtapa):
    def __init__(self, configuracao: ConfiguracaoGrade | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoGrade()

    @property
    def chave_imagem(self) -> str:
        return "areas"

    def desenhar(self, imagem_original: numpy.ndarray, resultado: ResultadoInspecao) -> numpy.ndarray:
        imagem_anotada = imagem_original.copy()
        altura_imagem, largura_imagem = imagem_anotada.shape[:2]

        for posicao_x in resultado.grade.posicoes_x:
            cv2.line(
                imagem_anotada,
                (posicao_x, 0),
                (posicao_x, altura_imagem),
                self._configuracao.cor_vertical,
                2,
            )

        for posicao_y in resultado.grade.posicoes_y:
            cv2.line(
                imagem_anotada,
                (0, posicao_y),
                (largura_imagem, posicao_y),
                self._configuracao.cor_horizontal,
                2,
            )

        for trecho in resultado.grade.trechos_ausentes:
            cv2.line(
                imagem_anotada,
                trecho.ponto_inicio,
                trecho.ponto_fim,
                self._configuracao.cor_trecho_ausente,
                8,
            )

        return imagem_anotada
