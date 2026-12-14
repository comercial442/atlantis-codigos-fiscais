"""Rotina diária de atualização (usada pelo GitHub Actions, mas roda igual no computador).

Uso: python3 scripts/atualizar.py <clone_do_repositorio_da_receita>
1. Verifica as fontes oficiais (Receita e NFS-e) e atualiza fontes.json
2. Regenera a base SQLite, a correlação de CNAE e os JSON do site em .atualizacao/novo
3. Compara com o que está publicado em site/ e escreve .atualizacao/resumo.{json,md} e slack.txt
4. Informa ao GitHub Actions: mudou (true/false) e modo (publicar/revisar)
"""
import json, os, subprocess, sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RECEITA = Path(sys.argv[1]).resolve()
TMP = RAIZ / ".atualizacao"
TMP.mkdir(exist_ok=True)
py = [sys.executable, "-I"]

def rodar(*args):
    r = subprocess.run([*py, *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"Falhou: {' '.join(map(str, args))}\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout

fontes = json.loads(rodar(RAIZ / "scripts/verificar_fontes.py", RAIZ, RECEITA).strip().splitlines()[-1])
print("Fontes:", fontes)
rodar(RAIZ / "scripts/gerar_base.py", RECEITA, RAIZ / "dados/base-receita.db")
rodar(RAIZ / "scripts/correlacao_cnae.py", RAIZ)
rodar(RAIZ / "scripts/exportar_site.py", RAIZ, TMP / "novo")
print(rodar(RAIZ / "scripts/comparar.py", RAIZ / "site", TMP / "novo", TMP))

res = json.load(open(TMP / "resumo.json", encoding="utf-8"))
avisos = "\n".join(f":information_source: {a}" for a in fontes["avisos"])
(TMP / "avisos.txt").write_text(avisos, encoding="utf-8")
if avisos:
    with open(TMP / "slack.txt", "a", encoding="utf-8") as f:
        f.write("\n" + avisos)
modo = "revisar" if res["bloqueado"] else "publicar"
saida = {"mudou": str(res["mudou"]).lower(), "modo": modo, "titulo": res["titulo"],
         "avisos": str(bool(fontes["avisos"])).lower()}
print(saida)
if os.environ.get("GITHUB_OUTPUT"):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
        for k, v in saida.items():
            f.write(f"{k}={v}\n")
