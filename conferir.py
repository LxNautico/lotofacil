"""Pontuação e montagem da mensagem."""


def acertos(jogo, resultado):
    return len(set(jogo) & set(resultado))


def montar_mensagem(concurso, data, resultado, jogos, rateio=None):
    linhas = [f"🍀 Lotofácil — concurso {concurso} ({data})",
              "Resultado: " + " - ".join(f"{d:02d}" for d in resultado), ""]
    melhor = 0
    for i, j in enumerate(jogos, 1):
        pts = acertos(j, resultado)
        melhor = max(melhor, pts)
        linhas.append(f"Jogo {i}: {pts} pontos")
    linhas += ["", f"Melhor desempenho: {melhor} pontos"]
    linhas.append("✅ Faixa premiada (11 acertos ou mais)." if melhor >= 11
                  else "Sem faixa premiada neste concurso.")
    return "\n".join(linhas)