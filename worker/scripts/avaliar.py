"""
Função:
    Testa o algoritmo de visão computacional usando uma pasta com imagens já classificadas
    por tipo de defeito e exibe uma tabela com a taxa de acertos e os falsos alarmes.

Uso:
    python scripts/avaliar.py <pasta-do-dataset> [--processos 8] [--saida resultados.json] [--classes Estado_OK ...]

Parâmetros:
    dataset: Caminho da pasta principal onde cada subpasta representa uma classe de defeito
        (por exemplo: Estado_OK, Ausencia_de_Pins, Deformidade_Hastes).
    --processos: Quantidade de processos paralelos para acelerar a análise (padrão: 8).
    --saida: Caminho opcional de um arquivo JSON para salvar o resultado detalhado de cada imagem.
    --classes: Lista opcional de nomes de subpastas caso queira avaliar apenas algumas classes.

Avisos:
    - A leitura das imagens usa numpy.fromfile junto com cv2.imdecode em vez de cv2.imread porque,
      no Windows, o cv2.imread falha quando o caminho contém alguns símbolos especiais.
    - A adição da pasta "src" ao sys.path permite importar o módulo "analise" diretamente sem
      precisar instalar o projeto como pacote.
"""

import argparse
import io
import json
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy

CAMINHO_CODIGO_FONTE = str(Path(__file__).parent.parent / "src")
sys.path.insert(0, CAMINHO_CODIGO_FONTE)

from analise import criar_pipeline_padrao
from formatacao_api import FormatadorResumoApi

LINHAS_ESPERADAS = 3
COLUNAS_ESPERADAS = 5
TOTAL_COMPARTIMENTOS_ESPERADOS = LINHAS_ESPERADAS * COLUNAS_ESPERADAS
LISTA_DEFEITOS = ["faltando", "a_mais", "danificado", "cor_errada", "haste", "estrutura"]
DEFEITOS_ESPERADOS_POR_CLASSE = {
    "Estado_OK": set(),
    "Ausencia_de_Pins": {"faltando"},
    "Excesso_de_Pins": {"a_mais"},
    "Excesso∩Ausencia_de_Pins": {"faltando", "a_mais"},
    "Deformidade_Pins": {"danificado"},
    "Deformidade_Hastes": {"haste"},
    "Pins_Incorretos": {"cor_errada"},
    "Problemas_Estrutura_Caixa": {"estrutura"},
}


class TarefaAvaliacao(NamedTuple):
    classe: str
    caminho: str

def carregar_imagem_com_caminho_especial(caminho_imagem: str) -> numpy.ndarray:
    bytes_arquivo = numpy.fromfile(caminho_imagem, dtype=numpy.uint8)
    imagem = cv2.imdecode(bytes_arquivo, cv2.IMREAD_COLOR)
    if imagem is None:
        raise ValueError(f"Não foi possível abrir a imagem: {caminho_imagem}")
    return imagem

def avaliar_imagem(caminho_imagem: str) -> dict:
    imagem = carregar_imagem_com_caminho_especial(caminho_imagem)
    pipeline_inspecao = criar_pipeline_padrao()
    formatador_api = FormatadorResumoApi()

    resultado_inspecao = pipeline_inspecao.inspecionar(imagem)
    resumo_analise = formatador_api.formatar(resultado_inspecao)

    detalhes_pinos = resumo_analise["pin_classification"]["details"]
    detalhes_caixas = resumo_analise["boxes_info"]
    detalhes_hastes = resumo_analise["shaft_classification"]
    pinos_com_defeito_duplo = detalhes_pinos["pins_double_defect"]

    grade_incorreta = (
        resumo_analise["grid_rows"] != LINHAS_ESPERADAS
        or resumo_analise["grid_cols"] != COLUNAS_ESPERADAS
    )
    divisoria_ausente = resumo_analise["areas_count"] != TOTAL_COMPARTIMENTOS_ESPERADOS

    return {
        "caminho": caminho_imagem,
        "faltando": detalhes_caixas["empty_boxes"] > 0,
        "a_mais": detalhes_caixas["multiple_pins_boxes"] > 0,
        "danificado": (detalhes_pinos["pins_damaged_yellow"] + pinos_com_defeito_duplo) > 0,
        "cor_errada": (detalhes_pinos["pins_wrong_color"] + pinos_com_defeito_duplo) > 0,
        "haste": detalhes_hastes["rejected_shafts"] > 0,
        "estrutura": grade_incorreta or divisoria_ausente,
    }

