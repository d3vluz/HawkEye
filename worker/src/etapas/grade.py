"""
Função:
    Etapa 1 da inspeção: localiza a caixa plástica na imagem, detecta as divisórias
    horizontais e verticais para montar a grade, identifica trechos de divisória ausentes
    e agrupa as células conectadas em compartimentos.

Uso:
    Instancie EtapaDetectarGrade (opcionalmente passando ConfiguracaoGrade) e chame
    executar(contexto) para preencher contexto.grade.

Avisos:
    - Esta classe realiza apenas a detecção matemática da grade. O desenho visual das linhas fica separado na camada de visualização.
    - Uma divisória é reconhecida como uma faixa mais clara do que os dois lados vizinhos
      a uma distância lateral configurada, ignorando regiões saturadas de pinos amarelos.
    - Em caixas íntegras, a cobertura de cada trecho fica acima de 0.4; trechos ausentes
      ficam próximos de 0 (abaixo de cobertura_minima = 0.3).
"""

import cv2
import numpy

from configuracao import ConfiguracaoGrade
from contratos import EtapaDeInspecao
from modelos import ContextoInspecao, Grade, TrechoAusente


class EtapaDetectarGrade(EtapaDeInspecao):
    def __init__(self, configuracao: ConfiguracaoGrade | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoGrade()

    @property
    def nome(self) -> str:
        return "grade"

    def executar(self, contexto: ContextoInspecao) -> None:
        contexto.grade = self.detectar(contexto.imagem)

    def detectar(self, imagem: numpy.ndarray) -> Grade:
        imagem_hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV)
        limites = self._limites_da_caixa(imagem_hsv)
        if limites is None:
            return Grade()

        x_inicial, y_inicial, x_final, y_final = limites
        largura_caixa = x_final - x_inicial
        altura_caixa = y_final - y_inicial

        mascara_verticais, mascara_horizontais = self._mascaras_de_divisoria(imagem, imagem_hsv)
        perfil_horizontal = (mascara_verticais[y_inicial:y_final, :] > 0).sum(axis=0) / altura_caixa
        perfil_vertical = (mascara_horizontais[:, x_inicial:x_final] > 0).sum(axis=1) / largura_caixa

        divisorias_internas_x = self._filtrar_divisorias_internas(
            perfil=perfil_horizontal,
            distancia_minima=largura_caixa // 9,
            limite_inferior=x_inicial + largura_caixa * self._configuracao.margem_parede_horizontal,
            limite_superior=x_final - largura_caixa * self._configuracao.margem_parede_horizontal,
        )
        divisorias_internas_y = self._filtrar_divisorias_internas(
            perfil=perfil_vertical,
            distancia_minima=altura_caixa // 6,
            limite_inferior=y_inicial + altura_caixa * self._configuracao.margem_parede_vertical,
            limite_superior=y_final - altura_caixa * self._configuracao.margem_parede_vertical,
        )

        grade = Grade(
            posicoes_x=[x_inicial, *divisorias_internas_x, x_final],
            posicoes_y=[y_inicial, *divisorias_internas_y, y_final],
        )
        self._procurar_trechos_ausentes(grade, mascara_verticais, mascara_horizontais)
        self._unir_compartimentos(grade)
        return grade

    def _limites_da_caixa(self, imagem_hsv: numpy.ndarray) -> tuple[int, int, int, int] | None:
        canal_saturacao = imagem_hsv[..., 1]
        canal_brilho = imagem_hsv[..., 2]
        mascara_plastico = (
            (canal_saturacao < self._configuracao.saturacao_maxima_plastico)
            & (canal_brilho > self._configuracao.brilho_minimo_plastico)
        ).astype(numpy.uint8)
        kernel_abertura = numpy.ones((9, 9), numpy.uint8)
        mascara_plastico = cv2.morphologyEx(mascara_plastico, cv2.MORPH_OPEN, kernel_abertura)

        coordenadas_y, coordenadas_x = numpy.nonzero(mascara_plastico)
        if len(coordenadas_x) < self._configuracao.pixels_minimos_caixa:
            return None

        percentis_x = numpy.percentile(coordenadas_x, [0.5, 99.5]).astype(int)
        percentis_y = numpy.percentile(coordenadas_y, [0.5, 99.5]).astype(int)
        return int(percentis_x[0]), int(percentis_y[0]), int(percentis_x[1]), int(percentis_y[1])

    def _mascaras_de_divisoria(
        self,
        imagem: numpy.ndarray,
        imagem_hsv: numpy.ndarray,
    ) -> tuple[numpy.ndarray, numpy.ndarray]:
        imagem_cinza = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY)
        cinza_suavizada = cv2.GaussianBlur(imagem_cinza, (5, 5), 0).astype(numpy.int16)
        mascara_pino = imagem_hsv[..., 1] > self._configuracao.saturacao_de_pino

        distancia = self._configuracao.distancia_lateral
        vizinhos_horizontais = numpy.maximum(
            numpy.roll(cinza_suavizada, distancia, 1),
            numpy.roll(cinza_suavizada, -distancia, 1),
        )
        vizinhos_verticais = numpy.maximum(
            numpy.roll(cinza_suavizada, distancia, 0),
            numpy.roll(cinza_suavizada, -distancia, 0),
        )

        contraste = self._configuracao.contraste_minimo
        verticais = (((cinza_suavizada - vizinhos_horizontais) > contraste) & ~mascara_pino).astype(numpy.uint8) * 255
        horizontais = (((cinza_suavizada - vizinhos_verticais) > contraste) & ~mascara_pino).astype(numpy.uint8) * 255

        tamanho_linha = self._configuracao.tamanho_kernel_linha
        kernel_vertical = cv2.getStructuringElement(cv2.MORPH_RECT, (1, tamanho_linha))
        kernel_horizontal = cv2.getStructuringElement(cv2.MORPH_RECT, (tamanho_linha, 1))
        verticais = cv2.morphologyEx(verticais, cv2.MORPH_OPEN, kernel_vertical)
        horizontais = cv2.morphologyEx(horizontais, cv2.MORPH_OPEN, kernel_horizontal)
        return verticais, horizontais

    def _filtrar_divisorias_internas(
        self,
        perfil: numpy.ndarray,
        distancia_minima: int,
        limite_inferior: float,
        limite_superior: float,
    ) -> list[int]:
        todos_picos = self._encontrar_picos(
            perfil=perfil,
            valor_minimo=self._configuracao.pico_minimo,
            distancia_minima=distancia_minima,
        )
        picos_internos = []
        for posicao in todos_picos:
            if limite_inferior < posicao < limite_superior:
                picos_internos.append(posicao)
        return picos_internos

    def _encontrar_picos(
        self,
        perfil: numpy.ndarray,
        valor_minimo: float,
        distancia_minima: int,
    ) -> list[int]:
        perfil_float = perfil.reshape(1, -1).astype(numpy.float32)
        perfil_suavizado = cv2.GaussianBlur(perfil_float, (0, 0), 3).ravel()
        indices_ordenados = numpy.argsort(perfil_suavizado)[::-1]

        picos_encontrados: list[int] = []
        for indice in indices_ordenados:
            if perfil_suavizado[indice] < valor_minimo:
                break
            posicao_candidata = int(indice)
            if self._respeita_distancia_minima(posicao_candidata, picos_encontrados, distancia_minima):
                picos_encontrados.append(posicao_candidata)

        return sorted(picos_encontrados)

    def _respeita_distancia_minima(
        self,
        posicao_candidata: int,
        picos_existentes: list[int],
        distancia_minima: int,
    ) -> bool:
        for posicao_existente in picos_existentes:
            if abs(posicao_candidata - posicao_existente) < distancia_minima:
                return False
        return True

    def _calcular_cobertura(
        self,
        mascara: numpy.ndarray,
        fatia_vertical: slice,
        fatia_horizontal: slice,
        eixo: int,
    ) -> float:
        recorte = mascara[fatia_vertical, fatia_horizontal]
        if recorte.size == 0:
            return 1.0
        linhas_com_sinal = recorte.max(axis=eixo) > 0
        return float(linhas_com_sinal.mean())

    def _procurar_trechos_ausentes(
        self,
        grade: Grade,
        mascara_verticais: numpy.ndarray,
        mascara_horizontais: numpy.ndarray,
    ) -> None:
        posicoes_x = grade.posicoes_x
        posicoes_y = grade.posicoes_y
        faixa = self._configuracao.faixa_do_trecho
        cobertura_minima = self._configuracao.cobertura_minima

        for coluna, coordenada_x in enumerate(posicoes_x[1:-1]):
            for linha, (y_inicio, y_fim) in enumerate(zip(posicoes_y, posicoes_y[1:])):
                margem = (y_fim - y_inicio) // 5
                fatia_vertical = slice(y_inicio + margem, y_fim - margem)
                fatia_horizontal = slice(max(coordenada_x - faixa, 0), coordenada_x + faixa)
                cobertura = self._calcular_cobertura(mascara_verticais, fatia_vertical, fatia_horizontal, eixo=1)
                if cobertura < cobertura_minima:
                    grade.trechos_ausentes.append(
                        TrechoAusente(
                            orientacao="vertical",
                            linha=linha,
                            coluna=coluna,
                            ponto_inicio=(coordenada_x, y_inicio),
                            ponto_fim=(coordenada_x, y_fim),
                            cobertura=round(cobertura, 2),
                        )
                    )

        for linha, coordenada_y in enumerate(posicoes_y[1:-1]):
            for coluna, (x_inicio, x_fim) in enumerate(zip(posicoes_x, posicoes_x[1:])):
                margem = (x_fim - x_inicio) // 5
                fatia_vertical = slice(max(coordenada_y - faixa, 0), coordenada_y + faixa)
                fatia_horizontal = slice(x_inicio + margem, x_fim - margem)
                cobertura = self._calcular_cobertura(mascara_horizontais, fatia_vertical, fatia_horizontal, eixo=0)
                if cobertura < cobertura_minima:
                    grade.trechos_ausentes.append(
                        TrechoAusente(
                            orientacao="horizontal",
                            linha=linha,
                            coluna=coluna,
                            ponto_inicio=(x_inicio, coordenada_y),
                            ponto_fim=(x_fim, coordenada_y),
                            cobertura=round(cobertura, 2),
                        )
                    )

    def _encontrar_raiz_celula(
        self,
        mapa_raizes: dict[tuple[int, int], tuple[int, int]],
        celula: tuple[int, int],
    ) -> tuple[int, int]:
        celula_atual = celula
        while mapa_raizes[celula_atual] != celula_atual:
            avo = mapa_raizes[mapa_raizes[celula_atual]]
            mapa_raizes[celula_atual] = avo
            celula_atual = avo
        return celula_atual

    def _unir_compartimentos(self, grade: Grade) -> None:
        mapa_raizes: dict[tuple[int, int], tuple[int, int]] = {}
        for linha in range(grade.linhas):
            for coluna in range(grade.colunas):
                coordenada_celula = (linha, coluna)
                mapa_raizes[coordenada_celula] = coordenada_celula

        for trecho in grade.trechos_ausentes:
            celula_origem = (trecho.linha, trecho.coluna)
            if trecho.orientacao == "vertical":
                celula_vizinha = (trecho.linha, trecho.coluna + 1)
            else:
                celula_vizinha = (trecho.linha + 1, trecho.coluna)

            raiz_origem = self._encontrar_raiz_celula(mapa_raizes, celula_origem)
            raiz_vizinha = self._encontrar_raiz_celula(mapa_raizes, celula_vizinha)
            mapa_raizes[raiz_origem] = raiz_vizinha

        grupos: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for celula in mapa_raizes:
            raiz = self._encontrar_raiz_celula(mapa_raizes, celula)
            grupos.setdefault(raiz, []).append(celula)

        grade.compartimentos = sorted(grupos.values())
