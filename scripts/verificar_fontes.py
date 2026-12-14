"""Verifica se as fontes oficiais mudaram e atualiza fontes.json.

Uso: python3 scripts/verificar_fontes.py <raiz_do_projeto> <clone_do_repositorio_da_receita>
- Receita: lê a última migração (Vnnnn) e o commit do clone.
- NFS-e: procura na página oficial o link mais recente do Anexo VIII e, se for novo, baixa a planilha.
Imprime um JSON com o que mudou. Se a página da NFS-e não responder, segue com a planilha atual e avisa.
"""
import json, re, socket, subprocess, sys, time, urllib.request
from pathlib import Path

RAIZ, RECEITA = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
arq_fontes = RAIZ / "fontes.json"
fontes = json.load(open(arq_fontes, encoding="utf-8"))
res = {"receita": {}, "nfse": {}, "avisos": []}

# ---------- Receita ----------
migr = sorted((RECEITA / "flyway/sql/manutencao").glob("V*__*.sql"), key=lambda p: int(re.match(r"V(\d+)", p.name).group(1)))
versao = migr[-1].name.split("__")[0]
commit = subprocess.run(["git", "-C", str(RECEITA), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
r = fontes["receita"]
res["receita"] = {"mudou": commit != r["commit"], "de": r["versao"], "para": versao}
r.update(versao=versao, commit=commit, arquivo=migr[-1].name)

# ---------- NFS-e Anexo VIII ----------
n = fontes["nfse_anexo_viii"]
UA = {"User-Agent": "Mozilla/5.0 (atualizador de codigos fiscais)"}
# Os servidores do GitHub nem sempre têm rota IPv6: força IPv4 e tenta de novo antes de desistir.
_gai = socket.getaddrinfo
socket.getaddrinfo = lambda host, port, family=0, *a, **k: _gai(host, port, socket.AF_INET, *a, **k)
def baixar(url, tentativas=3):
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as resp:
                return resp.read()
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(10 * (i + 1))
def chave(nome):  # anexo_viii-tabela-correlacao-v01-02-00-20261026.xlsx -> ((1,2,0), "20261026")
    m = re.search(r"v(\d+)-(\d+)-(\d+)(?:-(\d{8}))?", nome)
    return (tuple(int(x) for x in m.groups()[:3]), m.group(4) or "") if m else ((0, 0, 0), "")
try:
    html = baixar(n["pagina"]).decode("utf-8", "replace")
    links = set(re.findall(r'href="([^"]*anexo[_-]viii[^"]*\.xlsx)"', html, re.I))
    if not links:
        raise ValueError("nenhum link do Anexo VIII encontrado na página")
    url = max(links, key=lambda u: chave(u.rsplit("/", 1)[-1]))
    url = url if url.startswith("http") else "https://www.gov.br" + url
    nome = url.rsplit("/", 1)[-1]
    mudou = nome != n["arquivo"] and chave(nome) > chave(n["arquivo"])
    res["nfse"] = {"mudou": mudou, "de": n["versao"], "para": n["versao"]}
    if mudou:
        dados = baixar(url)
        if not dados.startswith(b"PK"):
            raise ValueError("o arquivo baixado não é uma planilha .xlsx")
        (RAIZ / n["local"]).write_bytes(dados)
        v = ".".join(f"{x:02d}" if i else str(x) for i, x in enumerate(chave(nome)[0]))
        n.update(arquivo=nome, versao=v)
        res["nfse"]["para"] = v
except Exception as e:
    res["nfse"] = {"mudou": False, "de": n["versao"], "para": n["versao"]}
    res["avisos"].append(f"Não foi possível verificar a página da NFS-e ({e}). Mantida a planilha v{n['versao']}.")

json.dump(fontes, open(arq_fontes, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
open(arq_fontes, "a").write("\n")
print(json.dumps(res, ensure_ascii=False))
