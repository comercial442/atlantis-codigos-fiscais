"""Envia um aviso para o canal do Slack configurado.

Uso: python3 scripts/avisar_slack.py <arquivo_de_texto> [link]
O endereço do canal vem da variável de ambiente SLACK_WEBHOOK_URL (guardada como segredo no GitHub).
Sem a variável, só mostra a mensagem e termina sem erro.
"""
import json, os, sys, urllib.request

texto = open(sys.argv[1], encoding="utf-8").read().strip()
if len(sys.argv) > 2 and sys.argv[2]:
    texto += f"\n<{sys.argv[2]}|Ver detalhes>"
if len(texto) > 3800:
    texto = texto[:3800] + "\n…"
url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
if not url:
    print("SLACK_WEBHOOK_URL não configurado. Mensagem que seria enviada:\n" + texto)
    sys.exit(0)
req = urllib.request.Request(url, data=json.dumps({"text": texto, "unfurl_links": False, "unfurl_media": False}).encode(), headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req, timeout=30) as r:
    print("Slack:", r.status)
