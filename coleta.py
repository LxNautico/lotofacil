"""Resultados da Lotofácil (Caixa com fallback para APIs públicas)."""
import json
import time
import urllib.request

CAIXA_BASE = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
FALLBACK_BASES = [
    "https://api.guedess.com/loterias/lotofacil",
    "https://loteriascaixa-api.herokuapp.com/api/lotofacil",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://loterias.caixa.gov.br/",
    "Origin": "https://loterias.caixa.gov.br",
    "Cookie": "certificado=1",
}


def _fetch_json(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _get_concurso(concurso=None, tentativas=3):
    urls = []
    if concurso is None:
        urls.append(CAIXA_BASE)
        urls.extend(f"{base}/latest" for base in FALLBACK_BASES)
    else:
        urls.append(f"{CAIXA_BASE}/{concurso}")
        urls.extend(f"{base}/{concurso}" for base in FALLBACK_BASES)

    ultimo_erro = None
    for t in range(tentativas):
        for url in urls:
            try:
                data = _fetch_json(url)
                if isinstance(data, dict) and (
                    data.get("numero") is not None or data.get("nu_concurso") is not None
                ):
                    return data
            except Exception as exc:
                ultimo_erro = exc
        if t < tentativas - 1:
            time.sleep(2 * (t + 1))

    raise RuntimeError(f"Falha ao obter concurso {concurso or 'ultimo'}: {ultimo_erro}")


def _parse(p):
    dz = p.get("listaDezenas") or p.get("dezenas") or str(p.get("de_resultado", "")).split("-")
    rateio = {
        int(f["faixa"]): f.get("valorPremio")
        for f in (p.get("listaRateioPremio") or p.get("premiacoes") or [])
        if isinstance(f, dict) and (f.get("faixa") or f.get("faixaPremiacao"))
    }
    numero = p.get("numero") or p.get("nu_concurso") or p.get("concurso")
    return {
        "concurso": int(numero),
        "data": p.get("dataApuracao") or p.get("data") or "",
        "dezenas": sorted(int(str(d).strip()) for d in dz if str(d).strip()),
        "rateio": rateio,
    }


def ultimo():
    return _parse(_get_concurso(None))


def baixar(inicio, fim, pausa=0.35):
    saida = []
    for n in range(inicio, fim + 1):
        saida.append(_parse(_get_concurso(n)))
        time.sleep(pausa)
    return saida
