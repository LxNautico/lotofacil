"""Envio por Telegram (Bot API). Secrets: TELEGRAM_TOKEN e TELEGRAM_CHAT_ID."""
import json
import os
import urllib.request

LIMITE = 4096


def enviar_telegram(texto: str) -> bool:
    token = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    if len(texto) > LIMITE:
        texto = texto[: LIMITE - 20] + "\n... (truncado)"
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps({"chat_id": chat, "text": texto}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200 <= r.status < 300
    except Exception as exc:
        print(f"[telegram] falhou: {type(exc).__name__}: {exc}")
        return False