"""Compara os dados publicados com os recém-gerados e escreve o resumo das mudanças.

Uso: python3 scripts/comparar.py <pasta_publicada> <pasta_nova> <pasta_saida>
Saída: resumo.json (mudou, bloqueado, motivos, mudancas), resumo.md e slack.txt
"""
import json, sys
from pathlib import Path

ANT, NOVO, SAI = (Path(a) for a in sys.argv[1:4])
SAI.mkdir(parents=True, exist_ok=True)
ler = lambda p: json.load(open(p, encoding="utf-8")) if p.exists() else None

def lista(itens, n=8):
    itens = list(itens)
    return itens[:n] + ([f"e mais {len(itens) - n}"] if len(itens) > n else [])

def pct(v):
    return "sem redução" if v is None else f"{v:g}%".replace(".", ",")

a_d, n_d = ler(ANT / "dados.json"), ler(NOVO / "dados.json")
a_s, n_s = ler(ANT / "servicos.json"), ler(NOVO / "servicos.json")
a_n, n_n = ler(ANT / "ncm.json"), ler(NOVO / "ncm.json")
blocos, motivos = [], []

# ---------- Verificações de segurança: dados que encolhem demais não são publicados sozinhos ----------
def encolheu(nome, antes, depois, limite):
    if antes and depois < antes * limite:
        motivos.append(f"{nome} caiu de {antes} para {depois}. Pode ser erro na fonte; precisa de conferência.")
if a_d:
    encolheu("Total de cClassTrib", len(a_d["cls"]), len(n_d["cls"]), 0.9)
    encolheu("Correlações de serviço", len(a_s["linhas"]), len(n_s["linhas"]), 0.8)
    encolheu("Vínculos de NCM", len(a_n["vinculos"]), len(n_n["vinculos"]), 0.8)
    encolheu("Tabela NCM", len(a_n["desc"]), len(n_n["desc"]), 0.9)

# ---------- cClassTrib ----------
chave = lambda x: (x["trib"], x["cd"])
rot = lambda x: f'{x["cd"]}{" (Seletivo)" if x["trib"] == "IS" else ""}'
A = {chave(x): x for x in (a_d or {"cls": []})["cls"]}
N = {chave(x): x for x in n_d["cls"]}
novos = [N[k] for k in N if k not in A]
removidos = [A[k] for k in A if k not in N]
enc, red, desc, cst = [], [], [], []
for k in N.keys() & A.keys():
    x, y = A[k], N[k]
    if x["fim"] != y["fim"] and y["fim"]:
        enc.append(f'{rot(y)}: válido até {"/".join(reversed(y["fim"][:10].split("-")))}')
    for t in ("cbs", "ibs"):
        if x["red"].get(t) != y["red"].get(t):
            red.append(f'{rot(y)} ({t.upper()}): {pct(x["red"].get(t))} → {pct(y["red"].get(t))}')
    if x["desc"] != y["desc"]:
        desc.append(f'{rot(y)}: {y["desc"][:90]}')
    if x["cst"] != y["cst"]:
        cst.append(rot(y))
if novos:
    blocos.append((f"{len(novos)} cClassTrib novo(s)", lista(f'{rot(x)}: {x["desc"][:90]}' for x in novos)))
if removidos:
    blocos.append((f"{len(removidos)} cClassTrib removido(s) da base", lista(rot(x) for x in removidos)))
if enc:
    blocos.append((f"{len(enc)} código(s) com data de encerramento", lista(enc)))
if red:
    blocos.append((f"{len(red)} redução(ões) alterada(s)", lista(red)))
if cst:
    blocos.append((f"{len(cst)} código(s) mudaram de CST", lista(cst)))
if desc:
    blocos.append((f"{len(desc)} descrição(ões) alterada(s)", lista(desc)))

# ---------- Serviços ----------
def por_item(s):
    d = {}
    for it, nbs, io, cc in (s or {"linhas": []})["linhas"]:
        d.setdefault(it, set()).add((nbs, io, cc))
    return d
SA, SN = por_item(a_s), por_item(n_s)
itens_novos = sorted(SN.keys() - SA.keys())
itens_mud = sorted(k for k in SN.keys() & SA.keys() if SA[k] != SN[k])
nbs_novas = sorted({r[0] for v in SN.values() for r in v} - {r[0] for v in SA.values() for r in v})
if itens_novos:
    blocos.append((f"{len(itens_novos)} item(ns) novo(s) da LC 116", lista(f'{i}: {n_s["itens"][i]["desc"][:80]}' for i in itens_novos)))
