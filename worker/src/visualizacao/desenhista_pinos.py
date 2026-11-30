"""
Função:
    Desenha na imagem o contorno de cada pino detectado, usando cores diferentes
    conforme a quantidade de defeitos.

Uso:
    Instancie DesenhistaPinos e chame desenhar(imagem_original, resultado).
"""

import cv2
import numpy

from configuracao import ConfiguracaoPinos
from contratos import DesenhistaDeEtapa
from modelos import Pino, ResultadoInspecao


class DesenhistaPinos(DesenhistaDeEtapa):
    def __init__(self, configuracao: ConfiguracaoPinos | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoPinos()

    @property
    def chave_imagem(self) -> str:
        return "pins"

    def desenhar(self, imagem_original: numpy.ndarray, resultado: ResultadoInspecao) -> numpy.ndarray:
        imagem_anotada = imagem_original.copy()
        for pino in resultado.pinos:
            cor_contorno = self._escolher_cor_do_pino(pino)
            cv2.drawContours(imagem_anotada, [pino.contorno], -1, cor_contorno, 3)
        return imagem_anotada

    def _escolher_cor_do_pino(self, pino: Pino) -> tuple[int, int, int]:
        quantidade_defeitos = int(pino.cor_errada) + int(pino.danificado)
        if quantidade_defeitos == 0:
            return self._configuracao.cor_conforme
        if quantidade_defeitos == 1:
            return self._configuracao.cor_um_defeito
        return self._configuracao.cor_dois_defeitos
