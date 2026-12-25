"""Resultados da Lotofácil: Caixa (oficial) + espelho comunitário.

No GitHub Actions a Caixa responde 403 (bloqueio por origem de datacenter),
por isso a ordem das fontes muda conforme o ambiente.
"""
import json
import os
import time
import urllib.error
import urllib.request

CAIXA = "https://servicebus2.caixa.gov.br/portaldeloterias/api/lotofacil"
ESPELHO = "https://loteriascaixa-api.herokuapp.com/api/lotofacil"
GH_JSON = "https://raw.githubusercontent.com/guilhermeasn/loteria.json/master/data/lotofacil.json"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://loterias.caixa.gov.br/",
    "Origin": "https://loterias.caixa.gov.br",
}

FAIXA_PARA_ACERTOS = {1: 15, 2: 14, 3: 13, 4: 12, 5: 11}


def _no_actions():
    return os.environ.get("GITHUB_ACTIONS") == "true"


def _fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _rateio(itens):
    """Devolve {acertos: valor}, tanto no formato da Caixa quanto no do espelho."""
    saida = {}
    for f in itens or []:
        if not isinstance(f, dict):
            continue
        acertos = None
        desc = str(f.get("descricao") or "")
        if "acerto" in desc.lower():
            digitos = "".join(c for c in desc if c.isdigit())
            acertos = int(digitos) if digitos else None
        if acertos is None and f.get("faixa") is not None:
            acertos = FAIXA_PARA_ACERTOS.get(int(f["faixa"]))
        if acertos:
            saida[acertos] = f.get("valorPremio") or f.get("valor")
    return saida


def _normalizar(p):
    """Aceita os dois formatos e devolve sempre {concurso, data, dezenas, rateio}."""
    if not isinstance(p, dict):
        return None
    numero = p.get("numero") or p.get("nu_concurso") or p.get("concurso")
    if numero is None:
        return None
    dz = p.get("listaDezenas") or p.get("dezenas") or str(p.get("de_resultado", "")).split("-")
    dezenas = sorted(int(str(d).strip()) for d in dz if str(d).strip())
    if len(dezenas) != 15:
        return None
    return {
        "concurso": int(numero),
        "data": p.get("dataApuracao") or p.get("data") or "",
        "dezenas": dezenas,
        "rateio": _rateio(p.get("listaRateioPremio") or p.get("premiacoes")),
    }


def _fontes(concurso=None):
    sufixo = "" if concurso is None else f"/{concurso}"
    caixa = CAIXA + sufixo
    espelho = ESPELHO + ("/latest" if concurso is None else sufixo)
    return [espelho, caixa] if _no_actions() else [caixa, espelho]


def obter(concurso=None, tentativas=2):
    """Tenta cada fonte em ordem e só desiste mostrando o motivo de cada uma."""
    erros = []
    for t in range(tentativas):
        for url in _fontes(concurso):
            try:
                reg = _normalizar(_fetch(url))
                if reg is None:
                    erros.append(f"{url} -> resposta sem 15 dezenas/concurso")
                    continue
                if concurso is not None and reg["concurso"] != concurso:
                    erros.append(f"{url} -> devolveu o concurso {reg['concurso']}")
                    continue
                return reg
            except urllib.error.HTTPError as e:
                erros.append(f"{url} -> HTTP {e.code}")
            except Exception as e:
                erros.append(f"{url} -> {type(e).__name__}: {e}")
        if t < tentativas - 1:
            time.sleep(2 * (t + 1))
    raise RuntimeError("Nenhuma fonte respondeu:\n  " + "\n  ".join(erros))


def ultimo():
    return obter(None)


def baixar(inicio, fim):
    return [obter(n) for n in range(inicio, fim + 1)]


def _do_github_json():
    bruto = _fetch(GH_JSON, timeout=90)
    saida = []
    for chave, valor in (bruto or {}).items():
        try:
            dz = sorted(int(str(d)) for d in valor)
        except (TypeError, ValueError):
            continue
        if len(dz) == 15:
            saida.append({"concurso": int(chave), "data": "", "dezenas": dz, "rateio": {}})
    return sorted(saida, key=lambda r: r["concurso"])


def historico_completo(ate):
    """Todos os concursos em uma única requisição, quando a fonte permitir."""
    falhas = []
    try:
        bruto = _fetch(ESPELHO, timeout=90)
        if isinstance(bruto, list):
            registros = [r for r in (_normalizar(x) for x in bruto) if r]
            if registros and max(r["concurso"] for r in registros) >= ate:
                return sorted(registros, key=lambda r: r["concurso"])
        falhas.append(f"{ESPELHO} -> incompleto ou formato inesperado")
    except Exception as e:
        falhas.append(f"{ESPELHO} -> {type(e).__name__}: {e}")
    try:
        registros = _do_github_json()
        if registros and max(r["concurso"] for r in registros) >= ate:
            return registros
        falhas.append(f"{GH_JSON} -> desatualizado")
    except Exception as e:
        falhas.append(f"{GH_JSON} -> {type(e).__name__}: {e}")
    raise RuntimeError("Histórico em bloco indisponível:\n  " + "\n  ".join(falhas))


def novos(ultimo_no_historico, atual):
    """Lacuna grande: baixa em bloco. Lacuna pequena: um concurso por vez."""
    if atual <= ultimo_no_historico:
        return []
    if atual - ultimo_no_historico > 15:
        try:
            return [r for r in historico_completo(atual) if r["concurso"] > ultimo_no_historico]
        except Exception as e:
            print(f"[coleta] bloco falhou ({e}); caindo para requisição por concurso")
    return [obter(n) for n in range(ultimo_no_historico + 1, atual + 1)]


def diagnostico():
    """Mostra, fonte por fonte, o que respondeu e o que não respondeu."""
    linhas = [f"Ambiente: {'GitHub Actions' if _no_actions() else 'máquina local'}"]
    for url in _fontes(None):
        try:
            reg = _normalizar(_fetch(url, timeout=20))
            linhas.append(f"OK   {url} -> concurso {reg['concurso'] if reg else '?'}"
                          f" | dezenas: {len(reg['dezenas']) if reg else 0}")
        except urllib.error.HTTPError as e:
            linhas.append(f"FAIL {url} -> HTTP {e.code}")
        except Exception as e:
            linhas.append(f"FAIL {url} -> {type(e).__name__}: {e}")
    return "\n".join(linhas)