if itens_mud:
    blocos.append((f"{len(itens_mud)} item(ns) da LC 116 com NBS, indicador ou cClassTrib alterados", lista(itens_mud, 15)))
if nbs_novas:
    blocos.append((f"{len(nbs_novas)} NBS nova(s)", lista(f'{c}: {n_s["nbs"].get(c, "")[:70]}' for c in nbs_novas)))
cn = lambda s, i: sorted(c["cd"] for c in (s or {"itens": {}})["itens"].get(i, {}).get("cnae", []))
cnae_mud = [i for i in n_s["itens"] if i in (a_s or {"itens": {}})["itens"] and cn(a_s, i) != cn(n_s, i)]
if cnae_mud:
    blocos.append((f"Correlação de CNAE revisada em {len(cnae_mud)} item(ns)", lista(cnae_mud, 15)))
sem_cnae = [i for i in itens_novos if not n_s["itens"][i]["cnae"]]
if sem_cnae:
    blocos.append(("Itens novos sem CNAE relacionado: a equipe contábil precisa incluir na correlação", lista(sem_cnae)))
if a_s and a_s.get("nfse") != n_s.get("nfse"):
    motivos.append(f'Nova versão do Anexo VIII da NFS-e ({a_s.get("nfse")} → {n_s.get("nfse")}). Planilha do governo: conferir antes de publicar.')

# ---------- Produtos ----------
kv = lambda v: (v["ncm"], v["cct"], v["anexo"], v["item"], tuple(v["exc"]))
VA = {kv(v) for v in (a_n or {"vinculos": []})["vinculos"]}
VN = {kv(v) for v in n_n["vinculos"]}
if VN - VA or VA - VN:
    blocos.append(("Vínculos NCM × cClassTrib alterados", [f"{len(VN - VA)} incluído(s), {len(VA - VN)} retirado(s)"] +
                   lista((f"+ NCM {k[0]} → {k[1]}" for k in sorted(VN - VA)), 5) + lista((f"− NCM {k[0]} → {k[1]}" for k in sorted(VA - VN)), 5)))
sa, sn = set((a_n or {}).get("seletivo", {})), set(n_n.get("seletivo", {}))
if sa != sn:
    blocos.append(("NCM sujeitos ao Imposto Seletivo alterados", lista([f"+ {c}" for c in sorted(sn - sa)] + [f"− {c}" for c in sorted(sa - sn)])))
if a_n and len(a_n["desc"]) != len(n_n["desc"]):
    blocos.append(("Tabela NCM", [f'{len(a_n["desc"])} → {len(n_n["desc"])} códigos vigentes']))

# ---------- Resultado ----------
va, vn = (a_d or {}).get("versao"), n_d["versao"]
mudou = bool(blocos) or va != vn or bool(motivos)
bloqueado = bool(motivos)
titulo = f"Base da Receita {va} → {vn}" if va != vn else f"Base da Receita {vn}"
if a_s and a_s.get("nfse") != n_s.get("nfse"):
    titulo += f" · NFS-e Anexo VIII v{n_s.get('nfse')}"
if va == vn and blocos and not motivos and not (a_s and a_s.get("nfse") != n_s.get("nfse")):
    titulo += " · ajustes de vigência"

json.dump({"mudou": mudou, "bloqueado": bloqueado, "titulo": titulo, "motivos": motivos,
           "versao": vn, "data": n_d["data"], "nfse": n_s.get("nfse"),
           "blocos": [{"titulo": t, "itens": i} for t, i in blocos]},
          open(SAI / "resumo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

md = [f"## {titulo}", ""]
if motivos:
    md += ["**Precisa de conferência antes de publicar:**", *[f"- {m}" for m in motivos], ""]
for t, itens in blocos:
    md += [f"**{t}**", *[f"- {i}" for i in itens], ""]
if not blocos:
    md += ["Nenhuma mudança nos códigos exibidos no site.", ""]
md += ["_Caráter orientativo: confira sempre a hipótese legal da operação._"]
(SAI / "resumo.md").write_text("\n".join(md), encoding="utf-8")

sl = [f"*{titulo}*"]
if motivos:
    sl += [f":warning: {m}" for m in motivos]
for t, itens in blocos:
    sl += [f"*{t}*", *[f"• {i}" for i in itens]]
if not blocos:
    sl += ["Nenhuma mudança nos códigos exibidos no site."]
(SAI / "slack.txt").write_text("\n".join(sl), encoding="utf-8")
print(json.dumps({"mudou": mudou, "bloqueado": bloqueado, "titulo": titulo}, ensure_ascii=False))
