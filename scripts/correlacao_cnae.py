"""Gera a correlação de REFERÊNCIA CNAE x item da LC 116 (proposta automática para revisão humana).

Fontes oficiais usadas:
  - IBGE/CONCLA: subclasses CNAE 2.3 com atividades (servicodados.ibge.gov.br/api/v2/cnae/subclasses)
  - NFS-e Nacional, Anexo VIII v1.02.00: item LC 116, descrição e NBS
  - Resolução CGSN 140/2018, Anexos VI (impeditivos) e VII (ambíguos)

A ligação CNAE -> item LC 116 NÃO é oficial (não existe tabela nacional): é calculada por
similaridade de texto entre as descrições oficiais e precisa ser revisada por um contador.
Saídas: dados/cnae.json (para o site) e revisao/correlacao_cnae_lc116_para_revisao.xlsx
"""
import json, math, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
import openpyxl

BASE = Path(sys.argv[1]).resolve()
FONTES = BASE / "fontes"

def norm(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)

STOP = set("""a o e de da do das dos em no na nos nas para por com sem ou que os as um uma ao aos
inclusive exceto outros outras outro outra nao especificados especificadas anteriormente servicos servico
atividades atividade demais qualquer quaisquer natureza congeneres similares relacionados afins etc
tipo tipos bem bens geral sob regime pessoas""".split())

