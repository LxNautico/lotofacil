"""Robô diário: sincroniza o histórico, confere, avisa no Telegram e gera os jogos seguintes."""
import json, sys, time
from datetime import datetime
from zoneinfo import ZoneInfo

import coleta, motor, noticia, sheet
from conferir import montar_mensagem
from telegram import enviar_telegram

ARQ = "resultado.json"
FUSO = ZoneInfo("America/Sao_Paulo")
TENTATIVAS = 6
ESPERA = 120


def _publicar(payload):
    payload["atualizado_em"] = datetime.now(FUSO).isoformat(timespec="seconds")
    with open(ARQ, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload


def _ultimo():
    """Último concurso sorteado: JSON (Caixa/espelho) e, se falhar, notícia."""
    try:
        return coleta.ultimo()
    except Exception as e:
        print(f"[coleta] fontes JSON falharam: {e}; tentando notícia")
        reg = noticia.obter(None)
        if reg is None:
            raise
        return reg


def _registro(concurso):
    """Um concurso específico: JSON primeiro, notícia depois."""
    try:
        return coleta.obter(concurso)
    except Exception as e:
        print(f"[coleta] concurso {concurso}: {e}; tentando notícia")
        reg = noticia.obter(concurso)
        if reg is None:
            raise
        return reg


def _sincronizar(p):
    hist = sheet.ler_historico(p)
    ultimo = hist[-1]["concurso"] if hist else 0
    atual = _ultimo()["concurso"]
    if atual > ultimo:
        try:
            registros = coleta.novos(ultimo, atual)
        except Exception as e:
            print(f"[coleta] lacuna {ultimo}->{atual} falhou ({e}); indo concurso a concurso")
            registros = [_registro(n) for n in range(ultimo + 1, atual + 1)]
        sheet.acrescentar_historico(p, registros)
        hist = sorted(hist + registros, key=lambda h: h["concurso"])
    return hist


def _insistir(fn, tentativas=TENTATIVAS, espera=ESPERA):
    """Repete enquanto o resultado estiver pendente. Só o resultado final é publicado."""
    r = fn()
    for i in range(1, tentativas):
        if not (r or {}).get("pendente"):
            return r
        print(f"[aguardar] tentativa {i}/{tentativas - 1}: resultado ainda pendente")
        time.sleep(espera)
        r = fn()
    return r


def _ja_conferido(p, concurso):
    ws = sheet._aba(p, sheet.ABA_CONF,
                    ["concurso", "jogo", "pontos", "faixa", "data_hora"])
    return any(str(v).strip() == str(concurso) for v in ws.col_values(1)[1:])


def conferir(p=None, hist=None):
    p, hist = p or sheet.abrir(), hist
    hist = hist or _sincronizar(p)
    alvo, jogos = sheet.ler_concurso_apostado(p), sheet.ler_jogos(p)
    ultimo_sorteado = hist[-1]["concurso"] if hist else 0

    if not alvo or not jogos:
        return _publicar({"status": "ok", "acao": "conferir",
                          "mensagem": "Não há apostas registradas na planilha."})
    if alvo > ultimo_sorteado:
        # pendente, não "não sorteado": pode ser só atraso na divulgação
        return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                          "pendente": True,
                          "mensagem": f"O concurso {alvo} ainda não teve resultado divulgado. "
                                      f"O robô continua verificando."})
    if alvo < ultimo_sorteado:
        return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                          "mensagem": f"A planilha aponta o concurso {alvo}, mas o último "
                                      f"sorteado é {ultimo_sorteado}. Gere os jogos do "
                                      f"próximo concurso antes de conferir."})
    if _ja_conferido(p, alvo):
        return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                          "mensagem": f"O concurso {alvo} já foi conferido. "
                                      f"Veja a aba Conferencias."})

    sorteio = next((h for h in hist if h["concurso"] == alvo), None) or _registro(alvo)
    texto = montar_mensagem(alvo, sorteio["data"], sorteio["dezenas"], jogos, sorteio.get("rateio"))
    sheet.gravar_resultado(p, sorteio["dezenas"])
    sheet.registrar_conferencia(p, alvo, jogos, sorteio["dezenas"])
    enviado = enviar_telegram(texto)
    sheet.registrar_mensagem(p, alvo, texto, enviado)
    melhor = max(len(set(j) & set(sorteio["dezenas"])) for j in jogos)
    return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                      "data": sorteio["data"], "melhor": melhor,
                      "telegram": enviado, "mensagem": texto})


def gerar(p=None, hist=None):
    p, hist = p or sheet.abrir(), hist
    hist = hist or _sincronizar(p)
    alvo = hist[-1]["concurso"] + 1
    # não sobrescreve jogos já gerados para o mesmo concurso
    if str(sheet.ler_concurso_apostado(p)) == str(alvo) and sheet.ler_jogos(p):
        return _publicar({"status": "ok", "acao": "gerar", "concurso": alvo,
                          "mensagem": f"Os jogos do concurso {alvo} já existem e foram preservados."})
    jogos = motor.gerar_jogos(hist, qtd=20, seed=alvo)
    sheet.gravar_jogos(p, jogos, alvo)
    texto = (f"🎰 Lotofácil — jogos para o concurso {alvo}\n\n" +
             "\n".join(f"Jogo {i}: " + " - ".join(f"{d:02d}" for d in j)
                       for i, j in enumerate(jogos, 1)))
    return _publicar({"status": "ok", "acao": "gerar", "concurso": alvo,
                      "jogos": jogos, "mensagem": texto})

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "diario"
    if cmd == "diagnostico":
        print(coleta.diagnostico())
    elif cmd == "conferir":
        _insistir(lambda: conferir())
    elif cmd == "gerar":
        gerar()
    elif cmd == "teste":
        ok = enviar_telegram("🎰 Teste do bot Lotofácil: conexão OK.")
        print("Telegram:", "enviado" if ok else "falhou — confira TELEGRAM_TOKEN e TELEGRAM_CHAT_ID")
    else:
        p = sheet.abrir()
        _insistir(lambda: conferir(p))
        gerar(p)
