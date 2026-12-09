"""Exporta cClassTrib, CST e fundamentação legal da base oficial para JSON (usado pelo site)."""
import json, sqlite3, sys
db, saida = sys.argv[1], sys.argv[2]
c = sqlite3.connect(f"file:{db}?mode=ro", uri=True); c.row_factory = sqlite3.Row
versao = c.execute("select VRBD_VERSAO_BASE_DADO v, VRBD_DATA d from VERSAO_BASE_DADO order by VRBD_ID desc limit 1").fetchone()
trib = {r["TRST_SITR_ID"]: ("IS" if r["TRST_TBTO_ID"] == 1 else "IBS/CBS")
        for r in c.execute("select TRST_SITR_ID, TRST_TBTO_ID from TRIBUTO_SITUACAO_TRIBUTARIA")}
txt = lambda s: (s or "").replace("\\n", "\n").strip()
cst = [{"id": r["SITR_ID"], "cd": r["SITR_CD"], "desc": r["SITR_DESCRICAO"], "trib": trib.get(r["SITR_ID"], "IBS/CBS"),
        "ini": r["SITR_INICIO_VIGENCIA"], "fim": r["SITR_FIM_VIGENCIA"]} for r in c.execute("select * from SITUACAO_TRIBUTARIA")]
red = {}
for r in c.execute("select PERE_CLTR_ID, PERE_TBTO_ID, PERE_VALOR from PERCENTUAL_REDUCAO where PERE_FIM_VIGENCIA is null or PERE_FIM_VIGENCIA >= date('now')"):
    red.setdefault(r[0], {})[{2: "cbs", 3: "ibs", 4: "ibs"}.get(r[1], "is")] = r[2]
fund = {}
for r in c.execute("""select fc.FDCL_CLTR_ID id, f.FDLG_TEXTO_CURTO curto, f.FDLG_TEXTO texto, f.FDLG_REFERENCIA_NORMATIVA ref
                      from FUNDAMENTACAO_CLASSIFICACAO fc join FUNDAMENTACAO_LEGAL f on f.FDLG_ID = fc.FDCL_FDLG_ID"""):
    fund.setdefault(r["id"], []).append({"curto": txt(r["curto"]), "texto": txt(r["texto"]), "ref": txt(r["ref"])})
cls = []
for r in c.execute("select * from CLASSIFICACAO_TRIBUTARIA order by CLTR_CD"):
    cls.append({"cd": r["CLTR_CD"], "desc": txt(r["CLTR_DESCRICAO"]), "cst": r["CLTR_SITR_ID"], "trib": trib.get(r["CLTR_SITR_ID"], "IBS/CBS"),
                "aliq": r["CLTR_TIPO_ALIQUOTA"], "nomen": r["CLTR_NOMENCLATURA"], "anexo": r["CLTR_ANEXO"],
                "ini": r["CLTR_INICIO_VIGENCIA"], "fim": r["CLTR_FIM_VIGENCIA"], "atual": r["CLTR_DATA_ATUALIZACAO"],
                "red": red.get(r["CLTR_ID"], {}), "fund": fund.get(r["CLTR_ID"], [])})
json.dump({"versao": versao["v"], "data": versao["d"][:10], "cst": cst, "cls": cls}, open(saida, "w", encoding="utf-8"),
          ensure_ascii=False, separators=(",", ":"))
print(len(cls), "classificações,", len(cst), "CST, versão", versao["v"])
