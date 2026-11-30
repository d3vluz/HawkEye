"""
Função:
    Converte o ResultadoInspecao para o formato de dicionário JSON com chaves em inglês
    esperado pela API NestJS e pelo frontend.

Avisos:
    - O código interno do worker usa nomes em português, mas as chaves do dicionário
      devolvido aqui devem permanecer em inglês pois fazem parte do contrato entre serviços.
"""

from contratos import FormatadorDeResultado
from modelos import Compartimento, Haste, Pino, ResultadoInspecao, TrechoAusente


class FormatadorResumoApi(FormatadorDeResultado):
    SITUACAO_EM_INGLES = {
        "vazio": "empty",
        "certo": "single",
        "pino_a_mais": "multiple",
    }

    def formatar(self, resultado: ResultadoInspecao) -> dict:
        contagem_pinos = self._contar_classificacao_pinos(resultado.pinos)
        contagem_compartimentos = self._contar_compartimentos(resultado.compartimentos)
        hastes_rejeitadas = self._contar_hastes_rejeitadas(resultado.hastes)
        total_hastes = len(resultado.hastes)

        return {
            "areas_count": len(resultado.grade.compartimentos),
            "grid_rows": resultado.grade.linhas,
            "grid_cols": resultado.grade.colunas,
            "missing_dividers": self._formatar_divisorias_ausentes(resultado.grade.trechos_ausentes),
            "pins_count": len(resultado.pinos),
            "pin_classification": {
                "total_pins": len(resultado.pinos),
                "details": contagem_pinos,
            },
            "boxes_info": {
                "total_boxes": len(resultado.compartimentos),
                "empty_boxes": contagem_compartimentos["vazio"],
                "single_pin_boxes": contagem_compartimentos["certo"],
                "multiple_pins_boxes": contagem_compartimentos["pino_a_mais"],
                "boxes": self._formatar_lista_compartimentos(resultado.compartimentos),
            },
            "shaft_classification": {
                "total_shafts": total_hastes,
                "approved_shafts": total_hastes - hastes_rejeitadas,
                "rejected_shafts": hastes_rejeitadas,
            },
        }

    def _formatar_divisorias_ausentes(self, trechos_ausentes: list[TrechoAusente]) -> list[dict]:
        itens_formatados = []
        for trecho in trechos_ausentes:
            itens_formatados.append({
                "orientation": trecho.orientacao,
                "row": trecho.linha,
                "col": trecho.coluna,
                "coverage": trecho.cobertura,
            })
        return itens_formatados

    def _contar_classificacao_pinos(self, pinos: list[Pino]) -> dict[str, int]:
        pinos_corretos = 0
        pinos_cor_errada = 0
        pinos_danificados = 0
        pinos_defeito_duplo = 0

        for pino in pinos:
            if pino.cor_errada and pino.danificado:
                pinos_defeito_duplo += 1
            elif pino.cor_errada:
                pinos_cor_errada += 1
            elif pino.danificado:
                pinos_danificados += 1
            else:
                pinos_corretos += 1

        return {
            "pins_ok": pinos_corretos,
            "pins_wrong_color": pinos_cor_errada,
            "pins_damaged_yellow": pinos_danificados,
            "pins_double_defect": pinos_defeito_duplo,
        }

    def _contar_compartimentos(self, compartimentos: list[Compartimento]) -> dict[str, int]:
        contagem = {"vazio": 0, "certo": 0, "pino_a_mais": 0}
        for compartimento in compartimentos:
            if compartimento.situacao in contagem:
                contagem[compartimento.situacao] += 1
        return contagem

    def _formatar_lista_compartimentos(self, compartimentos: list[Compartimento]) -> list[dict]:
        itens_formatados = []
        for compartimento in compartimentos:
            situacao_traduzida = self.SITUACAO_EM_INGLES[compartimento.situacao]
            itens_formatados.append({
                "x": compartimento.posicao_x,
                "y": compartimento.posicao_y,
                "width": compartimento.largura,
                "height": compartimento.altura,
                "pins_count": compartimento.quantidade_pinos,
                "status": situacao_traduzida,
            })
        return itens_formatados

    def _contar_hastes_rejeitadas(self, hastes: list[Haste]) -> int:
        quantidade_rejeitada = 0
        for haste in hastes:
            if haste.defeito is not None:
                quantidade_rejeitada += 1
        return quantidade_rejeitada
