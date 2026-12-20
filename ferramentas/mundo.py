"""Sala Mundo: calcula os 21 robôs multi-mercado (dinheiro fictício) e escreve mundo.json para o site.
Corre sozinho no GitHub todos os dias úteis depois do fecho de Nova Iorque (.github/workflows/mundo.yml).
Preços diários do Yahoo Finance (públicos, sem conta nem chaves). Mesmas regras do laboratório (multimercado.py).

Uso:  python ferramentas/mundo.py [--desde AAAA-MM-DD]
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

AQUI = Path(__file__).parent
MERCADOS = {"SPY": "S&P 500", "QQQ": "Nasdaq", "EFA": "Europa/Japão", "EEM": "Emergentes", "TLT": "Obrigações 20 anos",
            "IEF": "Obrigações 10 anos", "GLD": "Ouro", "SLV": "Prata", "USO": "Petróleo", "DBC": "Matérias-primas",
            "DBA": "Agricultura", "UUP": "Dólar", "FXE": "Euro", "FXY": "Iene"}
CUSTO, ALUGUER, ALVO, MAXIMO, DIAS = 0.0005, 0.01, 0.15, 2.0, 252


def descarregar(ticker, anos=6):
    inicio = int(time.time()) - anos * 365 * 86400
    for tentativa in range(4):
        try:
            host = ["query1", "query2"][tentativa % 2]
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{ticker}?period1={inicio}&period2={int(time.time())}&interval=1d&events=div,split"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (escritorio-robos demo)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.loads(r.read())["chart"]["result"][0]
            break
        except Exception:
            if tentativa == 3:
                raise
            time.sleep(5 * (tentativa + 1))
    q, adj = j["indicators"]["quote"][0], j["indicators"]["adjclose"][0]["adjclose"]
    df = pd.DataFrame({"abre": q["open"], "max": q["high"], "min": q["low"], "bruto": q["close"], "fecha": adj},
                      index=pd.to_datetime(j["timestamp"], unit="s", utc=True).normalize()).dropna()
    f = df.fecha / df.bruto
    for c in ["abre", "max", "min"]:
        df[c] = df[c] * f
    return df.drop(columns="bruto")[~df.index.duplicated(keep="last")]


def sinal(nome, df, p):
    f = df.fecha
    if nome == "medias":
        return np.sign(f.rolling(p["rapida"]).mean() - f.rolling(p["lenta"]).mean())
    if nome == "momento":
        return np.sign(f.pct_change(p["janela"]))
    hi, lo = df["max"].rolling(p["entrada"]).max().shift(1), df["min"].rolling(p["entrada"]).min().shift(1)
    shi, slo = df["max"].rolling(p["saida"]).max().shift(1), df["min"].rolling(p["saida"]).min().shift(1)
    s, out = 0.0, []
    for c, a, b, x, y in zip(f, hi, lo, shi, slo):
        if c > a: s = 1.0
        elif c < b: s = -1.0
        elif s > 0 and c < y: s = 0.0
        elif s < 0 and c > x: s = 0.0
        out.append(s)
    return pd.Series(out, index=df.index)


def posicoes(nome, p, dados):
    """Posição decidida no fecho de cada dia (de -2 a 2) em cada mercado."""
    out = {}
    for t, df in dados.items():
        vol = df.fecha.pct_change().rolling(60).std() * np.sqrt(DIAS)
        out[t] = (sinal(nome, df, p) * (ALVO / vol).clip(upper=MAXIMO)).fillna(0.0)
    return pd.DataFrame(out)


def retornos(pos, dados, inicio=None, ao_vivo=True):
    """Retorno diário da carteira: executa na abertura seguinte; o último dia é marcado ao preço de fecho."""
    rets = {}
    for t, df in dados.items():
        e = pos[t].reindex(df.index).shift(1).fillna(0.0)
        if inicio is not None:
            e[df.index < inicio] = 0.0                                   # o demo começa sem posições
        ret = df.abre.shift(-1) / df.abre - 1
        if ao_vivo:
            ret.iloc[-1] = df.fecha.iloc[-1] / df.abre.iloc[-1] - 1
        rets[t] = e * ret - e.diff().abs().fillna(e.abs()) * CUSTO - e.clip(upper=0).abs() * ALUGUER / DIAS
    R = pd.DataFrame(rets).fillna(0.0)
    return R.mean(axis=1)


def carregar_todos(anos=6):
    dados = {}
    for t in MERCADOS:
        dados[t] = descarregar(t, anos)
        time.sleep(0.4)
    comum = sorted(set.intersection(*(set(d.index) for d in dados.values())))
    return {t: d.loc[comum] for t, d in dados.items()}


def main():
    desde = sys.argv[sys.argv.index("--desde") + 1] if "--desde" in sys.argv else None
    saida = calcular(desde)
    nome = "mundo.json" if not desde else f"mundo_desde_{desde}.json"
    (AQUI.parent / nome).write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    total = sum(x["valor"] for x in saida["robos"])
    print(f"{nome}: {len(saida['robos'])} robôs, último dia {saida['ultimo_dia']}, total {total:.2f} €")


def calcular(desde=None, dados=None):
    cfg = json.loads((AQUI / "mundo_equipa.json").read_text(encoding="utf-8"))
    dados = dados or carregar_todos()
    idx = next(iter(dados.values())).index
    inicio = pd.Timestamp(desde or cfg["inicio"], tz="UTC")
    capital = cfg["capital"] / len(cfg["robos"])
    robos = []
    for r in cfg["robos"]:
        pos = posicoes(r["est"], r["p"], dados)
        rr = retornos(pos, dados, inicio).loc[inicio:]
        fator = (1 + rr).cumprod()
        v = float(fator.iloc[-1]) if len(fator) else 1.0
        recente = (1 + retornos(pos, dados).iloc[-43:]).cumprod()
        agora = pos.iloc[-1]
        ops = []
        sinais = np.sign(pos.loc[:, :]).shift(1).fillna(0.0)            # posição em vigor em cada dia (sinal)
        sinais[sinais.index < inicio] = 0.0
        for t in MERCADOS:
            s, ant = sinais[t].loc[inicio:], 0.0
            for dia, x in s.items():
                if x != ant:
                    acao = "SAI" if x == 0 else ("COMPRA" if x > 0 else "SHORT")
                    ops.append({"t": int(dia.timestamp() * 1000), "acao": f"{acao} {MERCADOS[t]}", "preco": round(float(dados[t].abre.loc[dia]), 2)})
                ant = x
        robos.append({**{k: r[k] for k in ["nome", "letra", "cor", "equipa", "est", "p", "teste_por_ano", "teste_queda"]},
                      "capital": capital, "valor": capital * v, "pct": v - 1,
                      "curva": [[int(d.timestamp() * 1000), round(float(x), 6)] for d, x in fator.items()],
                      "recente": [round(float(x), 5) for x in recente],
                      "compra": [MERCADOS[t] for t in MERCADOS if agora[t] > 0.01],
                      "short": [MERCADOS[t] for t in MERCADOS if agora[t] < -0.01],
                      "exposicao": round(float(agora.abs().mean()), 3),
                      "ops": sorted(ops, key=lambda o: -o["t"])[:20]})
    mercados = {t: {"nome": MERCADOS[t], "preco": round(float(d.fecha.iloc[-1]), 2), "var_semana": round(float(d.fecha.iloc[-1] / d.fecha.iloc[-6] - 1), 4)} for t, d in dados.items()}
    saida = {"atualizado": int(time.time() * 1000), "ultimo_dia": idx[-1].strftime("%Y-%m-%d"), "inicio": inicio.strftime("%Y-%m-%d"),
             "simulacao": bool(desde), "capital": cfg["capital"], "robos": robos, "mercados": mercados}
    return saida


if __name__ == "__main__":
    main()
