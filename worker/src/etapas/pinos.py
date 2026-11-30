"""
Função:
    Etapa 2 da inspeção: detecta os pinos na imagem, separa pinos que estão
    encostados uns nos outros e classifica cada pino por cor errada e corpo danificado.

Uso:
    Instancie EtapaDetectarPinos (opcionalmente passando ConfiguracaoPinos) e chame
    executar(contexto) para preencher contexto.pinos e contexto.medidas_tipicas.

Avisos:
    - Qualquer objeto suficientemente saturado sobre o fundo escuro é candidato a pino,
      independentemente da cor (o pino verde-escuro, por exemplo, se destaca pela saturação).
    - Reflexos amarelados na parede transparente têm cerca de 10% da área de um pino e
      são descartados pelo limite de área relativa mínima.
    - Quando há poucos pinos isolados na imagem, usam-se as medidas de referência do dataset
      para evitar distorção da mediana.
    - A folga do recorte de cada pino é maior que o raio dos filtros morfológicos para que
      o resultado no recorte seja idêntico ao da imagem inteira.
"""

import cv2
import numpy

from configuracao import ConfiguracaoPinos
from contratos import EtapaDeInspecao
from modelos import ContextoInspecao, MedidasTipicas, Pino


class EtapaDetectarPinos(EtapaDeInspecao):
    def __init__(self, configuracao: ConfiguracaoPinos | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoPinos()

    @property
    def nome(self) -> str:
        return "pinos"

    def executar(self, contexto: ContextoInspecao) -> None:
        pinos = self.detectar(contexto.imagem)
        contexto.pinos = pinos
        contexto.medidas_tipicas = self.calcular_medidas_tipicas(pinos)

    def calcular_medidas_tipicas(self, pinos: list[Pino]) -> MedidasTipicas:
        pinos_isolados = []
        for pino in pinos:
            if not pino.agrupado:
                pinos_isolados.append(pino)

        if len(pinos_isolados) < self._configuracao.pinos_minimos_para_mediana:
            return MedidasTipicas(
                area=self._configuracao.area_referencia,
                comprimento=self._configuracao.comprimento_referencia,
            )

        areas_isoladas = []
        comprimentos_isolados = []
        for pino in pinos_isolados:
            areas_isoladas.append(pino.area)
            comprimentos_isolados.append(pino.comprimento)

        return MedidasTipicas(
            area=float(numpy.median(areas_isoladas)),
            comprimento=float(numpy.median(comprimentos_isolados)),
        )

    def detectar(self, imagem: numpy.ndarray) -> list[Pino]:
        imagem_hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV)
        mascara_colorida, mascara_vermelha, mascara_amarela = self._mascaras_de_cor(imagem_hsv)

        resultado_componentes = cv2.connectedComponentsWithStats(mascara_colorida)
        total_componentes = resultado_componentes[0]
        matriz_rotulos = resultado_componentes[1]
        estatisticas = resultado_componentes[2]

        area_tipica = self._estimar_area_tipica(estatisticas)
        altura_imagem, largura_imagem = matriz_rotulos.shape
        folga = self._configuracao.folga_do_recorte

        pinos_detectados: list[Pino] = []
        for indice_componente in range(1, total_componentes):
            x_componente, y_componente, largura, altura, area = estatisticas[indice_componente]
            if area < area_tipica * self._configuracao.area_relativa_minima:
                continue

            x_inicial = max(int(x_componente) - folga, 0)
            y_inicial = max(int(y_componente) - folga, 0)
            x_final = min(int(x_componente) + int(largura) + folga, largura_imagem)
            y_final = min(int(y_componente) + int(altura) + folga, altura_imagem)

            fatia_vertical = slice(y_inicial, y_final)
            fatia_horizontal = slice(x_inicial, x_final)
            mascara_objeto = (matriz_rotulos[fatia_vertical, fatia_horizontal] == indice_componente).astype(numpy.uint8) * 255
            origem_recorte = (x_inicial, y_inicial)
            recorte_vermelho = mascara_vermelha[fatia_vertical, fatia_horizontal]
            recorte_amarelo = mascara_amarela[fatia_vertical, fatia_horizontal]

            quantidade_estimada = int(round(area / area_tipica))
            possui_pinos_juntos = (
                area >= area_tipica * self._configuracao.area_relativa_pinos_juntos
                and quantidade_estimada >= 2
            )

            if possui_pinos_juntos:
                partes_separadas = self._separar_pinos_juntos(mascara_objeto, quantidade_estimada)
                for mascara_parte in partes_separadas:
                    pino = self._criar_pino(mascara_parte, origem_recorte, recorte_vermelho, recorte_amarelo)
                    if pino is not None:
                        pino.agrupado = True
                        pinos_detectados.append(pino)
            else:
                pino = self._criar_pino(mascara_objeto, origem_recorte, recorte_vermelho, recorte_amarelo)
                if pino is not None:
                    pinos_detectados.append(pino)

        self._classificar_defeitos_dos_pinos(pinos_detectados)
        return pinos_detectados

    def _estimar_area_tipica(self, estatisticas: numpy.ndarray) -> float:
        areas_componentes = estatisticas[1:, cv2.CC_STAT_AREA].astype(float)
        limite_minimo = self._configuracao.area_referencia * self._configuracao.area_relativa_minima
        areas_grandes = areas_componentes[areas_componentes > limite_minimo]
        if len(areas_grandes) >= self._configuracao.pinos_minimos_para_mediana:
            return float(numpy.median(areas_grandes))
        return self._configuracao.area_referencia

    def _classificar_defeitos_dos_pinos(self, pinos: list[Pino]) -> None:
        medidas = self.calcular_medidas_tipicas(pinos)
        for pino in pinos:
            tem_mancha_vermelha = pino.pixels_vermelhos >= self._configuracao.pixels_vermelhos_minimos
            tem_outra_cor = pino.fracao_outra_cor >= self._configuracao.fracao_outra_cor_maxima
            pino.cor_errada = tem_mancha_vermelha or tem_outra_cor

            if not pino.agrupado:
                area_abaixo_do_esperado = pino.area < medidas.area * self._configuracao.area_relativa_dano
                comprimento_abaixo_do_esperado = (
                    pino.comprimento < medidas.comprimento * self._configuracao.comprimento_relativo_dano
                )
                pino.danificado = area_abaixo_do_esperado or comprimento_abaixo_do_esperado

    def _mascaras_de_cor(self, imagem_hsv: numpy.ndarray) -> tuple[numpy.ndarray, numpy.ndarray, numpy.ndarray]:
        canal_matiz, canal_saturacao, canal_brilho = cv2.split(imagem_hsv)

        mascara_colorida = (
            (canal_saturacao >= self._configuracao.saturacao_minima)
            & (canal_brilho >= self._configuracao.brilho_minimo)
        ).astype(numpy.uint8) * 255
        mascara_colorida = cv2.morphologyEx(
            mascara_colorida,
            cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)),
        )
        mascara_colorida = cv2.morphologyEx(
            mascara_colorida,
            cv2.MORPH_CLOSE,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)),
        )

        matiz_vermelho = (
            (canal_matiz <= self._configuracao.matiz_vermelho_baixo_maximo)
            | (canal_matiz >= self._configuracao.matiz_vermelho_alto_minimo)
        )
        mascara_vermelha = (
            matiz_vermelho
            & (canal_saturacao >= self._configuracao.saturacao_vermelho_minima)
            & (canal_brilho >= self._configuracao.brilho_vermelho_minimo)
        ).astype(numpy.uint8)
        mascara_vermelha = cv2.morphologyEx(mascara_vermelha, cv2.MORPH_OPEN, numpy.ones((3, 3), numpy.uint8))

        mascara_amarela = (
            (canal_matiz >= self._configuracao.matiz_amarelo_minimo)
            & (canal_matiz <= self._configuracao.matiz_amarelo_maximo)
        )
        return mascara_colorida, mascara_vermelha, mascara_amarela

    def _criar_pino(
        self,
        mascara: numpy.ndarray,
        origem: tuple[int, int],
        mascara_vermelha: numpy.ndarray,
        mascara_amarela: numpy.ndarray,
    ) -> Pino | None:
        tamanho_kernel = self._configuracao.tamanho_kernel_contorno
        kernel_corpo = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tamanho_kernel, tamanho_kernel))
        mascara_corpo = cv2.morphologyEx(mascara, cv2.MORPH_OPEN, kernel_corpo)
        if cv2.countNonZero(mascara_corpo) < cv2.countNonZero(mascara) * 0.5:
            mascara_corpo = mascara

        contornos = cv2.findContours(mascara_corpo, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE, offset=origem)[0]
        if not contornos:
            return None

        contorno_principal = max(contornos, key=cv2.contourArea)
        coordenadas_y, coordenadas_x = numpy.nonzero(mascara_corpo)
        pontos_corpo = numpy.column_stack([coordenadas_x + origem[0], coordenadas_y + origem[1]]).astype(numpy.float64)
        centro = pontos_corpo.mean(axis=0)

        matriz_direcoes = numpy.linalg.svd(pontos_corpo - centro, full_matrices=False)[2]
        eixo_principal = matriz_direcoes[0]
        projecoes = (pontos_corpo - centro) @ eixo_principal

        retangulo_minimo = cv2.minAreaRect(contorno_principal)
        largura_retangulo, altura_retangulo = retangulo_minimo[1]

        pixels_internos = mascara > 0
        mascara_dilatada = cv2.dilate(mascara, numpy.ones((5, 5), numpy.uint8)) > 0
        pixels_vermelhos = int(mascara_vermelha[mascara_dilatada].sum())
        pixels_outra_cor = ~mascara_amarela[pixels_internos] & (mascara_vermelha[pixels_internos] == 0)
        fracao_outra_cor = float(pixels_outra_cor.mean()) if pixels_internos.any() else 0.0

        return Pino(
            contorno=contorno_principal,
            area=float(pixels_internos.sum()),
            comprimento=float(max(largura_retangulo, altura_retangulo)),
            centro=centro,
            eixo=eixo_principal,
            extensao=(float(projecoes.min()), float(projecoes.max())),
            pixels_vermelhos=pixels_vermelhos,
            fracao_outra_cor=fracao_outra_cor,
        )

    def _separar_pinos_juntos(self, mascara: numpy.ndarray, quantidade: int) -> list[numpy.ndarray]:
        coordenadas_y, coordenadas_x = numpy.nonzero(mascara)
        pontos = numpy.column_stack([coordenadas_x, coordenadas_y]).astype(numpy.float32)
        criterio_parada = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
        grupos = cv2.kmeans(pontos, quantidade, None, criterio_parada, 3, cv2.KMEANS_PP_CENTERS)[1]

        partes_separadas = []
        rotulos_planos = grupos.ravel()
        for indice_grupo in range(quantidade):
            mascara_parte = numpy.zeros_like(mascara)
            indices_escolhidos = rotulos_planos == indice_grupo
            mascara_parte[coordenadas_y[indices_escolhidos], coordenadas_x[indices_escolhidos]] = 255
            partes_separadas.append(mascara_parte)
        return partes_separadas
