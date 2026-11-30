"""
Função:
    Define os modelos de dados do domínio da inspeção de qualidade
    (grade, pinos, compartimentos, hastes e resultado consolidado).

Avisos:
    - Este módulo contém apenas estruturas de dados puras (sem regras de OpenCV,
      sem acesso a rede e sem formatação de JSON da API), respeitando o princípio
      da Responsabilidade Única (SRP).
"""

from dataclasses import dataclass, field

import numpy


@dataclass
class TrechoAusente:
    orientacao: str
    linha: int
    coluna: int
    ponto_inicio: tuple[int, int]
    ponto_fim: tuple[int, int]
    cobertura: float


@dataclass
class Grade:
    posicoes_x: list[int] = field(default_factory=list)
    posicoes_y: list[int] = field(default_factory=list)
    trechos_ausentes: list[TrechoAusente] = field(default_factory=list)
    compartimentos: list[list[tuple[int, int]]] = field(default_factory=list)

    @property
    def linhas(self) -> int:
        return max(len(self.posicoes_y) - 1, 0)

    @property
    def colunas(self) -> int:
        return max(len(self.posicoes_x) - 1, 0)

    def celula_do_ponto(self, ponto: numpy.ndarray) -> tuple[int, int] | None:
        coluna = int(numpy.searchsorted(self.posicoes_x, ponto[0])) - 1
        linha = int(numpy.searchsorted(self.posicoes_y, ponto[1])) - 1
        dentro_das_linhas = 0 <= linha < self.linhas
        dentro_das_colunas = 0 <= coluna < self.colunas
        if dentro_das_linhas and dentro_das_colunas:
            return linha, coluna
        return None


@dataclass
class Pino:
    contorno: numpy.ndarray
    area: float
    comprimento: float
    centro: numpy.ndarray
    eixo: numpy.ndarray
    extensao: tuple[float, float]
    pixels_vermelhos: int
    fracao_outra_cor: float
    agrupado: bool = False
    cor_errada: bool = False
    danificado: bool = False


@dataclass
class MedidasTipicas:
    area: float
    comprimento: float


@dataclass
class Compartimento:
    posicao_x: int
    posicao_y: int
    largura: int
    altura: int
    quantidade_pinos: int
    situacao: str


@dataclass
class Haste:
    comprimento: float
    defeito: str | None
    inicio: numpy.ndarray | None
    direcao: numpy.ndarray | None


def _criar_medidas_tipicas_vazias() -> MedidasTipicas:
    return MedidasTipicas(area=0.0, comprimento=0.0)


@dataclass
class ContextoInspecao:
    imagem: numpy.ndarray
    grade: Grade = field(default_factory=Grade)
    pinos: list[Pino] = field(default_factory=list)
    medidas_tipicas: MedidasTipicas = field(default_factory=_criar_medidas_tipicas_vazias)
    compartimentos: list[Compartimento] = field(default_factory=list)
    hastes: list[Haste] = field(default_factory=list)


@dataclass
class ResultadoInspecao:
    grade: Grade
    pinos: list[Pino]
    medidas_tipicas: MedidasTipicas
    compartimentos: list[Compartimento]
    hastes: list[Haste]