def stem(w):
    for suf in ("coes", "cao", "mentos", "mento", "idades", "idade", "ores", "or", "as", "os", "es", "a", "o", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w

def toks(s):
    return [stem(w) for w in norm(s).split() if len(w) > 2 and w not in STOP]

# ---------- Anexo VIII: itens LC 116 com descrição e NBS ----------
wb = openpyxl.load_workbook(BASE / json.load(open(BASE / "fontes.json", encoding="utf-8"))["nfse_anexo_viii"]["local"], read_only=True, data_only=True)
itens = {}
cur = None
for i, r in enumerate(wb["tabela geral"].iter_rows(values_only=True)):
    if i == 0:
        continue
    item, desc, nbs, nbs_desc, cod_sn, sn_desc = (r + (None,) * 6)[:6]
    if item:
        cur = str(item).strip()
        itens.setdefault(cur, {"desc": str(desc or "").strip(), "nbs": [], "sn": set()})
    if cur and nbs_desc:
        itens[cur]["nbs"].append(str(nbs_desc))
    if cur and cod_sn:
        itens[cur]["sn"].add(str(cod_sn).strip())

# ---------- CNAE (IBGE) ----------
cnae = json.load(open(FONTES / "ibge/cnae_subclasses.json", encoding="utf-8"))
SERV_SECOES = set("FHIJKLMNOPQRS")  # construção, transporte, alojamento, informação, financeiro, imob., profissionais, adm, educação, saúde, artes, outros serviços

def fmt(c):
    c = str(c).zfill(7)
    return f"{c[:4]}-{c[4]}/{c[5:]}"

def secao(x):
    return x["classe"]["grupo"]["divisao"]["secao"]["id"]

# ---------- CGSN 140 Anexos VI e VII ----------
def codigos(txt):
    return set(re.findall(r"\b(\d{4}-\d/\d{2})\b", Path(txt).read_text(encoding="utf-8")))
imped = codigos(FONTES / "receita/cgsn140_anexo_VI.txt")
ambig = codigos(FONTES / "receita/cgsn140_anexo_VII.txt")

# ---------- TF-IDF simples ----------
docs_item = {k: Counter(toks(v["desc"]) * 3 + toks(" ".join(v["nbs"]))) for k, v in itens.items()}
docs_cnae = {}
for x in cnae:
    texto = x["descricao"] + " " + " ".join(x.get("atividades") or [])
    docs_cnae[x["id"]] = Counter(toks(x["descricao"]) * 3 + toks(texto))
df = Counter()
for d in list(docs_item.values()) + list(docs_cnae.values()):
    df.update(set(d))
N = len(docs_item) + len(docs_cnae)
idf = {w: math.log(N / (1 + n)) for w, n in df.items()}

def vec(c):
    v = {w: (1 + math.log(n)) * idf.get(w, 0) for w, n in c.items()}
    norma = math.sqrt(sum(x * x for x in v.values())) or 1
    return {w: x / norma for w, x in v.items()}

v_item = {k: vec(c) for k, c in docs_item.items()}
v_cnae = {k: vec(c) for k, c in docs_cnae.items()}
inv = defaultdict(list)
for k, v in v_item.items():
    for w, x in v.items():
        inv[w].append((k, x))

registros = []
for x in cnae:
    sid = x["id"]
    cod = fmt(sid)
    sc = Counter()
    if secao(x) in SERV_SECOES or sid.startswith(("452", "9511", "9512", "9521", "9529", "3314", "3311", "3312", "3313", "3319", "3321", "3329")):
        for w, a in v_cnae[sid].items():
            for k, b in inv.get(w, ()):
                sc[k] += a * b
    top = [(k, round(s, 3)) for k, s in sc.most_common(3) if s >= 0.12]
    conf = "alta" if top and top[0][1] >= 0.35 else "média" if top and top[0][1] >= 0.22 else "baixa" if top else ""
    registros.append({
        "cnae": cod, "desc": x["descricao"].capitalize(), "secao": secao(x),
        "imped": cod in imped, "ambig": cod in ambig,
        "sugestoes": [{"item": k, "score": s} for k, s in top], "conf": conf,
    })

# ---------- Revisão (primeira revisão humana/assistida) ----------
rev_path = BASE / "dados/revisao_cnae_claude.txt"
revisao = {}
if rev_path.exists():
    for l in rev_path.read_text(encoding="utf-8").splitlines():
        if l.startswith("#") or not l.strip():
            continue
        c, i, n = (l.split("|") + [""])[:3]
        revisao[c] = {"itens": [] if i.strip() == "-" else i.split(","), "nota": n.rstrip(" ?").strip(), "duvida": n.strip().endswith("?")}
for r in registros:
    rv = revisao.get(r["cnae"])
    if rv:
        r.update({"itens": rv["itens"], "nota": rv["nota"], "duvida": rv["duvida"], "status": "1ª revisão"})
    else:
        r.update({"itens": [], "nota": "", "duvida": False, "status": ""})

# ---------- Saídas ----------
out = BASE / "dados"; out.mkdir(exist_ok=True)
conteudo = json.dumps({"fontes": {"cnae": "IBGE/CONCLA CNAE 2.3 subclasses", "simples": "Resolução CGSN 140/2018 Anexos VI e VII",
                                  "correlacao": "Referência Atlantis (proposta automática, em revisão)"},
                       "cnae": registros}, ensure_ascii=False, separators=(",", ":"))
arq_json, arq_xlsx = out / "cnae.json", BASE / "revisao/correlacao_cnae_lc116_para_revisao.xlsx"
# A planilha leva data e hora dentro do arquivo: só regrava quando a correlação mudou de fato,
# para a rotina diária não criar commits sem mudança real.
if arq_json.exists() and arq_xlsx.exists() and arq_json.read_text(encoding="utf-8") == conteudo:
    print("Correlação CNAE sem mudanças; planilha de revisão mantida.")
    sys.exit(0)
arq_json.write_text(conteudo, encoding="utf-8")

rev = BASE / "revisao"; rev.mkdir(exist_ok=True)
wbo = openpyxl.Workbook(); ws = wbo.active; ws.title = "CNAE x LC 116"
ws.append(["CNAE", "Descrição CNAE (IBGE)", "Simples: impeditivo (Anexo VI)", "Simples: ambíguo (Anexo VII)",
           "1ª revisão: itens LC 116", "Descrição do item principal", "Nota da 1ª revisão", "Dúvida para o contador",
           "Sugestão automática", "Confiança automática",
           "CONTADOR: confere? (S/N)", "CONTADOR: item correto se N", "CONTADOR: observação"])
for r in registros:
    if not r["status"]:
        continue
    principal = r["itens"][0] if r["itens"] else ""
    ws.append([r["cnae"], r["desc"], "SIM" if r["imped"] else "", "SIM" if r["ambig"] else "",
               ", ".join(r["itens"]) or "sem item (fora da LC 116)", itens.get(principal, {}).get("desc", ""),
               r["nota"], "SIM" if r["duvida"] else "",
               ", ".join(x["item"] for x in r["sugestoes"]), r["conf"], "", "", ""])
from openpyxl.styles import PatternFill, Font
amarelo = PatternFill("solid", fgColor="FFF5E3"); azul = PatternFill("solid", fgColor="CDEEFF")
for c in ws[1]:
    c.font = Font(bold=True); c.fill = azul
for row in ws.iter_rows(min_row=2):
    if row[7].value == "SIM":
        for c in row[:8]:
            c.fill = amarelo
for col, w in zip("ABCDEFGHIJKLM", (11, 55, 13, 13, 18, 50, 45, 12, 22, 11, 14, 16, 30)):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "C2"; ws.auto_filter.ref = ws.dimensions
wbo.save(rev / "correlacao_cnae_lc116_para_revisao.xlsx")

c = Counter(r["conf"] for r in registros if r["sugestoes"])
print(f"{len(registros)} CNAEs | com sugestão: {sum(c.values())} ({dict(c)}) | impeditivos: {len(imped)} | ambíguos: {len(ambig)} | itens LC116: {len(itens)}")
