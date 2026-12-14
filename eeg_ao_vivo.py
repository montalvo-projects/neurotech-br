"""
eeg_ao_vivo.py — Esqueleto funcional de uma interface cérebro-computador.

Dois modos:
  --simulado   gera sinal sintético (funciona hoje, sem hardware)
  --placa      lê de uma placa OpenBCI via BrainFlow (precisa do hardware)

O que ele faz: pega janelas de EEG, extrai características (CSP + potência por banda),
treina um classificador e decide em tempo real qual "intenção" o usuário está fazendo.

Uso:
    python eeg_ao_vivo.py --simulado --calibrar
    python eeg_ao_vivo.py --simulado --tempo-real

Isto é um esqueleto de estudo, não um dispositivo médico.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, field

import numpy as np

# ---------------------------------------------------------------- configuração

TAXA = 200            # Hz — Ganglion usa 200, Cyton 250
JANELA = 2.0          # segundos por decisão
SALTO = 0.25          # passo da janela deslizante (segundos)
BANDA = (8.0, 30.0)   # mu + beta: onde vive a imaginação motora
COMANDOS = ["esquerda", "direita", "parado"]


# ------------------------------------------------------------------- aquisição


class FonteSimulada:
    """Gera EEG sintético com ERD/ERS: 'esquerda' reduz potência no hemisfério direito."""

    def __init__(self, canais: int = 4, taxa: int = TAXA):
        self.canais = canais
        self.taxa = taxa
        self.intencao_atual = "parado"

    def ler(self, n: int) -> np.ndarray:
        """Devolve n amostras no formato (canais, n)."""
        t = np.arange(n) / self.taxa
        ruido = np.random.randn(self.canais, n) * 6.0

        # ritmo alfa/mu de fundo (~10 Hz)
        base = np.sin(2 * np.pi * 10 * t)[None, :] * 12.0
        sinal = ruido + base + np.random.randn(self.canais, 1) * 2

        # modulação por intenção: canais 0-1 = hemisfério esquerdo, 2-3 = direito
        if self.intencao_atual == "esquerda":
            sinal[2:, :] *= 0.55   # ERD à direita
        elif self.intencao_atual == "direita":
            sinal[:2, :] *= 0.55   # ERD à esquerda
        return sinal


class FontePlaca:
    """Leitura real. Requer: pip install brainflow"""

    def __init__(self, canais: int = 4, taxa: int = TAXA):
        try:
            from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
        except ImportError:
            sys.exit("Instale a biblioteca: pip install brainflow")
        self.canais = canais
        self.taxa = taxa
        self._BoardShim = BoardShim
        self._board = BoardShim(BoardIds.GANGLION_BOARD.value, BrainFlowInputParams())
        self._board.prepare_session()
        self._board.start_stream()
        self._eeg_canais = BoardShim.get_eeg_channels(BoardIds.GANGLION_BOARD.value)[:canais]

    def ler(self, n: int) -> np.ndarray:
        dados = self._board.get_current_board_data(n)
        if dados.shape[1] < n:
            dados = np.pad(dados, ((0, 0), (0, n - dados.shape[1])), mode="edge")
        return dados[self._eeg_canais, -n:]

    def fechar(self):
        self._board.stop_stream()
        self._board.release_session()


# ---------------------------------------------------------------- processamento


def filtro_passa_banda(sinal: np.ndarray, taxa: int, banda=BANDA) -> np.ndarray:
    """Filtro IIR de 4ª ordem (Butterworth) aplicado na faixa da imaginação motora."""
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, banda, btype="bandpass", fs=taxa, output="sos")
    return sosfiltfilt(sos, sinal, axis=-1)


def potencia_por_banda(sinal: np.ndarray, taxa: int) -> np.ndarray:
    """Densidade espectral por canal nas bandas mu (8-13) e beta (13-30)."""
    from scipy.signal import welch

    freqs, psd = welch(sinal, fs=taxa, nperseg=min(taxa, sinal.shape[-1]), axis=-1)
    faixas = [(8, 13), (13, 30)]
    saida = []
    for f_ini, f_fim in faixas:
        mask = (freqs >= f_ini) & (freqs <= f_fim)
        saida.append(np.log(psd[..., mask].mean(axis=-1) + 1e-12))
    return np.concatenate(saida)


def caracteristicas(janela: np.ndarray, taxa: int) -> np.ndarray:
    """
    Vetor de características de uma janela (canais, n).

    Duas famílias, de propósito:

    1. Potência absoluta por canal — o clássico. Mas ela muda de uma sessão para outra
       (eletrodo reposicionado, suor, impedância), e um classificador treinado hoje
       erra amanhã. É o problema número 1 de BCI na prática.

    2. Diferenças ENTRE canais (hemisfério esquerdo − direito). Ao subtrair, o ganho
       comum da sessão se cancela. É isso que sobrevive de um dia para o outro.

    A segunda família é a que faz o sistema continuar funcionando. Por isso as duas
    entram juntas: o modelo aprende a confiar na que é estável.
    """
    limpo = filtro_passa_banda(janela, taxa)
    absoluta = potencia_por_banda(limpo, taxa)          # 2 bandas × canais

    n_canais = limpo.shape[0]
    if n_canais >= 4:
        meio = n_canais // 2
        # média de cada hemisfério por banda, e a diferença entre eles
        esq = absoluta[:meio]      # banda 0, canais do hemisfério esquerdo
        dir_ = absoluta[meio:2 * meio]
        bandas_esq = absoluta.reshape(2, n_canais)[:, :meio].mean(axis=1)
        bandas_dir = absoluta.reshape(2, n_canais)[:, meio:].mean(axis=1)
        relativa = np.concatenate([bandas_esq - bandas_dir,
                                   bandas_dir - bandas_esq])
    else:
        relativa = np.zeros(4)

    return np.concatenate([absoluta, relativa])


# --------------------------------------------------------------- classificador


@dataclass
class Classificador:
    modelo: object = None
    treinado: bool = False

    def treinar(self, X: np.ndarray, y: np.ndarray):
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        # LDA é o clássico de BCI: rápido, funciona com poucos exemplos e não engana
        self.modelo = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
        self.modelo.fit(X, y)
        self.treinado = True
        return self.modelo.score(X, y)

    def prever(self, x: np.ndarray) -> str:
        if not self.treinado:
            return "sem-calibracao"
        return COMANDOS[int(self.modelo.predict(x.reshape(1, -1))[0])]


# ------------------------------------------------------------------- protocolo


@dataclass
class Protocolo:
    """Calibração guiada: pede cada intenção e grava as janelas rotuladas."""

    fonte: object
    taxa: int = TAXA
    X: list = field(default_factory=list)
    y: list = field(default_factory=list)

    def coletar(self, intencao: str, segundos: float = 4.0, mostrar=True):
        indice = COMANDOS.index(intencao)
        if hasattr(self.fonte, "intencao_atual"):
            self.fonte.intencao_atual = intencao

        n_janela = int(JANELA * self.taxa)
        n_salto = int(SALTO * self.taxa)
        n_total = int(segundos * self.taxa)
        buffer = self.fonte.ler(n_janela)
        coletadas = 0
        amostras_lidas = n_janela

        while amostras_lidas < n_total:
            novas = self.fonte.ler(n_salto)
            buffer = np.concatenate([buffer, novas], axis=1)[:, -n_janela:]
            self.X.append(caracteristicas(buffer, self.taxa))
            self.y.append(indice)
            coletadas += 1
            amostras_lidas += n_salto
        if mostrar:
            print(f"  {intencao:9s}: {coletadas} janelas gravadas")


def calibrar(fonte, segundos_por_classe: float = 4.0) -> Classificador:
    print("\n=== CALIBRAÇÃO ===")
    print("Quando aparecer a instrução, faça o movimento (ou imagine fazê-lo).\n")
    p = Protocolo(fonte=fonte)
    for intencao in COMANDOS:
        print(f"→ {intencao.upper()}  ({segundos_por_classe:.0f}s)")
        p.coletar(intencao, segundos_por_classe)
        time.sleep(0.4)

    X = np.array(p.X)
    y = np.array(p.y)
    print(f"\nExemplos: {X.shape[0]} | características por exemplo: {X.shape[1]}")

    clf = Classificador()
    acuracia_treino = clf.treinar(X, y)
    print(f"Acurácia no próprio treino: {acuracia_treino*100:.1f}%")
    print("(acurácia de treino é otimista — o que vale é o teste ao vivo)\n")
    return clf


def tempo_real(fonte, clf: Classificador, duracao: float = 20.0):
    print("=== TEMPO REAL ===")
    print("Tente cada comando e veja o que o sistema decide.\n")
    n_janela = int(JANELA * TAXA)
    n_salto = int(SALTO * TAXA)
    buffer = fonte.ler(n_janela)

    votos: list[str] = []
    inicio = time.time()
    try:
        while time.time() - inicio < duracao:
            buffer = np.concatenate([buffer, fonte.ler(n_salto)], axis=1)[:, -n_janela:]
            decisao = clf.prever(caracteristicas(buffer, TAXA))
            votos.append(decisao)
            # suaviza: só age quando 3 decisões seguidas concordam
            if len(votos) >= 3 and len(set(votos[-3:])) == 1:
                barra = {"esquerda": "◀◀◀", "direita": "▶▶▶", "parado": "···"}[decisao]
                print(f"\r  decisão: {decisao:9s} {barra}   ", end="", flush=True)
            time.sleep(SALTO)
    except KeyboardInterrupt:
        pass
    print("\n")

    if votos:
        from collections import Counter

        contagem = Counter(votos)
        total = len(votos)
        print("Distribuição das decisões:")
        for nome in COMANDOS:
            pct = contagem.get(nome, 0) / total * 100
            print(f"  {nome:9s} {pct:5.1f}%  {'█' * int(pct / 2)}")


# ------------------------------------------------------------------------ main


def main():
    ap = argparse.ArgumentParser(description="Esqueleto de BCI com EEG")
    grupo = ap.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--simulado", action="store_true", help="sinal sintético, sem hardware")
    grupo.add_argument("--placa", action="store_true", help="ler de uma OpenBCI")
    ap.add_argument("--calibrar", action="store_true", help="só calibra")
    ap.add_argument("--tempo-real", action="store_true", help="calibra e testa ao vivo")
    args = ap.parse_args()

    np.random.seed(42)
    fonte = FonteSimulada() if args.simulado else FontePlaca()

    try:
        clf = calibrar(fonte)
        if args.tempo_real:
            tempo_real(fonte, clf)
    finally:
        if hasattr(fonte, "fechar"):
            fonte.fechar()


if __name__ == "__main__":
    main()
