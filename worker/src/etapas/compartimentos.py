"""
Função:
    Etapa 3 da inspeção: conta quantos pinos existem dentro de cada compartimento
    da caixa e classifica cada compartimento como vazio, certo ou com pino a mais.

Uso:
    Instancie EtapaContarCompartimentos e chame executar(contexto) após detectar
    a grade e os pinos, preenchendo contexto.compartimentos.

Avisos:
    - Um compartimento sem divisória une várias células vizinhas e comporta um pino
      por célula que o compõe.
    - Esta classe realiza apenas a contagem lógica. O desenho visual fica na camada
      de visualização (DesenhistaCompartimentos).
"""

from contratos import EtapaDeInspecao
from modelos import Compartimento, ContextoInspecao, Grade, Pino


class EtapaContarCompartimentos(EtapaDeInspecao):
    @property
    def nome(self) -> str:
        return "compartimentos"

    def executar(self, contexto: ContextoInspecao) -> None:
        contexto.compartimentos = self.contar(contexto.pinos, contexto.grade)

    def contar(self, pinos: list[Pino], grade: Grade) -> list[Compartimento]:
        pinos_por_celula = self._agrupar_pinos_por_celula(pinos, grade)
        compartimentos: list[Compartimento] = []

        for celulas_compartimento in grade.compartimentos:
            compartimento = self._criar_compartimento(celulas_compartimento, pinos_por_celula, grade)
            compartimentos.append(compartimento)

        return compartimentos

    def _agrupar_pinos_por_celula(
        self,
        pinos: list[Pino],
        grade: Grade,
    ) -> dict[tuple[int, int], int]:
        contagem_por_celula: dict[tuple[int, int], int] = {}
        for pino in pinos:
            celula = grade.celula_do_ponto(pino.centro)
            if celula is not None:
                contagem_por_celula[celula] = contagem_por_celula.get(celula, 0) + 1
        return contagem_por_celula

    def _criar_compartimento(
        self,
        celulas_compartimento: list[tuple[int, int]],
        pinos_por_celula: dict[tuple[int, int], int],
        grade: Grade,
    ) -> Compartimento:
        quantidade_pinos = 0
        indices_linhas = []
        indices_colunas = []

        for linha, coluna in celulas_compartimento:
            quantidade_pinos += pinos_por_celula.get((linha, coluna), 0)
            indices_linhas.append(linha)
            indices_colunas.append(coluna)

        situacao = self._definir_situacao(quantidade_pinos, len(celulas_compartimento))

        x_inicial = grade.posicoes_x[min(indices_colunas)]
        x_final = grade.posicoes_x[max(indices_colunas) + 1]
        y_inicial = grade.posicoes_y[min(indices_linhas)]
        y_final = grade.posicoes_y[max(indices_linhas) + 1]

        return Compartimento(
            posicao_x=int(x_inicial),
            posicao_y=int(y_inicial),
            largura=int(x_final - x_inicial),
            altura=int(y_final - y_inicial),
            quantidade_pinos=quantidade_pinos,
            situacao=situacao,
        )

    def _definir_situacao(self, quantidade_pinos: int, capacidade_esperada: int) -> str:
        if quantidade_pinos == 0:
            return "vazio"
        if quantidade_pinos <= capacidade_esperada:
            return "certo"
        return "pino_a_mais"
