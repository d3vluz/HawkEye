"""
Função:
    Analisa uma única imagem salva no computador (sem precisar de Docker nem MinIO),
    salva as imagens marcadas com cada etapa da inspeção e gera um arquivo JSON com o resumo.

Uso:
    python scripts/executar_local.py <imagem> [--saida pasta]

Parâmetros:
    imagem: Caminho da imagem que será analisada.
    --saida: Pasta onde os arquivos gerados serão salvos (padrão: scripts/saida).

Avisos:
    - A leitura da imagem usa numpy.fromfile junto com cv2.imdecode em vez de cv2.imread porque,
      no Windows, o cv2.imread falha quando o caminho contém acentos ou símbolos especiais.
    - A adição da pasta "src" ao sys.path permite importar o módulo "analise" diretamente sem
      precisar instalar o projeto como pacote.
"""

import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy

CAMINHO_CODIGO_FONTE = str(Path(__file__).parent.parent / "src")
sys.path.insert(0, CAMINHO_CODIGO_FONTE)

from analise import criar_gerador_imagens_padrao, criar_pipeline_padrao
from formatacao_api import FormatadorResumoApi


def carregar_imagem_do_disco(caminho_imagem: Path) -> numpy.ndarray:
    if not caminho_imagem.exists():
        sys.exit(f"Não foi possível encontrar a imagem: {caminho_imagem}")

    bytes_arquivo = numpy.fromfile(str(caminho_imagem), dtype=numpy.uint8)
    imagem = cv2.imdecode(bytes_arquivo, cv2.IMREAD_COLOR)
    if imagem is None:
        sys.exit(f"Não foi possível abrir a imagem: {caminho_imagem}")

    return imagem


def main() -> None:
    analisador_argumentos = argparse.ArgumentParser()
    analisador_argumentos.add_argument("imagem")
    analisador_argumentos.add_argument("--saida", default=str(Path(__file__).parent / "saida"))
    argumentos = analisador_argumentos.parse_args()

    caminho_imagem = Path(argumentos.imagem)
    imagem = carregar_imagem_do_disco(caminho_imagem)

    pipeline_inspecao = criar_pipeline_padrao()
    gerador_imagens = criar_gerador_imagens_padrao()
    formatador_api = FormatadorResumoApi()

    resultado_inspecao = pipeline_inspecao.inspecionar(imagem)
    imagens_anotadas = gerador_imagens.gerar(imagem, resultado_inspecao)

    pasta_saida = Path(argumentos.saida)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    for nome_etapa, imagem_anotada in imagens_anotadas.items():
        caminho_imagem_anotada = pasta_saida / f"{caminho_imagem.stem}_{nome_etapa}.png"
        cv2.imwrite(str(caminho_imagem_anotada), imagem_anotada)

    resumo_analise = formatador_api.formatar(resultado_inspecao)
    caminho_resumo_json = pasta_saida / f"{caminho_imagem.stem}_resumo.json"
    conteudo_json = json.dumps(resumo_analise, indent=2, ensure_ascii=False)
    caminho_resumo_json.write_text(conteudo_json, encoding="utf-8")

    print(
        f"Grade {resumo_analise['grid_rows']}x{resumo_analise['grid_cols']}, "
        f"{resumo_analise['areas_count']} compartimentos, "
        f"{resumo_analise['pins_count']} pinos, "
        f"{resumo_analise['shaft_classification']['rejected_shafts']} hastes com defeito"
    )
    print(f"Arquivos salvos em: {pasta_saida}")


if __name__ == "__main__":
    main()
