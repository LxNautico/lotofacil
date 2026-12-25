"""Envio via Evolution API. Sem as variáveis de ambiente, apenas retorna False."""
import json, os, urllib.request


def enviar(texto):
    url = os.environ.get("EVOLUTION_URL")
    if not url:
        return False
    req = urllib.request.Request(
        f"{url.rstrip('/')}/message/sendText/{os.environ['EVOLUTION_INSTANCE']}",
        data=json.dumps({"number": os.environ["WHATSAPP_DESTINO"], "text": texto}).encode(),
        headers={"Content-Type": "application/json", "apikey": os.environ["EVOLUTION_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200 <= r.status < 300
    except Exception:
        return False