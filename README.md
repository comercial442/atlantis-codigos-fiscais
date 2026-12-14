# Códigos Fiscais da Reforma — Atlantis

Site interno (equipe Atlantis): https://codigosfiscais.atlantisdigital.com.br/

Site de consulta aos códigos fiscais da Reforma Tributária do Consumo (LC 214/2025):
serviços da LC 116 (NBS, indicador de operação, cClassTrib, Simples Nacional, CNAE),
produtos por NCM e catálogo de cClassTrib/CST do IBS, CBS e Imposto Seletivo.

## Fontes
| Fonte | Onde | Atualização |
|---|---|---|
| Base oficial da Receita Federal | [calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) (licença MIT) | automática, publica direto |
| Anexo VIII da NFS-e Nacional | [gov.br/nfse — RTC](https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/rtc) | automática, **aguarda aprovação** |
| CNAE (IBGE) e CGSN 140 Anexos VI/VII | `fontes/` | manual |
| Correlação CNAE × LC 116 | `dados/revisao_cnae_claude.txt` — referência Atlantis | revisão da equipe contábil |

As versões em uso ficam em `fontes.json`.

## Como a atualização automática funciona
Todo dia às 06:17 (Brasília), `.github/workflows/atualizar.yml`:
1. baixa a base da Receita e verifica a página da NFS-e (`scripts/verificar_fontes.py`);
2. regenera a base, a correlação de CNAE e os dados do site (`scripts/atualizar.py`);
3. compara com o que está no ar (`scripts/comparar.py`);
4. **mudança só da Receita** → publica sozinho e avisa no Slack;
   **nova planilha da NFS-e ou dados encolhendo de forma suspeita** → abre um pull request
   "Conferir: …" e avisa no Slack. A equipe Fiscal confere e clica em *Merge*; o site é publicado;
5. se algo falhar, avisa no Slack e o site continua com a versão anterior.

Para rodar na hora: aba **Actions → Atualizar base fiscal → Run workflow**.

## Configuração (uma vez)
1. **Settings → Pages → Source: GitHub Actions.**
2. **Settings → Secrets and variables → Actions:**
   - *Secret* `SLACK_WEBHOOK_URL`: o endereço do Incoming Webhook do canal do Slack.
   - *Variable* `SITE_URL` (opcional): endereço do site nos avisos. Sem ela, usa https://codigosfiscais.atlantisdigital.com.br/
3. **Settings → Actions → General → Workflow permissions:** marcar
   *Read and write* e *Allow GitHub Actions to create and approve pull requests*.
4. Domínio próprio: **Settings → Pages → Custom domain** (ex.: `codigos.seudominio.com.br`)
   e, no painel DNS da Hostinger, um registro `CNAME` desse subdomínio apontando para
   `<organizacao>.github.io`.

## Estrutura
- `pagina/pagina.html` — fonte da página (visual Atlantis)
- `site/` — o que vai ao ar (gerado pelos scripts; não editar à mão)
- `scripts/` — geração e atualização
- `dados/cnae.json`, `dados/revisao_cnae_claude.txt` — correlação CNAE × LC 116
- `revisao/` — planilha para a equipe contábil revisar a correlação

## Rodar no computador
```bash
pip install openpyxl
git clone --depth 1 https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git ../receita
python3 scripts/atualizar.py ../receita
python3 scripts/montar_site.py . .atualizacao/novo
cd site && python3 -m http.server 8000
```

Caráter orientativo: confirme sempre a hipótese legal da operação.
