"""
Função:
    Etapa 4 da inspeção: localiza a agulha que sai de cada pino, mede seu comprimento 
    visível e classifica se está íntegra, quebrada ou curta/torta.

Uso:
    Instancie EtapaMedirHastes (opcionalmente passando ConfiguracaoHastes) e chame
    executar(contexto) após detectar os pinos, preenchendo contexto.hastes.

Avisos:
    - O filtro top-hat realça linhas finas e claras (agulhas) e ignora estruturas largas
      como as divisórias da caixa.
    - Regiões de plástico e corpos de outros pinos encobrem a agulha; nessas áreas,
      a falta de resposta não é tratada como falha da haste.
    - Se a agulha termina encoberta pelo plástico, o comprimento real é desconhecido,
      portanto só classificamos como curta ou torta quando o fim da agulha está visível.
    - A medição em leque usa operações vetoriais com NumPy por desempenho ao testar
      dezenas de raios e posições simultaneamente para cada pino.
"""

import cv2
import numpy

from configuracao import ConfiguracaoHastes
from contratos import EtapaDeInspecao
from modelos import ContextoInspecao, Haste, MedidasTipicas, Pino


class EtapaMedirHastes(EtapaDeInspecao):
    def __init__(self, configuracao: ConfiguracaoHastes | None = None) -> None:
        self._configuracao = configuracao or ConfiguracaoHastes()
        self._angulos_radianos = numpy.radians(
            numpy.arange(
                -self._configuracao.abertura_angular,
                self._configuracao.abertura_angular + 1,
                self._configuracao.passo_angular,
            )
        )
        self._distancias = numpy.arange(
            self._configuracao.inicio_do_raio,
            self._configuracao.fim_do_raio,
            self._configuracao.passo_do_raio,
            dtype=numpy.float64,
        )
        self._deslocamentos = numpy.arange(
            -self._configuracao.deslocamento_lateral,
            self._configuracao.deslocamento_lateral + 1,
            self._configuracao.passo_lateral,
            dtype=numpy.float64,
        )

    @property
    def nome(self) -> str:
        return "hastes"

    def executar(self, contexto: ContextoInspecao) -> None:
        contexto.hastes = self.medir_todas(
            imagem=contexto.imagem,
            pinos=contexto.pinos,
            medidas_tipicas=contexto.medidas_tipicas,
        )

    def medir_todas(
        self,
        imagem: numpy.ndarray,
        pinos: list[Pino],
        medidas_tipicas: MedidasTipicas,
    ) -> list[Haste]:
        if not pinos:
            return []

        mapa_agulha, mapa_encoberto = self._gerar_mapas_visibilidade(imagem, pinos)
        hastes_medidas: list[Haste] = []
        for pino in pinos:
            haste = self._medir_haste_do_pino(pino, mapa_agulha, mapa_encoberto, medidas_tipicas)
            hastes_medidas.append(haste)
        return hastes_medidas

    def _gerar_mapas_visibilidade(
        self,
        imagem: numpy.ndarray,
        pinos: list[Pino],
    ) -> tuple[numpy.ndarray, numpy.ndarray]:
        imagem_hsv = cv2.cvtColor(imagem, cv2.COLOR_BGR2HSV)
        tamanho_tophat = self._configuracao.tamanho_kernel_tophat
        kernel_tophat = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tamanho_tophat, tamanho_tophat))
        mapa_tophat = cv2.morphologyEx(imagem_hsv[..., 2], cv2.MORPH_TOPHAT, kernel_tophat)

        canal_saturacao = imagem_hsv[..., 1]
        canal_brilho = imagem_hsv[..., 2]
        mascara_plastico = (
            (canal_saturacao < self._configuracao.saturacao_maxima_plastico)
            & (canal_brilho > self._configuracao.brilho_minimo_plastico)
        ).astype(numpy.uint8)
        mascara_plastico = cv2.morphologyEx(
            mascara_plastico,
            cv2.MORPH_OPEN,
            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)),
        )
        margem = self._configuracao.margem_do_plastico
        mascara_plastico = cv2.dilate(mascara_plastico, numpy.ones((margem, margem), numpy.uint8))

        contornos_pinos = []
        for pino in pinos:
            contornos_pinos.append(pino.contorno)

        mascara_corpos = numpy.zeros_like(mascara_plastico)
        cv2.drawContours(mascara_corpos, contornos_pinos, -1, 1, -1)
        mascara_corpos = cv2.dilate(mascara_corpos, numpy.ones((5, 5), numpy.uint8))

        mapa_encoberto = (mascara_plastico | mascara_corpos) > 0
        mapa_agulha = (mapa_tophat >= self._configuracao.resposta_minima_agulha) & ~mapa_encoberto
        return mapa_agulha, mapa_encoberto

    def _medir_raios(
        self,
        mapa_agulha: numpy.ndarray,
        mapa_encoberto: numpy.ndarray,
        pontos_iniciais: numpy.ndarray,
        direcoes: numpy.ndarray,
    ) -> tuple[numpy.ndarray, numpy.ndarray]:
        altura, largura = mapa_agulha.shape
        vetores_normais = numpy.stack([-direcoes[:, 1], direcoes[:, 0]], axis=1)
        centros_raios = pontos_iniciais[:, None, :] + self._distancias[None, :, None] * direcoes[:, None, :]
        desvios_largura = numpy.array(self._configuracao.largura_do_raio)[None, None, :, None]
        amostras = centros_raios[:, :, None, :] + desvios_largura * vetores_normais[:, None, None, :]

        coordenadas_x = numpy.rint(amostras[..., 0]).astype(int)
        coordenadas_y = numpy.rint(amostras[..., 1]).astype(int)
        dentro_da_imagem = (
            (coordenadas_x >= 0)
            & (coordenadas_x < largura)
            & (coordenadas_y >= 0)
            & (coordenadas_y < altura)
        ).all(axis=2)

        coordenadas_x_limitadas = numpy.clip(coordenadas_x, 0, largura - 1)
        coordenadas_y_limitadas = numpy.clip(coordenadas_y, 0, altura - 1)

        acertos = mapa_agulha[coordenadas_y_limitadas, coordenadas_x_limitadas].any(axis=2) & dentro_da_imagem
        ocultos = (mapa_encoberto[coordenadas_y_limitadas, coordenadas_x_limitadas].any(axis=2) & ~acertos) | ~dentro_da_imagem
        falhas = ~acertos & ~ocultos

        acertos_acumulados = numpy.cumsum(acertos, axis=1)
        falhas_acumuladas = numpy.cumsum(falhas, axis=1)
        cobertura = acertos_acumulados / numpy.maximum(acertos_acumulados + falhas_acumuladas, 1)

        total_pontos_raio = acertos.shape[1]
        indices_raio = numpy.arange(total_pontos_raio)[None, :]

        primeiro_acerto = numpy.where(acertos.any(axis=1), acertos.argmax(axis=1), total_pontos_raio)
        indices_raios_linha = numpy.arange(len(primeiro_acerto))
        falhas_iniciais = falhas_acumuladas[indices_raios_linha, numpy.minimum(primeiro_acerto, total_pontos_raio - 1)]

        condicao_parada = (falhas & (falhas_acumuladas > 6) & (cobertura < 0.4)) | ~dentro_da_imagem
        indice_parada = numpy.where(condicao_parada.any(axis=1), condicao_parada.argmax(axis=1), total_pontos_raio)
        indice_parada = numpy.where(falhas_iniciais > self._configuracao.falhas_antes_do_inicio, 0, indice_parada)

        pontos_validos = acertos & (cobertura >= self._configuracao.cobertura_minima) & (indices_raio < indice_parada[:, None])
        encontrou_haste = pontos_validos.any(axis=1)
        ultimo_acerto = numpy.where(
            encontrou_haste,
            total_pontos_raio - 1 - pontos_validos[:, ::-1].argmax(axis=1),
            0,
        )

        deslocamentos_apos_fim = numpy.arange(self._configuracao.amostras_apos_o_fim)[None, :]
        amostras_seguintes = numpy.minimum(ultimo_acerto[:, None] + 1 + deslocamentos_apos_fim, total_pontos_raio - 1)
        indices_fim_linha = numpy.arange(len(ultimo_acerto))[:, None]
        fim_visivel = ~ocultos[indices_fim_linha, amostras_seguintes].any(axis=1) & encontrou_haste

        comprimentos = numpy.where(encontrou_haste, self._distancias[ultimo_acerto], 0.0)
        return comprimentos, fim_visivel

    def _centros_das_pontas(self, pino: Pino) -> list[tuple[float, numpy.ndarray]]:
        pontos_contorno = pino.contorno.reshape(-1, 2).astype(numpy.float64)
        projecoes = (pontos_contorno - pino.centro) @ pino.eixo
        extremos = [
            (1.0, pino.extensao[1]),
            (-1.0, pino.extensao[0]),
        ]

        pontas: list[tuple[float, numpy.ndarray]] = []
        for sentido, distancia_extremo in extremos:
            pontos_proximos = pontos_contorno[
                numpy.abs(projecoes - distancia_extremo) <= self._configuracao.profundidade_da_ponta
            ]
            if len(pontos_proximos) > 0:
                centro_ponta = pontos_proximos.mean(axis=0)
            else:
                centro_ponta = pino.centro + pino.eixo * distancia_extremo
            pontas.append((sentido, centro_ponta))

        return pontas

    def _medir_haste_do_pino(
        self,
        pino: Pino,
        mapa_agulha: numpy.ndarray,
        mapa_encoberto: numpy.ndarray,
        medidas_tipicas: MedidasTipicas,
    ) -> Haste:
        eixo_pino = pino.eixo
        vetor_normal = numpy.array([-eixo_pino[1], eixo_pino[0]])
        cossenos = numpy.cos(self._angulos_radianos)
        senos = numpy.sin(self._angulos_radianos)
        direcoes_rotacionadas = numpy.stack(
            [
                cossenos * eixo_pino[0] - senos * eixo_pino[1],
                senos * eixo_pino[0] + cossenos * eixo_pino[1],
            ],
            axis=1,
        )

        lista_inicios = []
        lista_direcoes = []
        for sentido, centro_ponta in self._centros_das_pontas(pino):
            for deslocamento in self._deslocamentos:
                ponto_base = (centro_ponta + vetor_normal * deslocamento)[None, :]
                lista_inicios.append(numpy.repeat(ponto_base, len(direcoes_rotacionadas), axis=0))
                lista_direcoes.append(direcoes_rotacionadas * sentido)

        inicios_combinados = numpy.concatenate(lista_inicios)
        direcoes_combinadas = numpy.concatenate(lista_direcoes)
        comprimentos, fins_visiveis = self._medir_raios(
            mapa_agulha=mapa_agulha,
            mapa_encoberto=mapa_encoberto,
            pontos_iniciais=inicios_combinados,
            direcoes=direcoes_combinadas,
        )

        indice_melhor = int(numpy.argmax(comprimentos))
        melhor_comprimento = float(comprimentos[indice_melhor])
        defeito = self._classificar_defeito_haste(
            comprimento=melhor_comprimento,
            fim_visivel=bool(fins_visiveis[indice_melhor]),
            comprimento_tipico=medidas_tipicas.comprimento,
        )

        if melhor_comprimento <= 0:
            return Haste(comprimento=0.0, defeito=defeito, inicio=None, direcao=None)

        return Haste(
            comprimento=melhor_comprimento,
            defeito=defeito,
            inicio=inicios_combinados[indice_melhor],
            direcao=direcoes_combinadas[indice_melhor],
        )

    def _classificar_defeito_haste(
        self,
        comprimento: float,
        fim_visivel: bool,
        comprimento_tipico: float,
    ) -> str | None:
        if comprimento < comprimento_tipico * self._configuracao.limite_haste_quebrada:
            return "quebrada"
        if fim_visivel and comprimento < comprimento_tipico * self._configuracao.limite_haste_curta:
            return "curta_ou_torta"
        return None
