"""Robô diário: sincroniza o histórico, confere, avisa no Telegram e gera os jogos seguintes."""
import json, sys
from datetime import datetime
from zoneinfo import ZoneInfo

import coleta, motor, sheet
from conferir import montar_mensagem
from telegram import enviar_telegram

ARQ = "resultado.json"
FUSO = ZoneInfo("America/Sao_Paulo")


def _publicar(payload):
    payload["atualizado_em"] = datetime.now(FUSO).isoformat(timespec="seconds")
    with open(ARQ, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def _sincronizar(p):
    hist = sheet.ler_historico(p)
    ultimo = hist[-1]["concurso"] if hist else 0
    atual = coleta.ultimo()["concurso"]
    if atual > ultimo:
        registros = coleta.novos(ultimo, atual)
        sheet.acrescentar_historico(p, registros)
        hist = sorted(hist + registros, key=lambda h: h["concurso"])
    return hist


def _ja_conferido(p, concurso):
    ws = sheet._aba(p, sheet.ABA_CONF,
                    ["concurso", "jogo", "pontos", "faixa", "data_hora"])
    return any(str(v).strip() == str(concurso) for v in ws.col_values(1)[1:])


def conferir(p=None, hist=None):
    p, hist = p or sheet.abrir(), hist
    hist = hist or _sincronizar(p)
    alvo, jogos = sheet.ler_concurso_aposta(p), sheet.ler_jogos(p)
    ultimo_sorteado = hist[-1]["concurso"] if hist else 0

    if not alvo or not jogos:
        return _publicar({"status": "ok", "acao": "conferir",
                          "mensagem": "Não há apostas registradas na planilha."})
    if alvo > ultimo_sorteado:
        return _publicar({"status": "ok", "acao": "conferir",
                          "mensagem": f"O concurso {alvo} ainda não foi sorteado."})
    if alvo < ultimo_sorteado:
        return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                          "mensagem": f"A planilha aponta o concurso {alvo}, mas o último "
                                      f"sorteado é {ultimo_sorteado}. Gere os jogos do "
                                      f"próximo concurso antes de conferir."})
    if _ja_conferido(p, alvo):
        return _publicar({"status": "ok", "acao": "conferir", "concurso": alvo,
                          "mensagem": f"O concurso {alvo} já foi conferido. "
                                      f"Veja a aba Conferencias."})

    sorteio = next((h for h in hist if h["concurso"] == alvo), None) or coleta.baixar(alvo, alvo)[0]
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
    jogos = motor.gerar_jogos(hist, qtd=20, seed=alvo)
    sheet.gravar_jogos(p, jogos, alvo)
    texto = (f"🍀 Lotofácil — jogos para o concurso {alvo}\n\n" +
             "\n".join(f"Jogo {i}: " + " - ".join(f"{d:02d}" for d in j)
                       for i, j in enumerate(jogos, 1)))
    return _publicar({"status": "ok", "acao": "gerar", "concurso": alvo,
                      "jogos": jogos, "mensagem": texto})

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "diario"
    if cmd == "diagnostico":
        print(coleta.diagnostico())
    elif cmd == "conferir":
        conferir()
    elif cmd == "gerar":
        gerar()
    elif cmd == "teste":
        ok = enviar_telegram("🍀 Teste do bot Lotofácil: conexão OK.")
        print("Telegram:", "enviado" if ok else "falhou — confira TELEGRAM_TOKEN e TELEGRAM_CHAT_ID")
    else:
        p = sheet.abrir()
        h = _sincronizar(p)
        conferir(p, h)
        gerar(p, h)
