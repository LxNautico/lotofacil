"""Score híbrido, filtros da Zona Nobre e geração dos 20 jogos."""
import random
from collections import Counter

DEZENAS = list(range(1, 26))
PRIMOS = {2, 3, 5, 7, 11, 13, 17, 19, 23}
FIBONACCI = {1, 2, 3, 5, 8, 13, 21}
MULT3 = {3, 6, 9, 12, 15, 18, 21, 24}
MOLDURA = {1, 2, 3, 4, 5, 6, 10, 11, 15, 16, 20, 21, 22, 23, 24, 25}


def _norm(v):
    lo, hi = min(v.values()), max(v.values())
    return {k: 0.5 for k in v} if hi == lo else {k: (x - lo) / (hi - lo) for k, x in v.items()}


def score_hibrido(hist, janela=20):
    """40% frequência total + 35% tendência recente + 25% atraso controlado."""
    freq = Counter(d for h in hist for d in h["dezenas"])
    rec = Counter(d for h in hist[-janela:] for d in h["dezenas"])
    atraso = {d: next((i for i, h in enumerate(reversed(hist)) if d in h["dezenas"]), len(hist))
              for d in DEZENAS}
    nf, nr, na = _norm(freq), _norm(rec), _norm({d: min(atraso[d], 6) for d in DEZENAS})
    return {d: round(0.40 * nf[d] + 0.35 * nr[d] + 0.25 * na[d], 4) for d in DEZENAS}, atraso


def indicadores(jogo, anterior=None):
    s = set(jogo)
    ind = {"soma": sum(jogo), "pares": sum(1 for d in jogo if d % 2 == 0),
           "moldura": len(s & MOLDURA), "primos": len(s & PRIMOS),
           "fibonacci": len(s & FIBONACCI), "mult3": len(s & MULT3)}
    if anterior:
        ind["repetidas"] = len(s & set(anterior))
    return ind


def dentro_da_zona(ind):
    return (6 <= ind["pares"] <= 8 and 180 <= ind["soma"] <= 215
            and 9 <= ind["moldura"] <= 11 and 4 <= ind["primos"] <= 6
            and 3 <= ind["fibonacci"] <= 5 and 4 <= ind["mult3"] <= 6
            and (ind.get("repetidas") is None or 8 <= ind["repetidas"] <= 10))


def gerar_jogos(hist, qtd=20, tamanho_pool=20, seed=None, tentativas=400000):
    scores, _ = score_hibrido(hist)
    pool = [d for d, _ in sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:tamanho_pool]]
    anterior = hist[-1]["dezenas"] if hist else None
    rng = random.Random(seed if seed is not None else (hist[-1]["concurso"] + 1 if hist else 0))
    for min_dif in (3, 2, 1):                     # relaxa a diversidade só se necessário
        jogos = []
        for _ in range(tentativas):
            if len(jogos) == qtd:
                return jogos
            j = sorted(rng.sample(pool, 15))
            if not dentro_da_zona(indicadores(j, anterior)):
                continue
            if any(len(set(j) & set(x)) > 15 - min_dif for x in jogos):
                continue
            jogos.append(j)
        if jogos:
            return jogos
    return []