"""Imprime as versões das fontes oficiais como links do Slack, a partir de fontes.json.

Ex.: <https://github.com/.../V0074__x.sql|Base da Receita V0074> · <https://www.gov.br/...|NFS-e Anexo VIII v1.02.00>
"""
import json, sys
from pathlib import Path

f = json.load(open(Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "fontes.json", encoding="utf-8"))
r, n = f["receita"], f["nfse_anexo_viii"]
if r.get("arquivo"):
    url_r = f'{r["repositorio"]}/blob/{r["commit"]}/flyway/sql/manutencao/{r["arquivo"]}'
else:
    url_r = f'{r["repositorio"]}/tree/{r["commit"]}'
print(f'<{url_r}|Base da Receita {r["versao"]}> · <{n["pagina"]}|NFS-e Anexo VIII v{n["versao"]}>')
