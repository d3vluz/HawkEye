"""
Função:
    Implementa a conversão entre bytes de arquivo e matrizes de imagem do OpenCV.

Avisos:
    - Esta responsabilidade fica isolada do armazenamento para respeitar o princípio
      da Responsabilidade Única (SRP): quem salva ou baixa arquivos não precisa saber
      como funciona a decodificação de imagens.
"""

import cv2
import numpy

from contratos import CodificadorDeImagem


class CodificadorOpenCV(CodificadorDeImagem):
    def decodificar(self, dados_brutos: bytes, referencia: str) -> numpy.ndarray:
        vetor_bytes = numpy.frombuffer(dados_brutos, numpy.uint8)
        imagem = cv2.imdecode(vetor_bytes, cv2.IMREAD_COLOR)
        if imagem is None:
            raise ValueError(f"Não foi possível decodificar a imagem: {referencia}")
        return imagem

    def codificar_png(self, imagem: numpy.ndarray) -> bytes:
        sucesso, buffer_png = cv2.imencode(".png", imagem)
        if not sucesso:
            raise ValueError("Não foi possível converter a imagem para PNG.")
        return buffer_png.tobytes()
