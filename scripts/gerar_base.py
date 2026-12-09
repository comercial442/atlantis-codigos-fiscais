"""Gera o SQLite oficial a partir dos scripts SQL do repositório
ReceitaFederal/calculadora-rtc-regime-regular, na mesma ordem do Flyway:
beforeMigrate -> B0001 (baseline) -> V0002..Vnnnn -> afterMigrate.
Só carrega dados: não executa nenhum programa do projeto da Receita."""
import re, sqlite3, sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve()
saida = Path(sys.argv[2]).resolve()
sql = repo / "flyway" / "sql"

def versao(p):
    return int(re.match(r"V(\d+)__", p.name).group(1))

migracoes = sorted((sql / "manutencao").glob("V*__*.sql"), key=versao)
ordem = [sql / "criacao" / "beforeMigrate.sql",
         *sorted((sql / "criacao").glob("B*__*.sql")),
         *migracoes,
         sql / "criacao" / "afterMigrate.sql"]

saida.unlink(missing_ok=True)
con = sqlite3.connect(saida)
con.isolation_level = None
for arq in ordem:
    try:
        texto = arq.read_text(encoding="utf-8")
        # Como no Flyway: cada migração roda numa transação, exceto as que
        # mexem em "PRAGMA foreign_keys" (que não funciona dentro de transação).
        if re.search(r"PRAGMA\s+foreign_keys\s*=", texto, re.I):
            con.executescript(texto)
        else:
            con.executescript("BEGIN;\n" + texto + "\nCOMMIT;")
    except Exception as e:
        sys.exit(f"ERRO em {arq.name}: {e}")
    print("ok", arq.name)

ultima = migracoes[-1].name.split("__")[0]
con.execute("CREATE TABLE IF NOT EXISTS ATLANTIS_ORIGEM (chave TEXT PRIMARY KEY, valor TEXT)")
con.execute("INSERT OR REPLACE INTO ATLANTIS_ORIGEM VALUES ('versao_receita', ?)", (ultima,))
con.close()
print("Banco gerado:", saida, "| versão", ultima)
