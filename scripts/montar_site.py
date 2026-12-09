"""Monta a pasta publicada do site.

Uso: python3 scripts/montar_site.py <raiz_do_projeto> <pasta_com_os_json> [resumo.json]
- Copia dados.json, servicos.json e ncm.json para site/
- Gera site/index.html a partir de pagina/pagina.html, com o logo embutido
- Se receber o resumo.json de uma atualização, registra a novidade em site/novidades.json
"""
import base64, json, shutil, sys
from datetime import date
from pathlib import Path

RAIZ, DADOS = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SITE = RAIZ / "site"
SITE.mkdir(exist_ok=True)
for nome in ("dados.json", "servicos.json", "ncm.json"):
    if DADOS != SITE:
        shutil.copyfile(DADOS / nome, SITE / nome)

logo = "data:image/png;base64," + base64.b64encode((RAIZ / "marca/logo-atlantis-completo.png").read_bytes()).decode()
html = (RAIZ / "pagina/pagina.html").read_text(encoding="utf-8").replace("{{LOGO}}", logo)
(SITE / "index.html").write_text(html, encoding="utf-8")

arq_nov = SITE / "novidades.json"
novidades = json.load(open(arq_nov, encoding="utf-8")) if arq_nov.exists() else []
if len(sys.argv) > 3:
    r = json.load(open(sys.argv[3], encoding="utf-8"))
    nova = {"data": date.today().isoformat(), "titulo": r["titulo"],
            "itens": [f'{b["titulo"]}: {", ".join(b["itens"][:4])}' for b in r["blocos"]][:8]}
    if novidades and novidades[0]["titulo"] == nova["titulo"]:  # mesma atualização rodando de novo
        nova["data"] = novidades[0]["data"]
        novidades[0] = nova
    else:
        novidades.insert(0, nova)
    novidades = novidades[:30]
json.dump(novidades, open(arq_nov, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("site montado em", SITE)
