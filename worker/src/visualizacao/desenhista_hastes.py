"""
Função:
    Desenha na imagem a linha da haste detectada para cada pino e marca
    um círculo vermelho ao redor dos pinos com haste defeituosa.

Uso:
    Instancie DesenhistaHastes e chame desenhar(imagem_original, resultado).
"""

import cv2
import numpy

from configuracao import ConfiguracaoHastes
from contratos import DesenhistaDeEtapa
from modelos import ResultadoInspecao


class DesenhistaHastes(DesenhistaDeEtapa):
    def __init__(self, configuracao: ConfiguracaoHastes | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoHastes()

    @property
    def chave_imagem(self) -> str:
        return "shafts"

    def desenhar(self, imagem_original: numpy.ndarray, resultado: ResultadoInspecao) -> numpy.ndarray:
        imagem_anotada = imagem_original.copy()
        raio_alerta = int(resultado.medidas_tipicas.comprimento * 0.6)

        for pino, haste in zip(resultado.pinos, resultado.hastes):
            cor = self._configuracao.cor_defeito if haste.defeito else self._configuracao.cor_integra
            if haste.inicio is not None and haste.direcao is not None:
                ponto_final = haste.inicio + haste.direcao * haste.comprimento
                inicio_inteiro = tuple(numpy.rint(haste.inicio).astype(int))
                fim_inteiro = tuple(numpy.rint(ponto_final).astype(int))
                cv2.line(imagem_anotada, inicio_inteiro, fim_inteiro, cor, 3)

            if haste.defeito is not None:
                centro_arredondado = numpy.rint(pino.centro).astype(int)
                centro_pino = (int(centro_arredondado[0]), int(centro_arredondado[1]))
                cv2.circle(imagem_anotada, centro_pino, raio_alerta, self._configuracao.cor_defeito, 3)

        return imagem_anotada
