"""Exporta os dados do site (versão 2) a partir das fontes oficiais.

Entradas:
  dados/base-receita.db                (Receita Federal, calculadora-rtc-regime-regular)
  fontes/nfse/anexo_viii.xlsx         (NFS-e Nacional, Anexo VIII; versão em fontes.json)
  dados/cnae.json                      (IBGE + CGSN 140 + correlação de referência Atlantis)
Saída: pasta indicada (dados.json, servicos.json, ncm.json)
"""
import json, sqlite3, sys
from collections import defaultdict
from datetime import date
from pathlib import Path
import openpyxl

BASE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve(); OUT.mkdir(parents=True, exist_ok=True)
HOJE = date.today().isoformat()
FONTES = json.load(open(BASE / "fontes.json", encoding="utf-8"))
NFSE = FONTES["nfse_anexo_viii"]
c = sqlite3.connect(f"file:{BASE / 'dados/base-receita.db'}?mode=ro", uri=True); c.row_factory = sqlite3.Row
ativo = lambda fim: fim is None or fim >= HOJE
txt = lambda s: (s or "").replace("\\n", "\n").strip()
dump = lambda nome, obj: json.dump(obj, open(OUT / nome, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

versao = c.execute("select VRBD_VERSAO_BASE_DADO v, VRBD_DATA d from VERSAO_BASE_DADO order by VRBD_ID desc limit 1").fetchone()

# ---------- Catálogo cClassTrib ----------
trib = {r[0]: ("IS" if r[1] == 1 else "IBS/CBS") for r in c.execute("select TRST_SITR_ID, TRST_TBTO_ID from TRIBUTO_SITUACAO_TRIBUTARIA")}
cst = [{"id": r["SITR_ID"], "cd": r["SITR_CD"], "desc": r["SITR_DESCRICAO"], "trib": trib.get(r["SITR_ID"], "IBS/CBS"),
        "ini": r["SITR_INICIO_VIGENCIA"], "fim": r["SITR_FIM_VIGENCIA"]} for r in c.execute("select * from SITUACAO_TRIBUTARIA")]
red = defaultdict(dict)
for r in c.execute("select PERE_CLTR_ID, PERE_TBTO_ID, PERE_VALOR, PERE_FIM_VIGENCIA from PERCENTUAL_REDUCAO"):
    if ativo(r[3]):
        red[r[0]][{2: "cbs", 3: "ibs", 4: "ibs"}.get(r[1], "is")] = r[2]
fund = defaultdict(list)
for r in c.execute("""select fc.FDCL_CLTR_ID, f.FDLG_TEXTO_CURTO, f.FDLG_TEXTO, f.FDLG_REFERENCIA_NORMATIVA
                      from FUNDAMENTACAO_CLASSIFICACAO fc join FUNDAMENTACAO_LEGAL f on f.FDLG_ID = fc.FDCL_FDLG_ID"""):
    fund[r[0]].append({"curto": txt(r[1]), "texto": txt(r[2]), "ref": txt(r[3])})
docs = defaultdict(list)
for r in c.execute("""select t.TDCL_CLTR_ID, d.TPDF_SIGLA from TIPO_DFE_CLASSIFICACAO t join TIPO_DFE d on d.TPDF_ID = t.TDCL_TPDF_ID
                      where t.TDCL_FIM_VIGENCIA is null or t.TDCL_FIM_VIGENCIA >= date('now') order by d.TPDF_ID"""):
    docs[r[0]].append(r[1])
cls, cls_id = [], {}
for r in c.execute("select * from CLASSIFICACAO_TRIBUTARIA order by CLTR_CD"):
    cls_id[r["CLTR_ID"]] = r["CLTR_CD"]
    cls.append({"cd": r["CLTR_CD"], "desc": txt(r["CLTR_DESCRICAO"]), "cst": r["CLTR_SITR_ID"], "trib": trib.get(r["CLTR_SITR_ID"], "IBS/CBS"),
                "aliq": r["CLTR_TIPO_ALIQUOTA"], "nomen": r["CLTR_NOMENCLATURA"], "anexo": r["CLTR_ANEXO"],
                "ini": r["CLTR_INICIO_VIGENCIA"], "fim": r["CLTR_FIM_VIGENCIA"], "atual": r["CLTR_DATA_ATUALIZACAO"],
                "red": red.get(r["CLTR_ID"], {}), "fund": fund.get(r["CLTR_ID"], []), "docs": docs.get(r["CLTR_ID"], []),
                "cred": {"cbs": bool(r["CLTR_IN_APROPRIACAO_CREDITOS_ADQUIRENTES_CBS"]), "ibs": bool(r["CLTR_IN_APROPRIACAO_CREDITOS_ADQUIRENTES_IBS"]),
                         "presForn": bool(r["CLTR_IN_CREDITO_PRESUMIDO_FORNECEDOR"]), "presAdq": bool(r["CLTR_IN_CREDITO_PRESUMIDO_ADQUIRENTE"]),
                         "antecedente": r["CLTR_CREDITO_OPERACAO_ANTECEDENTE"]}})
dump("dados.json", {"versao": versao["v"], "data": versao["d"][:10], "cst": cst, "cls": cls,
                    "aliqRef2026": {"cbs": 0.9, "ibs": 0.1}})

# ---------- Serviços: NBS x INDOP x cClassTrib por item da LC 116 ----------
lc = {r[0]: r[1] for r in c.execute("select LSLC_CD, LSLC_DESCRICAO from LISTA_SERVICOS_LC_116")}
nbs = {r[0]: r[1] for r in c.execute("select NBS_CD, NBS_DESCRICAO from NBS")}
indop = {r["IOIC_ID"]: (r["IOIC_CD"], r["IOIC_LOCAL_INCIDENCIA"], r["IOIC_TIPO_OPERACAO"])
         for r in c.execute("select * from INDICADOR_OPERACAO_IBS_CBS where IOIC_FIM_VIGENCIA is null or IOIC_FIM_VIGENCIA >= date('now')")}
ws = openpyxl.load_workbook(BASE / NFSE["local"], read_only=True, data_only=True)["tabela geral"]
sn_item, cur = defaultdict(set), None
for i, r in enumerate(ws.iter_rows(values_only=True)):
    if i == 0:
        continue
    if r[0]:
        cur = str(r[0]).strip()
    if cur and r[4]:
        sn_item[cur].add(str(r[4]).strip())
sn_ativ = {r["ATSN_CATIVSN"].lstrip("0"): {"desc": r["ATSN_DESCRICAO"], "anexo": r["ATSN_ROTULO_CURTO"]}
           for r in c.execute("select * from ATIVIDADE_SIMPLES_NACIONAL")}
cn = json.load(open(BASE / "dados/cnae.json", encoding="utf-8"))["cnae"]
cnae_item = defaultdict(list)
for x in cn:
    for it in x.get("itens") or []:
        cnae_item[it].append({"cd": x["cnae"], "desc": x["desc"], "principal": x["itens"][0] == it, "imped": x["imped"],
                              "ambig": x["ambig"], "duvida": x["duvida"]})

def item_fmt(cd):  # "1.01" -> "01.01"; "99.03.01" fica igual
    p = cd.split(".")
    return ".".join([p[0].zfill(2)] + p[1:]) if len(p) >= 2 else cd

linhas, vistos = [], set()
for r in c.execute("""select CNIL_LSLC_CD, CNIL_NBS_CD, CNIL_IOIC_ID, CNIL_CLTR_ID from CLASSIF_NBS_INDOP_LC
                      where CNIL_FIM_VIGENCIA is null or CNIL_FIM_VIGENCIA >= date('now') order by CNIL_LSLC_CD, CNIL_NBS_CD"""):
    k = tuple(r)
    if k in vistos:
        continue
    vistos.add(k)
    io = indop.get(r[2], ("", "", ""))
    linhas.append([item_fmt(r[0]), r[1], io[0], cls_id.get(r[3], "")])
itens = {}
for it in sorted({l[0] for l in linhas}, key=lambda s: [int(p) for p in s.split(".")]):
    raw = it.lstrip("0") if not it.startswith("99") else it
    desc = lc.get(raw) or lc.get(it) or lc.get(".".join(str(int(p)) for p in it.split(".")[:1]) + "." + ".".join(it.split(".")[1:]), "")
    itens[it] = {"desc": desc, "sn": sorted(sn_item.get(it, set()), key=lambda s: int(s) if s.isdigit() else 99),
                 "cnae": sorted(cnae_item.get(it, []), key=lambda x: (not x["principal"], x["cd"]))}
ind = {v[0]: {"local": v[1], "op": v[2]} for v in indop.values()}
dump("servicos.json", {"fonte": "Receita Federal %s + NFS-e Anexo VIII v%s" % (versao["v"], NFSE["versao"]), "nfse": NFSE["versao"],
                       "linhas": linhas, "itens": itens, "nbs": {l[1]: nbs.get(l[1], "") for l in linhas},
                       "indop": ind, "sn": sn_ativ})

# ---------- Produtos: NCM x cClassTrib (Anexos da LC 214) ----------
anexos = {r["ANXO_ID"]: {"n": r["ANXO_NUMERO"], "item": r["ANXO_NUMERO_ITEM"], "texto": txt(r["ANXO_TEXTO_ITEM"])}
          for r in c.execute("select * from ANEXO")}
exc = defaultdict(list)
for r in c.execute("select ENCM_NCMA_ID, ENCM_NCM_CD, ENCM_FIM_VIGENCIA from EXCECAO_NCM_APLICAVEL"):
    if ativo(r[2]):
        exc[r[0]].append(r[1])
trib_cls = {r[0]: trib.get(r[1], "IBS/CBS") for r in c.execute("select CLTR_ID, CLTR_SITR_ID from CLASSIFICACAO_TRIBUTARIA")}
vinc, seletivo = [], defaultdict(list)
for r in c.execute("select * from NCM_APLICAVEL order by NCMA_NCM_CD"):
    if not ativo(r["NCMA_FIM_VIGENCIA"]):
        continue
    cd = cls_id.get(r["NCMA_CLTR_ID"], "")
    if trib_cls.get(r["NCMA_CLTR_ID"]) == "IS":  # NCM sujeito ao Imposto Seletivo: agrupa os cClassTrib possíveis
        seletivo[r["NCMA_NCM_CD"]].append(cd)
        continue
    a = anexos.get(r["NCMA_ANXO_ID"], {})
    if (r["NCMA_NCM_CD"], cd, r["NCMA_ANXO_ID"]) in vistos:
        continue
    vistos.add((r["NCMA_NCM_CD"], cd, r["NCMA_ANXO_ID"]))
    vinc.append({"ncm": r["NCMA_NCM_CD"], "cct": cd, "anexo": a.get("n"), "item": a.get("item"),
                 "texto": a.get("texto", ""), "exc": exc.get(r["NCMA_ID"], []), "ini": r["NCMA_INICIO_VIGENCIA"]})
import re
ncm_desc = {r[0]: re.sub(r"<[^>]+>", "", r[1] or "").strip() for r in c.execute("select NCM_CD, NCM_DESCRICAO from NCM where NCM_FIM_VIGENCIA >= date('now')")}
dump("ncm.json", {"vinculos": vinc, "seletivo": {k: sorted(set(v)) for k, v in seletivo.items()}, "desc": ncm_desc})

print(f"{len(cls)} cClassTrib | {len(linhas)} correlações de serviço em {len(itens)} itens | {len(vinc)} vínculos NCM, {len(seletivo)} NCM no Seletivo | {len(ncm_desc)} NCMs")
