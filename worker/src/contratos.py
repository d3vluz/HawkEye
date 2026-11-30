"""
Função:
    Define as interfaces (contratos abstratos) que conectam as camadas do worker.

Avisos:
    - Segregação de Interfaces (ISP): leitura de arquivos, escrita de arquivos e geração
      de URL pública são contratos separados para que cada serviço dependa apenas do que usa.
    - Segregação de Interfaces (ISP): cálculo de inspeção (EtapaDeInspecao) é separado do
      desenho visual (DesenhistaDeEtapa), permitindo rodar inspeções sem gerar imagens anotadas.
    - Inversão de Dependência (DIP): rotas e casos de uso dependem apenas destas abstrações,
      nunca diretamente de bibliotecas como boto3 ou funções concretas de OpenCV.
"""

from abc import ABC, abstractmethod

import numpy

from modelos import ContextoInspecao, ResultadoInspecao


class LeitorDeBytes(ABC):
    @abstractmethod
    def baixar_bytes(self, caminho: str) -> bytes:
        raise NotImplementedError


class EscritorDeBytes(ABC):
    @abstractmethod
    def enviar_bytes(self, caminho: str, conteudo: bytes, tipo_conteudo: str) -> None:
        raise NotImplementedError


class ResolvedorDeUrlPublica(ABC):
    @abstractmethod
    def obter_url_publica(self, caminho: str) -> str:
        raise NotImplementedError


class CodificadorDeImagem(ABC):
    @abstractmethod
    def decodificar(self, dados_brutos: bytes, referencia: str) -> numpy.ndarray:
        raise NotImplementedError

    @abstractmethod
    def codificar_png(self, imagem: numpy.ndarray) -> bytes:
        raise NotImplementedError


class EtapaDeInspecao(ABC):
    @property
    @abstractmethod
    def nome(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def executar(self, contexto: ContextoInspecao) -> None:
        raise NotImplementedError


class DesenhistaDeEtapa(ABC):
    @property
    @abstractmethod
    def chave_imagem(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def desenhar(self, imagem_original: numpy.ndarray, resultado: ResultadoInspecao) -> numpy.ndarray:
        raise NotImplementedError


class FormatadorDeResultado(ABC):
    @abstractmethod
    def formatar(self, resultado: ResultadoInspecao) -> dict:
        raise NotImplementedError
