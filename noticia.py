"""O Tempo como fonte de notícia (último recurso).

A matéria é publicada antes do sorteio e atualizada no lugar. Por isso textos
como "a divulgar" e "aguardando o sorteio" são rejeitados explicitamente, e a
URL — que depende da data e do título — é localizada pela página-índice, nunca
montada a partir do número do concurso.
"""
import re
import urllib.request

INDICE = "https://www.otempo.com.br/loterias/lotofacil"

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

PENDENTE = re.compile(
    r"a divulgar|aguardando o sorteio|em atualiza[çc][ãa]o|ainda n[ãa]o (?:foi )?sorteado",
    re.I,
)
LINK = re.compile(r"resultado-da-lotofacil-(\d+)", re.I)
BLOCO = re.compile(r"(?<!\d)(?:\d{1,2}\s*[,–\-—]\s*){14}\d{1,2}(?!\d)")
TAGS = re.compile(r"<[^>]+>")


def _get(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _texto(html):
    return TAGS.sub(" ", html).replace("&nbsp;", " ")


def _links(html):
    """{concurso: url} das matérias de resultado listadas no índice."""
    achados = {}
    for m in re.finditer(r'href="([^"]+)"', html):
        url = m.group(1)
        n = LINK.search(url)
        if not n:
            continue
        if url.startswith("/"):
            url = "https://www.otempo.com.br" + url
        achados.setdefault(int(n.group(1)), url)
    return achados


def _dezenas(texto):
    for bloco in BLOCO.findall(texto):
        nums = [int(n) for n in re.findall(r"\d+", bloco)]
        if len(nums) == 15 and len(set(nums)) == 15 and all(1 <= n <= 25 for n in nums):
            return sorted(nums)
    return None


def obter(concurso=None, tentativas=2):
    """Devolve {concurso, data, dezenas, rateio}, ou None se a matéria estiver pendente."""
    for t in range(tentativas):
        try:
            links = _links(_get(INDICE))
            if not links:
                raise RuntimeError("índice do O Tempo sem matérias de resultado")
            alvo = concurso if concurso is not None else max(links)
            url = links.get(alvo)
            if not url:
                return None
            texto = _texto(_get(url))
            if PENDENTE.search(texto):
                return None
            if str(alvo) not in texto:
                return None
            dz = _dezenas(texto)
            if not dz:
                return None
            m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto)
            data = f"{m.group(1)}/{m.group(2)}/{m.group(3)}" if m else ""
            return {"concurso": int(alvo), "data": data, "dezenas": dz, "rateio": {}}
        except Exception as e:
            if t == tentativas - 1:
                print(f"[noticia] O Tempo falhou: {type(e).__name__}: {e}")
    return None
