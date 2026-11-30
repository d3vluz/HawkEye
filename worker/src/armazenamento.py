"""
Função:
    Implementa o acesso ao bucket do MinIO para baixar arquivos, enviar arquivos 
    gerados e montar URLs públicas.

Uso:
    Instancie ArmazenamentoMinio passando uma ConfiguracaoArmazenamento.

Avisos:
    - Implementa os contratos LeitorDeBytes, EscritorDeBytes e ResolvedorDeUrlPublica,
      permitindo substituir o MinIO por outro armazenamento (como disco local ou mock
      em testes) sem alterar o restante do sistema.
"""

import boto3

from configuracao import ConfiguracaoArmazenamento
from contratos import EscritorDeBytes, LeitorDeBytes, ResolvedorDeUrlPublica


class ArmazenamentoMinio(LeitorDeBytes, EscritorDeBytes, ResolvedorDeUrlPublica):
    def __init__(self, configuracao: ConfiguracaoArmazenamento) -> None:
        self._configuracao = configuracao
        self._cliente_s3 = boto3.client(
            "s3",
            endpoint_url=configuracao.endereco,
            aws_access_key_id=configuracao.usuario,
            aws_secret_access_key=configuracao.senha,
            region_name=configuracao.regiao,
        )

    def obter_url_publica(self, caminho: str) -> str:
        endereco_base = self._configuracao.endereco_publico
        nome_bucket = self._configuracao.nome_bucket
        return f"{endereco_base}/{nome_bucket}/{caminho}"

    def baixar_bytes(self, caminho: str) -> bytes:
        resposta = self._cliente_s3.get_object(
            Bucket=self._configuracao.nome_bucket,
            Key=caminho,
        )
        return resposta["Body"].read()

    def enviar_bytes(self, caminho: str, conteudo: bytes, tipo_conteudo: str) -> None:
        self._cliente_s3.put_object(
            Bucket=self._configuracao.nome_bucket,
            Key=caminho,
            Body=conteudo,
            ContentType=tipo_conteudo,
        )
