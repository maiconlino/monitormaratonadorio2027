# Maratona do Rio 2027 — Monitor de Inscrições

Monitor automático que verifica a abertura de inscrições para a **Maratona do Rio 2027 (42K)** e envia email de alerta assim que detectar vagas disponíveis.

## Como funciona

- Verifica o **GoDream** (site de inscrição) a cada 15 minutos usando Playwright (necessário por causa do Cloudflare)
- Verifica também o **site oficial** maratonadorio.com.br
- Envia 3 emails em sequência quando detectar inscrições abertas

## Configuração

### 1. Secrets do repositório

Vá em **Settings → Secrets and variables → Actions** e adicione:

| Secret | Valor |
|--------|-------|
| `GMAIL_USER` | seu@gmail.com |
| `GMAIL_PASS` | App Password do Gmail (16 dígitos) |
| `NOTIFY_EMAIL` | email que receberá as notificações |

### 2. Habilitar GitHub Actions

O workflow roda automaticamente a cada 15 minutos entre 8h e 22h (horário de Brasília).

## Links

- GoDream: https://godream.com.br/evento/maratona-do-rio-2027-42k-6766929
- Site oficial: https://maratonadorio.com.br/pt/corrida/42k-2027
