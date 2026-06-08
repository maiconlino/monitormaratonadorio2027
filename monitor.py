"""
Maratona do Rio 2027 — Monitor de Inscrições
Verifica o godream.com.br (Cloudflare) via Playwright
e o site oficial via requests.
"""

import os
import smtplib
import time
import requests
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

# ── URLs ────────────────────────────────────────────────────────────────────────
GODREAM_URL = "https://godream.com.br/evento/maratona-do-rio-2027-42k-6766929"
MDR_URL     = "https://maratonadorio.com.br/pt/corrida/42k-2027"

# ── Keywords — godream ──────────────────────────────────────────────────────────
GODREAM_OPEN = [
    "adicionar ao carrinho",
    "adicionar ao kit",
    "escolha o lote",
    "selecione o lote",
    "comprar ingresso",
    "finalizar inscrição",
    "ir para o carrinho",
    "inscreva-se agora",
    "garanta sua vaga",
    "vagas disponíveis",
]

GODREAM_CLOSED = [
    "item indisponível",
    "indisponível",
    "esgotado",
    "sem estoque",
    "não disponível",
    "encerrado",
    "inscrições encerradas",
    "em breve",
]

# ── Keywords — site oficial ─────────────────────────────────────────────────────
MDR_OPEN = [
    "inscrições abertas",
    "inscrição aberta",
    "faça sua inscrição",
    "comprar ingresso",
    "inscreva-se agora",
    "garanta sua vaga",
    "vagas disponíveis",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "pt-BR,pt;q=0.9",
}

# ── Email ────────────────────────────────────────────────────────────────────────
GMAIL_USER   = os.environ["GMAIL_USER"]
GMAIL_PASS   = os.environ["GMAIL_PASS"]
NOTIFY_EMAIL = os.environ["NOTIFY_EMAIL"]


def now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def send_email(subject: str, body_html: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = GMAIL_USER
    msg["To"]      = NOTIFY_EMAIL
    msg.attach(MIMEText(body_html, "html", "utf-8"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_USER, GMAIL_PASS)
        server.sendmail(GMAIL_USER, NOTIFY_EMAIL, msg.as_string())

    print(f"[{now()}] Email enviado para {NOTIFY_EMAIL}")


def check_godream() -> dict:
    """Verifica godream.com.br usando Playwright (necessário para Cloudflare)."""
    print(f"[{now()}] Verificando godream.com.br via Playwright...")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                ],
            )
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="pt-BR",
                timezone_id="America/Sao_Paulo",
                viewport={"width": 1280, "height": 800},
            )
            page = context.new_page()

            # Oculta webdriver para parecer browser real
            page.add_init_script(
                "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
            )

            page.goto(GODREAM_URL, wait_until="networkidle", timeout=45_000)

            # Aguarda até 20s para Cloudflare resolver
            page.wait_for_timeout(5_000)

            page_text = page.inner_text("body").lower()
            page_title = page.title()

            browser.close()

        # Verifica aberta
        for kw in GODREAM_OPEN:
            if kw in page_text:
                idx  = page_text.find(kw)
                snip = page_text[max(0, idx - 100): idx + 150].strip()
                return {"status": "OPEN", "evidence": snip, "title": page_title, "source": "godream"}

        # Verifica fechada
        for kw in GODREAM_CLOSED:
            if kw in page_text:
                idx  = page_text.find(kw)
                snip = page_text[max(0, idx - 100): idx + 150].strip()
                return {"status": "CLOSED", "evidence": snip, "title": page_title, "source": "godream"}

        return {"status": "UNKNOWN", "evidence": page_text[:300], "title": page_title, "source": "godream"}

    except PlaywrightTimeout:
        print(f"[{now()}] Timeout ao acessar godream.com.br")
        return {"status": "ERROR", "evidence": "Timeout ao carregar página", "title": "—", "source": "godream"}
    except Exception as exc:
        print(f"[{now()}] Erro no Playwright: {exc}")
        return {"status": "ERROR", "evidence": str(exc), "title": "—", "source": "godream"}


def check_mdr_official() -> dict:
    """Verifica o site oficial maratonadorio.com.br (sem Cloudflare)."""
    print(f"[{now()}] Verificando maratonadorio.com.br...")
    try:
        response = requests.get(MDR_URL, headers=HEADERS, timeout=20)
        # 404 = página ainda não existe para 2027
        if response.status_code == 404:
            return {"status": "CLOSED", "evidence": "Página 2027 ainda não existe (404)", "title": "404", "source": "mdr-oficial"}

        response.raise_for_status()
        soup       = BeautifulSoup(response.text, "html.parser")
        page_text  = soup.get_text(separator=" ").lower()
        page_title = soup.title.string.strip() if soup.title else MDR_URL

        for kw in MDR_OPEN:
            if kw in page_text:
                idx  = page_text.find(kw)
                snip = page_text[max(0, idx - 100): idx + 150].strip()
                return {"status": "OPEN", "evidence": snip, "title": page_title, "source": "mdr-oficial"}

        return {"status": "CLOSED", "evidence": page_text[:300], "title": page_title, "source": "mdr-oficial"}

    except requests.RequestException as exc:
        print(f"[{now()}] Erro ao acessar maratonadorio.com.br: {exc}")
        return {"status": "ERROR", "evidence": str(exc), "title": "—", "source": "mdr-oficial"}


