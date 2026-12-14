"""
fbcsp.py — O salto de método: Filter Bank CSP.

O CSP simples aplica um filtro único (8–30 Hz) e procura as direções espaciais que melhor
separam as classes. Mas cada pessoa responde em uma faixa diferente do espectro — uns em
12 Hz, outros em 20 Hz. Um filtro único desperdiça isso.

FBCSP resolve dividindo o sinal em várias bandas, fazendo CSP em cada uma e juntando as
características de todas. É o método de referência da área desde 2008 (Ang et al.) e é o
que costuma separar 60% de 75% na BCI IV 2a.

Este arquivo compara os dois métodos no MESMO sujeito, com a MESMA validação cruzada, para
a diferença ser real e não sorte de uma rodada.

Uso:
    python fbcsp.py --sujeitos 1 2 3
"""

from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import mne
import numpy as np

warnings.filterwarnings("ignore")

RESULTADO = Path(__file__).parent / "fbcsp_resultado.json"
BANDAS = [(8, 12), (12, 16), (16, 20), (20, 24), (24, 28), (28, 32)]


def carregar_sujeito(sujeito: int):
    """Devolve (X, y) de um sujeito, com as épocas recortadas na janela clássica."""
    from moabb.datasets import BNCI2014_001

    ds = BNCI2014_001()
    dados = ds.get_data(subjects=[sujeito])

    Xs, ys = [], []
    nomes: list[str] = []
    for sessoes in dados.values():
        for runs in sessoes.values():
            for bruto in runs.values():
                eventos = []
                for anotacao in bruto.annotations:
                    if anotacao["description"] not in nomes:
                        nomes.append(anotacao["description"])
                    indice = nomes.index(anotacao["description"]) + 1
                    eventos.append([int(anotacao["onset"] * bruto.info["sfreq"]), 0, indice])
                if not eventos:
                    continue
                epocas = mne.Epochs(
                    bruto, np.array(eventos),
                    event_id={n: i + 1 for i, n in enumerate(nomes)},
                    tmin=0.5, tmax=2.5, baseline=None, preload=True, verbose="ERROR",
                )
                if len(epocas) == 0:
                    continue
                Xs.append(epocas.get_data())
                ys.append(epocas.events[:, -1])
    return np.concatenate(Xs), np.concatenate(ys), nomes


def extrair_fbcsp(X: np.ndarray, y: np.ndarray, taxa: float = 250.0):
    """
    Características FBCSP: CSP em cada banda, características logarítmicas de todas juntas.
    É feito por dentro do cross-validation quando possível; aqui, para comparar de forma
    justa, aplicamos dentro de cada dobra (ver avaliar()).
    """
    raise NotImplementedError("usar dentro do pipeline em avaliar()")


def montar_pipeline(metodo: str):
    from mne.decoding import CSP
    from sklearn.base import BaseEstimator, TransformerMixin
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.feature_selection import SelectKBest, mutual_info_classif
    from sklearn.pipeline import Pipeline

    class BancoDeFiltros(BaseEstimator, TransformerMixin):
        """Aplica CSP em cada banda e concatena as características. É o FBCSP."""

        def __init__(self, bandas=BANDAS, n_componentes=4, taxa=250.0):
            self.bandas, self.n_componentes, self.taxa = bandas, n_componentes, taxa

        def fit(self, X, y):
            self.csps_ = []
            for baixo, alto in self.bandas:
                filtrado = mne.filter.filter_data(
                    X.copy(), self.taxa, baixo, alto, verbose="ERROR")
                csp = CSP(n_components=self.n_componentes, reg=None, log=True,
                          norm_trace=False)
                csp.fit(filtrado, y)
                self.csps_.append(csp)
            return self

        def transform(self, X):
            partes = []
            for (baixo, alto), csp in zip(self.bandas, self.csps_):
                filtrado = mne.filter.filter_data(
                    X.copy(), self.taxa, baixo, alto, verbose="ERROR")
                partes.append(csp.transform(filtrado))
            return np.concatenate(partes, axis=1)

    if metodo == "fbcsp":
        return Pipeline([
            ("fbcsp", BancoDeFiltros()),
            ("selecao", SelectKBest(mutual_info_classif, k=8)),
            ("lda", LinearDiscriminantAnalysis()),
        ])

    return Pipeline([
        ("csp", CSP(n_components=4, reg=None, log=True, norm_trace=False)),
        ("lda", LinearDiscriminantAnalysis()),
    ])


def avaliar(X, y, metodo: str):
    from sklearn.model_selection import ShuffleSplit, cross_val_score

    cv = ShuffleSplit(n_splits=5, test_size=0.25, random_state=42)
    notas = cross_val_score(montar_pipeline(metodo), X, y, cv=cv, n_jobs=1)
    return float(notas.mean()), float(notas.std())


def main():
    ap = argparse.ArgumentParser(description="CSP simples vs Filter Bank CSP")
    ap.add_argument("--sujeitos", nargs="+", type=int, default=[1, 2, 3])
    args = ap.parse_args()

    print("=== CSP simples vs FBCSP | dados reais BCI IV 2a ===")
    print("(acaso = 25%)\n")

    saida = {"sujeitos": {}, "bandas": BANDAS}
    for sujeito in args.sujeitos:
        print(f"--- sujeito {sujeito} ---")
        X, y, nomes = carregar_sujeito(sujeito)
        m_csp, d_csp = avaliar(X, y, "csp")
        print(f"  CSP simples: {m_csp*100:5.1f}% ± {d_csp*100:.1f}%")
        m_fb, d_fb = avaliar(X, y, "fbcsp")
        print(f"  FBCSP:       {m_fb*100:5.1f}% ± {d_fb*100:.1f}%")
        ganho = (m_fb - m_csp) * 100
        print(f"  ganho:       {ganho:+5.1f} pontos\n")
        saida["sujeitos"][sujeito] = {
            "csp": round(m_csp, 4), "csp_desvio": round(d_csp, 4),
            "fbcsp": round(m_fb, 4), "fbcsp_desvio": round(d_fb, 4),
            "ganho_pontos": round(ganho, 2), "epocas": int(len(y)),
        }

    sujeitos = saida["sujeitos"].values()
    media_csp = np.mean([v["csp"] for v in sujeitos])
    media_fb = np.mean([v["fbcsp"] for v in sujeitos])
    saida["media_csp"], saida["media_fbcsp"] = float(media_csp), float(media_fb)
    print(f"=== MÉDIA: CSP {media_csp*100:.1f}% → FBCSP {media_fb*100:.1f}% "
          f"({(media_fb-media_csp)*100:+.1f} pontos) ===")

    RESULTADO.write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSalvo em {RESULTADO.name}")


if __name__ == "__main__":
    main()