def listar_tarefas_de_avaliacao(
    pasta_dataset: str,
    classes_filtradas: list[str] | None,
) -> list[TarefaAvaliacao]:
    pasta_raiz = Path(pasta_dataset)
    subpastas = []
    for item in pasta_raiz.iterdir():
        if item.is_dir():
            subpastas.append(item)
    subpastas.sort()

    tarefas = []
    for pasta_classe in subpastas:
        nome_classe = pasta_classe.name
        if classes_filtradas and nome_classe not in classes_filtradas:
            continue

        arquivos_png = sorted(pasta_classe.glob("*.png"))
        for arquivo_imagem in arquivos_png:
            tarefas.append(TarefaAvaliacao(classe=nome_classe, caminho=str(arquivo_imagem)))

    return tarefas

def obter_defeitos_detectados(resultado_imagem: dict) -> set[str]:
    defeitos_encontrados = set()
    for nome_defeito in LISTA_DEFEITOS:
        if resultado_imagem[nome_defeito]:
            defeitos_encontrados.add(nome_defeito)
    return defeitos_encontrados

def formatar_falsos_alarmes(contagem_falsos: Counter) -> str:
    partes_texto = []
    for nome_defeito, quantidade in contagem_falsos.most_common():
        partes_texto.append(f"{nome_defeito} {quantidade}")
    return ", ".join(partes_texto)

def exibir_relatorio(resultados_por_classe: dict[str, list[dict]], total_imagens: int) -> None:
    print(f"{'classe':<28}{'n':>5}{'veredito':>10}{'defeito certo':>15}   falsos alarmes")
    total_vereditos_certos = 0

    for nome_classe, resultados_da_classe in resultados_por_classe.items():
        defeitos_esperados = DEFEITOS_ESPERADOS_POR_CLASSE.get(nome_classe, set())
        quantidade_veredito_certo = 0
        quantidade_defeito_certo = 0
        contagem_falsos_alarmes = Counter()

        for resultado_imagem in resultados_da_classe:
            defeitos_detectados = obter_defeitos_detectados(resultado_imagem)
            houve_algum_defeito = len(defeitos_detectados) > 0
            classe_espera_defeito = len(defeitos_esperados) > 0

            if classe_espera_defeito:
                if houve_algum_defeito:
                    quantidade_veredito_certo += 1
                if defeitos_esperados.issubset(defeitos_detectados):
                    quantidade_defeito_certo += 1
            else:
                if not houve_algum_defeito:
                    quantidade_veredito_certo += 1
                    quantidade_defeito_certo += 1

            falsos_nesta_imagem = defeitos_detectados - defeitos_esperados
            contagem_falsos_alarmes.update(falsos_nesta_imagem)

        quantidade_imagens_classe = len(resultados_da_classe)
        total_vereditos_certos += quantidade_veredito_certo
        taxa_veredito = quantidade_veredito_certo / quantidade_imagens_classe
        taxa_defeito_certo = quantidade_defeito_certo / quantidade_imagens_classe
        texto_falsos_alarmes = formatar_falsos_alarmes(contagem_falsos_alarmes)

        print(
            f"{nome_classe:<28}"
            f"{quantidade_imagens_classe:>5}"
            f"{taxa_veredito:>10.0%}"
            f"{taxa_defeito_certo:>15.0%}   "
            f"{texto_falsos_alarmes}"
        )

    taxa_geral = total_vereditos_certos / total_imagens
    print(f"\nveredito geral: {total_vereditos_certos}/{total_imagens} = {taxa_geral:.1%}")

def main() -> None:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

    analisador_argumentos = argparse.ArgumentParser()
    analisador_argumentos.add_argument("dataset")
    analisador_argumentos.add_argument("--processos", type=int, default=8)
    analisador_argumentos.add_argument("--saida", default=None)
    analisador_argumentos.add_argument("--classes", nargs="+", default=None)
    argumentos = analisador_argumentos.parse_args()

    tarefas = listar_tarefas_de_avaliacao(argumentos.dataset, argumentos.classes)
    if not tarefas:
        sys.exit(f"Nenhuma imagem PNG encontrada em: {argumentos.dataset}")

    caminhos_imagens = []
    for tarefa in tarefas:
        caminhos_imagens.append(tarefa.caminho)

    with ProcessPoolExecutor(max_workers=argumentos.processos) as executor_paralelo:
        resultados = list(executor_paralelo.map(avaliar_imagem, caminhos_imagens, chunksize=4))

    resultados_por_classe = defaultdict(list)
    for tarefa, resultado_imagem in zip(tarefas, resultados):
        resultado_imagem["classe"] = tarefa.classe
        resultados_por_classe[tarefa.classe].append(resultado_imagem)

    exibir_relatorio(resultados_por_classe, len(resultados))

    if argumentos.saida:
        conteudo_json = json.dumps(resultados, indent=1, ensure_ascii=False)
        Path(argumentos.saida).write_text(conteudo_json, encoding="utf-8")

if __name__ == "__main__":
    main()