def email_open(result: dict) -> None:
    source_label = "GoDream (inscrição)" if result["source"] == "godream" else "Maratona do Rio (site oficial)"
    url = GODREAM_URL if result["source"] == "godream" else MDR_URL

    subject = "🚨 MARATONA DO RIO 2027 — INSCRIÇÕES ABERTAS!"
    body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:600px;margin:auto;">
      <div style="background:#005EA2;padding:24px;border-radius:8px 8px 0 0;text-align:center;">
        <h1 style="color:#fff;margin:0;font-size:28px;">🏃 Maratona do Rio 2027</h1>
        <p style="color:#b3d4f5;margin:8px 0 0;">INSCRIÇÕES ABERTAS AGORA</p>
      </div>
      <div style="background:#fff;border:1px solid #ddd;padding:24px;border-radius:0 0 8px 8px;">
        <p style="font-size:18px;color:#222;">
          Maicon, <strong>as inscrições da Maratona do Rio 2027 estão abertas!</strong>
        </p>
        <p>Detectado em: <strong>{now()}</strong></p>
        <p>Fonte: <em>{source_label}</em></p>
        <p>Título da página: <em>{result["title"]}</em></p>
        <p>Trecho detectado:</p>
        <blockquote style="background:#f0f7ff;border-left:4px solid #005EA2;padding:12px;
                           font-size:13px;color:#444;">
          {result["evidence"]}
        </blockquote>
        <div style="text-align:center;margin:28px 0 16px;">
          <a href="{GODREAM_URL}"
             style="background:#005EA2;color:#fff;padding:14px 32px;border-radius:6px;
                    font-size:18px;font-weight:bold;text-decoration:none;margin-right:10px;">
            👉 INSCREVER NO GODREAM
          </a>
        </div>
        <div style="text-align:center;margin-bottom:24px;">
          <a href="{MDR_URL}"
             style="background:#27ae60;color:#fff;padding:12px 24px;border-radius:6px;
                    font-size:15px;font-weight:bold;text-decoration:none;">
            🌐 Site Oficial MDR
          </a>
        </div>
        <p style="font-size:12px;color:#999;text-align:center;">
          Monitoramento automático — Maratona do Rio 2027 Monitor
        </p>
      </div>
    </body></html>
    """
    send_email(subject, body)


def email_heartbeat(godream_result: dict, mdr_result: dict) -> None:
    subject = f"✅ MDR 2027 Monitor — Checagem {now()}"
    body = f"""
    <html><body style="font-family:Arial,sans-serif;max-width:500px;margin:auto;">
      <div style="background:#2c3e50;padding:20px;border-radius:8px 8px 0 0;">
        <h2 style="color:#fff;margin:0;">Maratona do Rio 2027 Monitor</h2>
        <p style="color:#bdc3c7;margin:4px 0 0;">Relatório de checagem</p>
      </div>
      <div style="background:#fff;border:1px solid #ddd;padding:20px;border-radius:0 0 8px 8px;">
        <p>✅ O monitor está <strong>ativo e funcionando</strong>.</p>
        <p>📅 Verificação: <strong>{now()}</strong></p>
        <hr style="border:none;border-top:1px solid #eee;margin:12px 0;">
        <p>🛒 <strong>GoDream:</strong> {godream_result["status"]}<br>
           <small style="color:#777">{godream_result["evidence"][:150]}</small></p>
        <p>🌐 <strong>Site Oficial:</strong> {mdr_result["status"]}<br>
           <small style="color:#777">{mdr_result["evidence"][:150]}</small></p>
        <hr style="border:none;border-top:1px solid #eee;margin:12px 0;">
        <p style="font-size:12px;color:#999;">
          Inscrições ainda não abertas. Você será notificado assim que abrirem.
        </p>
      </div>
    </body></html>
    """
    send_email(subject, body)


def main():
    print(f"[{now()}] ===== Maratona do Rio 2027 — Monitor iniciado =====")

    godream_result = check_godream()
    mdr_result     = check_mdr_official()

    print(f"[{now()}] GoDream   → {godream_result['status']} | {godream_result['evidence'][:80]}")
    print(f"[{now()}] MDR Ofic. → {mdr_result['status']}   | {mdr_result['evidence'][:80]}")

    opened = (
        godream_result["status"] == "OPEN"
        or mdr_result["status"] == "OPEN"
    )

    if opened:
        best = godream_result if godream_result["status"] == "OPEN" else mdr_result
        # Envia 3 notificações com 1 min de intervalo para garantir entrega
        for i in range(3):
            email_open(best)
            print(f"[{now()}] Notificação {i+1}/3 enviada")
            if i < 2:
                time.sleep(60)
    else:
        if os.environ.get("SEND_HEARTBEAT", "false").lower() == "true":
            email_heartbeat(godream_result, mdr_result)

    print(f"[{now()}] ===== Verificação concluída =====")


if __name__ == "__main__":
    main()
