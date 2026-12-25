"""Resultados oficiais da Caixa."""
import json, time, urllib.request

BASE = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"


def _get(url, tentativas=3):
    for t in range(tentativas):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if t == tentativas - 1:
                raise
            time.sleep(2 * (t + 1))


def _parse(p):
    dz = p.get("listaDezenas") or str(p.get("de_resultado", "")).split("-")
    rateio = {int(f["faixa"]): f.get("valorPremio")
              for f in (p.get("listaRateioPremio") or [])
              if isinstance(f, dict) and f.get("faixa")}
    return {"concurso": int(p.get("numero") or p.get("nu_concurso")),
            "data": p.get("dataApuracao") or "",
            "dezenas": sorted(int(str(d).strip()) for d in dz if str(d).strip()),
            "rateio": rateio}


def ultimo():
    return _parse(_get(BASE))


def baixar(inicio, fim, pausa=0.25):
    saida = []
    for n in range(inicio, fim + 1):
        saida.append(_parse(_get(f"{BASE}/{n}")))
        time.sleep(pausa)
    return saida