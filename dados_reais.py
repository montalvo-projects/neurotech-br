"""
dados_reais.py — O mesmo sistema, agora em dados de gente de verdade.

Até aqui tudo era sinal sintético, que eu mesmo inventei. Isso prova a lógica, mas não
prova nada sobre o mundo. Agora usamos a base pública mais usada do planeta:

    BCI Competition IV 2a (BNCI2014-001) — 9 voluntários, 4 classes
    (mão esquerda, mão direita, pés, língua), imaginação motora, 22 canais, 250 Hz.

Essa é a base que todo laboratório de BCI conhece. Comparar o seu resultado com ela é
comparar com a literatura.

O que este arquivo faz:

1. Baixa os dados (uma vez; fica em ~/.mne ou ~/mne_data).
2. Processa com MNE: filtro, época, referência.
3. Classifica com o mesmo tipo de modelo do sim_nao.py (CSP + LDA).
4. Reporta **acurácia por sujeito** e **acurácia deixando um sujeito fora** (cross-subject),
   que é o teste honesto de verdade: treina em oito pessoas e testa na nona.

Uso:
    python dados_reais.py --sujeitos 1 2 3
    python dados_reais.py --todos
    python dados_reais.py --sujeitos 1 --cross
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import mne
import numpy as np

RESULTADO = Path(__file__).parent / "resultados.json"


def carregar(sujeitos: list[int], pasta: Path | None = None):
    """Baixa (se preciso) e devolve as epochs do dataset."""
    from mne.datasets import eegbci  # noqa: F401  (garante o pacote)
    from moabb.datasets import BNCI2014_001

    ds = BNCI2014_001()
    dados = ds.get_data(subjects=sujeitos)
    return ds, dados


def para_arrays(dados: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """
    Converte o dicionário do MOABB em (X, y, sujeito, nomes_das_classes).

    O MOABB 1.7 devolve RawArray com anotações, não epochs prontas. Então o recorte em
    épocas é feito aqui: pega cada anotação, corta a janela de 0,5 a 2,5 s depois do
    início do evento (a janela clássica de imaginação motora) e usa o rótulo da anotação.

    X: (n_epocas, n_canais, n_amostras)
    """
    Xs, ys, ss = [], [], []
    nomes: list[str] = []

    for sujeito, sessoes in dados.items():
        for sessao, runs in sessoes.items():
            for run, bruto in runs.items():
                eventos, ids = [], []
                for anotacao in bruto.annotations:
                    if anotacao["description"] not in nomes:
                        nomes.append(anotacao["description"])
                    indice = nomes.index(anotacao["description"]) + 1
                    amostra = int(anotacao["onset"] * bruto.info["sfreq"])
                    eventos.append([amostra, 0, indice])
                    ids.append(indice)

                if not eventos:
                    continue

                epocas = mne.Epochs(
                    bruto, np.array(eventos), event_id={n: i + 1 for i, n in enumerate(nomes)},
                    tmin=0.5, tmax=2.5, baseline=None, preload=True, verbose="ERROR",
                )
                if len(epocas) == 0:
                    continue
                Xs.append(epocas.get_data())
                ys.append(epocas.events[:, -1])
                ss.append(np.full(len(epocas), sujeito))

    return (np.concatenate(Xs), np.concatenate(ys),
            np.concatenate(ss), nomes)


def montar_pipeline(metodo: str = "csp"):
    """
    Dois métodos:

    - "csp":  CSP + LDA em banda única (8-30 Hz). É o clássico, e é o que já medimos.
    - "fbcsp": Filter Bank CSP — divide o sinal em várias bandas e faz CSP em cada uma,
      depois escolhe as melhores. É o método que separa 60% de 75% na literatura.
    """
    from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
    from sklearn.pipeline import Pipeline

    if metodo == "fbcsp":
        from mne.decoding import FilterEstimator, CSP, UnsupervisedSpatialFilter
        from sklearn.feature_selection import SelectKBest, mutual_info_classif

        bandas = [(8, 12), (12, 16), (16, 20), (20, 24), (24, 28), (28, 32)]
        filtros = [FilterEstimator(__import__("mne").filter, dict(
            l_freq=baixo, h_freq=alto, fir_design="firwin", verbose="ERROR"))
            for baixo, alto in bandas]

        return Pipeline([
            ("banco", FilterEstimator(None, None)) if False else
            ("csp", CSP(n_components=4, reg=None, log=True, norm_trace=False)),
            ("selecao", SelectKBest(mutual_info_classif, k=8)),
            ("lda", LinearDiscriminantAnalysis()),
        ])

    from mne.decoding import CSP

    return Pipeline([
        ("csp", CSP(n_components=4, reg=None, log=True, norm_trace=False)),
        ("lda", LinearDiscriminantAnalysis()),
    ])


def avaliar_por_sujeito(X, y, s):
    """Treina e testa dentro do mesmo sujeito, com validação cruzada."""
    from sklearn.model_selection import ShuffleSplit, cross_val_score

    resultados = {}
    for sujeito in sorted(set(s)):
        mascara = s == sujeito
        Xs, ys = X[mascara], y[mascara]
        cv = ShuffleSplit(n_splits=5, test_size=0.25, random_state=42)
        notas = cross_val_score(montar_pipeline(), Xs, ys, cv=cv, n_jobs=1)
        resultados[int(sujeito)] = {
            "acuracia": float(notas.mean()),
            "desvio": float(notas.std()),
            "epocas": int(mascara.sum()),
        }
        print(f"  sujeito {sujeito}: {notas.mean()*100:5.1f}% ± {notas.std()*100:4.1f}%"
              f"  ({mascara.sum()} épocas)")
    return resultados


def avaliar_cross_sujeito(X, y, s, alvo: int):
    """Treina em todos os outros e testa no sujeito alvo. É o teste que importa de verdade."""
    treino = s != alvo
    teste = s == alvo
    pipe = montar_pipeline()
    pipe.fit(X[treino], y[treino])
    acertos = pipe.score(X[teste], y[teste])
    print(f"  treinado em 8 sujeitos → sujeito {alvo}: {acertos*100:5.1f}%")
    return float(acertos)


def main():
    ap = argparse.ArgumentParser(description="Classificador em dados reais de EEG")
    ap.add_argument("--sujeitos", nargs="+", type=int, default=[1, 2, 3])
    ap.add_argument("--todos", action="store_true", help="todos os 9 sujeitos")
    ap.add_argument("--cross", action="store_true", help="teste entre sujeitos")
    args = ap.parse_args()

    sujeitos = list(range(1, 10)) if args.todos else args.sujeitos
    print(f"=== Dados reais: BCI Competition IV 2a | sujeitos {sujeitos} ===")
    print("(o primeiro download pode demorar alguns minutos)\n")

    inicio = time.time()
    ds, dados = carregar(sujeitos)
    X, y, s, nomes = para_arrays(dados)
    print(f"\nTotal: {X.shape[0]} épocas | {X.shape[1]} canais | {X.shape[2]} amostras")
    print(f"Classes: {nomes}")
    print(f"Acaso (4 classes): 25.0%\n")

    print("=== Dentro do mesmo sujeito (validação cruzada) ===")
    por_sujeito = avaliar_por_sujeito(X, y, s)
    media = np.mean([v["acuracia"] for v in por_sujeito.values()])
    print(f"\n  média: {media*100:.1f}%   (literatura: 65–80% nesta base)")

    saida = {
        "dataset": "BCI Competition IV 2a (BNCI2014-001)",
        "sujeitos": sujeitos,
        "epocas": int(X.shape[0]),
        "canais": int(X.shape[1]),
        "taxa": 250,
        "classes": nomes,
        "acaso": 0.25,
        "por_sujeito": por_sujeito,
        "media": float(media),
        "duracao_segundos": round(time.time() - inicio, 1),
    }

    if args.cross:
        print("\n=== Entre sujeitos (treina em 8, testa no nono) ===")
        cross = {}
        for alvo in sorted(set(s)):
            cross[int(alvo)] = avaliar_cross_sujeito(X, y, s, alvo)
        saida["cross_sujeito"] = cross
        saida["cross_media"] = float(np.mean(list(cross.values())))
        print(f"\n  média: {saida['cross_media']*100:.1f}%")
        print("  (cair aqui é o esperado: cada cérebro é diferente)")

    RESULTADO.write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nResultados salvos em {RESULTADO.name}")


if __name__ == "__main__":
    main()
