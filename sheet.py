"""Acesso à planilha no Google Sheets (VerificadorSor V2.0)."""
import json, os, re
from datetime import datetime
from zoneinfo import ZoneInfo

import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
ABA_HIST, ABA_JOGOS = "LOTOFÁCIL", "VerificadorSorteio"
ABA_CONF, ABA_MSG = "Conferencias", "Mensagens"

FUSO = ZoneInfo("America/Sao_Paulo")

L_JOGO_INI, L_JOGO_FIM = 4, 23          # 20 jogos
COL_JOGO_INI, COL_JOGO_FIM = 2, 26      # B..Z  (dezenas 1..25)
COL_RES_INI, COL_RES_FIM = 28, 42       # AB..AP (15 dezenas do resultado)


def _agora():
    return datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")


def abrir():
    cred = Credentials.from_service_account_info(
        json.loads(os.environ["GOOGLE_CREDENTIALS"]), scopes=SCOPES)
    return gspread.authorize(cred).open_by_key(os.environ["SHEET_ID"])


def _aba(p, nome, cabecalho=None):
    try:
        return p.worksheet(nome)
    except gspread.WorksheetNotFound:
        ws = p.add_worksheet(title=nome, rows=2000, cols=max(6, len(cabecalho or [])))
        if cabecalho:
            ws.append_row(cabecalho)
        return ws


def _dezenas(celulas):
    """Converte células em dezenas 1..25, ignorando vazios, textos e datas.

    Protege contra linhas fora do padrão (data/texto no lugar da dezena),
    que antes derrubavam ler_historico com ValueError.
    """
    saida = []
    for x in celulas:
        s = str(x).strip()
        if not s:
            continue
        try:
            v = int(float(s.replace(",", ".")))
        except ValueError:
            continue
        if 1 <= v <= 25:
            saida.append(v)
    return sorted(saida)


def ler_historico(p):
    ws = p.worksheet(ABA_HIST)
    hist = []
    for row in ws.get("A2:Q"):
        if not row or not str(row[0]).strip():
            continue
        try:
            concurso = int(float(str(row[0]).strip()))
        except ValueError:
            continue
        dz = _dezenas(row[2:17])
        if len(dz) == 15:
            hist.append({"concurso": concurso,
                         "data": row[1] if len(row) > 1 else "",
                         "dezenas": dz})
    return hist


def acrescentar_historico(p, novos):
    ws = p.worksheet(ABA_HIST)
    existentes = {int(float(v)) for v in ws.col_values(1)[1:] if str(v).strip()}
    linhas = []
    for h in sorted(novos, key=lambda x: x["concurso"]):
        if h["concurso"] in existentes:
            continue
        mask = [d if d in h["dezenas"] else "" for d in range(1, 26)]   # R..AP
        linhas.append([h["concurso"], h["data"], *h["dezenas"], *mask,
                       *[""] * 21, 15])                                    # AQ..BK + BL
    if linhas:
        ws.append_rows(linhas, value_input_option="USER_ENTERED")
    return len(linhas)


def ler_jogos(p):
    ws = p.worksheet(ABA_JOGOS)
    jogos = []
    for row in ws.get(f"B{L_JOGO_INI}:Z{L_JOGO_FIM}"):
        dz = _dezenas(row)
        if len(dz) == 15:
            jogos.append(dz)
    return jogos


def ler_concurso_apostado(p):
    texto = p.worksheet(ABA_JOGOS).acell("AB1").value or ""
    m = re.search(r"(\d{3,})", str(texto))
    return int(m.group(1)) if m else None


def gravar_jogos(p, jogos, concurso, data_txt=""):
    ws = p.worksheet(ABA_JOGOS)
    grade = []
    for i in range(L_JOGO_FIM - L_JOGO_INI + 1):
        if i < len(jogos):
            s = set(jogos[i])
            grade.append([d if d in s else "" for d in range(1, 26)])
        else:
            grade.append([""] * 25)
    ws.update(f"B{L_JOGO_INI}:Z{L_JOGO_FIM}", grade, value_input_option="USER_ENTERED")
    ws.update("AB1", [[f"CONCURSO Nº {concurso}" + (f" - {data_txt}" if data_txt else "")]])


def gravar_resultado(p, dezenas):
    p.worksheet(ABA_JOGOS).update("AB2:AP2", [sorted(dezenas)],
                                  value_input_option="USER_ENTERED")


def registrar_conferencia(p, concurso, jogos, resultado):
    ws = _aba(p, ABA_CONF, ["concurso", "jogo", "pontos", "faixa", "data_hora"])
    agora = _agora()
    faixas = {15: "15 acertos", 14: "14 acertos", 13: "13 acertos",
              12: "12 acertos", 11: "11 acertos"}
    linhas = []
    for i, j in enumerate(jogos, 1):
        pts = len(set(j) & set(resultado))
        linhas.append([concurso, i, pts, faixas.get(pts, "sem prêmio"), agora])
    ws.append_rows(linhas, value_input_option="USER_ENTERED")


def registrar_mensagem(p, concurso, texto, enviado=False):
    ws = _aba(p, ABA_MSG, ["concurso", "texto", "enviado_em", "canal"])
    ws.append_row([concurso, texto, _agora(), "telegram" if enviado else "não enviado"],
                  value_input_option="USER_ENTERED")
