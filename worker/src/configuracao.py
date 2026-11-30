"""
Função:
    Centraliza todas as configurações do worker: variáveis de ambiente do MinIO
    e parâmetros numéricos de cada etapa de visão computacional.

Uso:
    Importe ConfiguracaoArmazenamento ou as configurações específicas de cada etapa
    (ConfiguracaoGrade, ConfiguracaoPinos, ConfiguracaoHastes) para injetar nas classes.

Avisos:
    - Os valores padrão das etapas foram calibrados sobre o dataset rotulado do projeto.
      Alterar esses limites impacta diretamente a taxa de detecção de defeitos.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ConfiguracaoArmazenamento:
    endereco: str
    usuario: str
    senha: str
    nome_bucket: str
    endereco_publico: str
    regiao: str = "us-east-1"

    @classmethod
    def a_partir_do_ambiente(cls) -> "ConfiguracaoArmazenamento":
        return cls(
            endereco=os.getenv("MINIO_ENDPOINT", "http://minio:9000"),
            usuario=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
            senha=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
            nome_bucket=os.getenv("MINIO_BUCKET_REVIEW", "review"),
            endereco_publico=os.getenv("MINIO_PUBLIC_URL", "http://localhost:9000"),
        )


@dataclass(frozen=True)
class ConfiguracaoGrade:
    distancia_lateral: int = 24
    contraste_minimo: int = 30
    saturacao_de_pino: int = 120
    tamanho_kernel_linha: int = 41
    pico_minimo: float = 0.2
    margem_parede_horizontal: float = 0.04
    margem_parede_vertical: float = 0.06
    faixa_do_trecho: int = 18
    cobertura_minima: float = 0.3
    saturacao_maxima_plastico: int = 70
    brilho_minimo_plastico: int = 110
    pixels_minimos_caixa: int = 1000
    cor_vertical: tuple[int, int, int] = (255, 0, 255)
    cor_horizontal: tuple[int, int, int] = (0, 255, 0)
    cor_trecho_ausente: tuple[int, int, int] = (0, 0, 255)


@dataclass(frozen=True)
class ConfiguracaoPinos:
    saturacao_minima: int = 90
    brilho_minimo: int = 30
    matiz_amarelo_minimo: int = 9
    matiz_amarelo_maximo: int = 35
    matiz_vermelho_baixo_maximo: int = 8
    matiz_vermelho_alto_minimo: int = 170
    saturacao_vermelho_minima: int = 120
    brilho_vermelho_minimo: int = 60
    pixels_vermelhos_minimos: int = 25
    fracao_outra_cor_maxima: float = 0.4
    area_relativa_minima: float = 0.3
    area_relativa_pinos_juntos: float = 1.6
    area_relativa_dano: float = 0.8
    comprimento_relativo_dano: float = 0.88
    area_referencia: float = 5280.0
    comprimento_referencia: float = 121.0
    pinos_minimos_para_mediana: int = 5
    tamanho_kernel_contorno: int = 11
    folga_do_recorte: int = 8
    cor_conforme: tuple[int, int, int] = (0, 255, 0)
    cor_um_defeito: tuple[int, int, int] = (0, 165, 255)
    cor_dois_defeitos: tuple[int, int, int] = (0, 0, 255)


@dataclass(frozen=True)
class ConfiguracaoCompartimentos:
    cor_vazio: tuple[int, int, int] = (0, 0, 255)
    cor_certo: tuple[int, int, int] = (0, 255, 0)
    cor_pino_a_mais: tuple[int, int, int] = (0, 165, 255)


@dataclass(frozen=True)
class ConfiguracaoHastes:
    tamanho_kernel_tophat: int = 9
    resposta_minima_agulha: int = 14
    saturacao_maxima_plastico: int = 100
    brilho_minimo_plastico: int = 85
    margem_do_plastico: int = 13
    inicio_do_raio: int = 3
    fim_do_raio: int = 170
    passo_do_raio: int = 2
    largura_do_raio: tuple[float, ...] = (-1.5, 0.0, 1.5)
    abertura_angular: int = 18
    passo_angular: int = 3
    profundidade_da_ponta: int = 12
    deslocamento_lateral: int = 12
    passo_lateral: int = 3
    cobertura_minima: float = 0.7
    falhas_antes_do_inicio: int = 3
    amostras_apos_o_fim: int = 8
    limite_haste_quebrada: float = 0.35
    limite_haste_curta: float = 0.65
    cor_integra: tuple[int, int, int] = (0, 255, 0)
    cor_defeito: tuple[int, int, int] = (0, 0, 255)
