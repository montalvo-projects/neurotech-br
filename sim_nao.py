"""
sim_nao.py — A primeira versão que funciona de verdade.

Duas intenções: CONFIRMAR e DESCARTAR. É o caso mais robusto de BCI e resolve o problema
mais urgente de quem tem paralisia grave: responder sim ou não com confiança.

O que este arquivo faz diferente do esqueleto:

1. **Diz "não sei".** Toda decisão vem com um nível de confiança. Abaixo do limite, ele recusa
   decidir em vez de chutar. Um sistema que decide sempre é perigoso para quem depende dele.

2. **Testa honestamente.** Separa calibração e teste em sessões diferentes, com ruído diferente,
   e reporta a matriz de confusão. Nada de acurácia de treino como resultado.

3. **Usa características que sobrevivem entre sessões** (diferenças entre canais), que foi o que
   salvou o sistema no esqueleto.

Uso:
    python sim_nao.py --simulado
    python sim_nao.py --placa            # com uma OpenBCI conectada
    python sim_nao.py --simulado --vivo   # teste interativo no terminal
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

TAXA = 200
JANELA = 2.0
SALTO = 0.25
BANDA = (8.0, 30.0)
CLASSES = ["confirmar", "descartar"]
LIMIAR_RECUSA_AUTO = True   # o limiar vem da calibração, não é fixo


# ------------------------------------------------------------------ aquisição


class FonteSimulada:
    """
    Sinal sintético com assimetria hemisférica: 'confirmar' reduz a potência no hemisfério
    direito (como imaginar a mão direita), 'descartar' no esquerdo.
    """

    def __init__(self, canais: int = 4, taxa: int = TAXA, forca: float = 0.7, ruido: float = 8.0):
        self.canais, self.taxa = canais, taxa
        self.forca, self.ruido = forca, ruido
        self.intencao_atual = "parado"

    def ler(self, n: int) -> np.ndarray:
        t = np.arange(n) / self.taxa
        sinal = np.random.randn(self.canais, n) * self.ruido
        sinal += np.sin(2 * np.pi * 10 * t)[None, :] * 10.0
        if self.intencao_atual == "confirmar":
            sinal[2:, :] *= self.forca
        elif self.intencao_atual == "descartar":
            sinal[:2, :] *= self.forca
        return sinal


class FontePlaca:
    """Leitura real via BrainFlow (pip install brainflow)."""

    def __init__(self, canais: int = 4, taxa: int = TAXA):
        try:
            from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
        except ImportError:
            sys.exit("Instale a biblioteca: pip install brainflow")
        self.canais, self.taxa = canais, taxa
        self._BoardShim = BoardShim
        self._board = BoardShim(BoardIds.GANGLION_BOARD.value, BrainFlowInputParams())
        self._board.prepare_session()
        self._board.start_stream()
        self._eeg = BoardShim.get_eeg_channels(BoardIds.GANGLION_BOARD.value)[:canais]

    def ler(self, n: int) -> np.ndarray:
        dados = self._board.get_current_board_data(n)
        if dados.shape[1] < n:
            dados = np.pad(dados, ((0, 0), (0, n - dados.shape[1])), mode="edge")
        return dados[self._eeg, -n:]

    def fechar(self):
        self._board.stop_stream()
        self._board.release_session()


# --------------------------------------------------------------- processamento


def filtro(sinal: np.ndarray, taxa: int, banda=BANDA) -> np.ndarray:
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, banda, btype="bandpass", fs=taxa, output="sos")
    return sosfiltfilt(sos, sinal, axis=-1)


def caracteristicas(janela: np.ndarray, taxa: int) -> np.ndarray:
    """
    Duas famílias: potência absoluta (boa dentro da sessão) e diferença entre hemisférios
    (a que sobrevive de uma sessão para outra, porque o ganho comum se cancela).
    """
    from scipy.signal import welch

    limpo = filtro(janela, taxa)
    freqs, psd = welch(limpo, fs=taxa, nperseg=min(taxa, limpo.shape[-1]), axis=-1)

    pot = []
    for f_ini, f_fim in [(8, 13), (13, 30)]:
        mask = (freqs >= f_ini) & (freqs <= f_fim)
        pot.append(np.log(psd[..., mask].mean(axis=-1) + 1e-12))
    absoluta = np.concatenate(pot)

    n = limpo.shape[0]
    meio = n // 2
    if n >= 4:
        por_banda = absoluta.reshape(2, n)
        esq = por_banda[:, :meio].mean(axis=1)
        dir_ = por_banda[:, meio:].mean(axis=1)
        relativa = np.concatenate([esq - dir_, dir_ - esq])
    else:
        relativa = np.zeros(4)

    return np.concatenate([absoluta, relativa])


# ---------------------------------------------------------------- classificação


@dataclass
class Decisao:
    classe: str
    confianca: float
    limiar: float = 0.0

    @property
    def util(self) -> bool:
        return self.confianca >= self.limiar

    def __str__(self) -> str:
        if not self.util:
            return f"não sei (confiança {self.confianca:.2f} < {self.limiar:.2f})"
        return f"{self.classe} (confiança {self.confianca:.2f})"


@dataclass
class Classificador:
    """
    Classificador com recusa honesta.

    **Por que não usar predict_proba:** testei. O LDA em duas classes satura — em quase toda
    janela ele devolve 0% ou 100%, inclusive em sinal que é ruído puro. A probabilidade dele
    não mede confiança nenhuma; mede só o quanto o ponto está longe do limiar, e longe do
    limiar ele fica sempre.

    **O que mede confiança de verdade:** a posição no espaço de características, comparada com
    onde as classes realmente ficam. Se a janela está perto do centróide de uma classe e longe
    do da outra, há confiança. Se está no meio das duas, é chute.

    O limiar de recusa não é um número escolhido a dedo: ele vem da própria calibração —
    metade da razão mediana observada quando o sinal estava bom.
    """

    modelo: object = None
    limiar: float = 0.0
    _centroides: object = None

    def treinar(self, X: np.ndarray, y: np.ndarray):
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        self.modelo = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
        self.modelo.fit(X, y)

        escalonador, lda = self.modelo[0], self.modelo[1]
        self._centroides = np.array([escalonador.transform(c.reshape(1, -1))[0]
                                     for c in lda.means_])

        razoes = [self._razao(x) for x in X]
        self.limiar = float(np.median(razoes) * 0.5)
        return self

    def _razao(self, x: np.ndarray) -> float:
        """0 = no meio das duas classes (chute). Perto de 1 = colado no centróide."""
        z = self.modelo[0].transform(x.reshape(1, -1))[0]
        dist = np.linalg.norm(self._centroides - z, axis=1)
        mais_perto = int(np.argmin(dist))
        outra = dist[1 - mais_perto]
        return float(np.clip((outra - dist[mais_perto]) / (outra + 1e-9), 0.0, 1.0))

    def decidir(self, x: np.ndarray) -> Decisao:
        z = self.modelo[0].transform(x.reshape(1, -1))
        indice = int(self.modelo[1].predict(z)[0])
        return Decisao(CLASSES[indice], self._razao(x), self.limiar)


# ------------------------------------------------------------------ protocolo


@dataclass
class Protocolo:
    fonte: object
    taxa: int = TAXA
    X: list = field(default_factory=list)
    y: list = field(default_factory=list)

    def coletar(self, intencao: str, segundos: float = 6.0, mostrar: bool = True) -> int:
        if hasattr(self.fonte, "intencao_atual"):
            self.fonte.intencao_atual = intencao
        n_janela, n_salto = int(JANELA * self.taxa), int(SALTO * self.taxa)
        n_total = int(segundos * self.taxa)

        buffer = self.fonte.ler(n_janela)
        lidas, coletadas = n_janela, 0
        while lidas < n_total:
            buffer = np.concatenate([buffer, self.fonte.ler(n_salto)], axis=1)[:, -n_janela:]
            self.X.append(caracteristicas(buffer, self.taxa))
            self.y.append(CLASSES.index(intencao))
            coletadas += 1
            lidas += n_salto
        if mostrar:
            print(f"  {intencao:10s} → {coletadas} janelas")
        return coletadas


def calibrar(fonte, segundos: float = 6.0) -> Classificador:
    print("\n=== CALIBRAÇÃO (sessão 1) ===")
    print("Quando aparecer a instrução, faça o movimento — ou só imagine fazê-lo.\n")
    p = Protocolo(fonte=fonte)
    for intencao in CLASSES:
        print(f"→ {intencao.upper()}  ({segundos:.0f}s)")
        p.coletar(intencao, segundos)
        time.sleep(0.3)
    X, y = np.array(p.X), np.array(p.y)
    print(f"\nExemplos: {X.shape[0]} | características: {X.shape[1]}")
    return Classificador().treinar(X, y)


def testar(clf: Classificador, fonte, segundos: float = 6.0):
    """Teste em sessão nova. Este é o único número que importa."""
    print("\n=== TESTE (sessão 2, dados novos) ===")
    p = Protocolo(fonte=fonte)
    for intencao in CLASSES:
        print(f"→ {intencao.upper()}  ({segundos:.0f}s)")
        p.coletar(intencao, segundos)
        time.sleep(0.3)

    X, y = np.array(p.X), np.array(p.y)
    acertos = recusas = 0
    confusao = np.zeros((2, 2), dtype=int)

    for linha, rotulo in zip(X, y):
        d = clf.decidir(linha)
        if not d.util:
            recusas += 1
            continue
        previsto = CLASSES.index(d.classe)
        confusao[rotulo][previsto] += 1
        acertos += (previsto == rotulo)

    respondidas = len(y) - recusas
    print(f"\nJanelas testadas: {len(y)}")
    print(f"Recusou responder: {recusas} ({recusas/len(y)*100:.0f}%)")
    print(f"Respondidas: {respondidas}")
    if respondidas:
        print(f"Acerto entre as respondidas: {acertos/respondidas*100:.1f}%")
        print(f"Acerto no total (incluindo recusas): {acertos/len(y)*100:.1f}%")
    print("\nMatriz de confusão (linha = real, coluna = decidido):")
    print(f"              {'confirmar':>10s} {'descartar':>10s}")
    for i, nome in enumerate(CLASSES):
        print(f"  {nome:10s} {confusao[i][0]:10d} {confusao[i][1]:10d}")
    print("\nAcurácia é o número do meio: quanto ele acerta quando decide.")
    print("Recusa alta com acurácia alta é BOM: significa que ele sabe quando não sabe.")
    return acertos, respondidas, len(y)


def vivo(clf: Classificador, fonte, duracao: float = 30.0):
    print("\n=== AO VIVO ===")
    print("Tente confirmar e descartar. Ele só fala quando tem confiança.\n")
    n_janela, n_salto = int(JANELA * TAXA), int(SALTO * TAXA)
    buffer = fonte.ler(n_janela)
    historico: list[Decisao] = []
    inicio = time.time()
    try:
        while time.time() - inicio < duracao:
            buffer = np.concatenate([buffer, fonte.ler(n_salto)], axis=1)[:, -n_janela:]
            historico.append(clf.decidir(caracteristicas(buffer, TAXA)))
            # 3 janelas seguidas com confiança suficiente e concordando
            if len(historico) >= 3:
                ultimas = historico[-3:]
                nomes = [d.classe for d in ultimas]
                if all(d.util for d in ultimas) and len(set(nomes)) == 1:
                    media = np.mean([d.confianca for d in ultimas])
                    print(f"\r  → {nomes[0].upper():10s} (confiança média {media:.2f})   ",
                          end="", flush=True)
            time.sleep(SALTO)
    except KeyboardInterrupt:
        pass
    print("\n")
    uteis = [d for d in historico if d.util]
    print(f"Decisões tomadas: {len(uteis)} de {len(historico)} janelas "
          f"({len(uteis)/max(1,len(historico))*100:.0f}%)")
    if uteis:
        contagem = Counter(d.classe for d in uteis)
        for nome in CLASSES:
            print(f"  {nome:10s} {contagem.get(nome, 0):3d}")


# ----------------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description="BCI sim/não, com recusa honesta")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--simulado", action="store_true")
    g.add_argument("--placa", action="store_true")
    ap.add_argument("--vivo", action="store_true", help="teste interativo no terminal")
    ap.add_argument("--ruido-teste", type=float, default=9.0,
                    help="ruído da sessão de teste (só no modo simulado)")
    ap.add_argument("--segundos", type=float, default=6.0, help="duração de cada classe")
    args = ap.parse_args()

    np.random.seed(11)
    if args.simulado:
        fonte_cal = FonteSimulada(ruido=8.0)
        fonte_teste = FonteSimulada(ruido=args.ruido_teste)
    else:
        fonte_cal = FontePlaca()
        fonte_teste = fonte_cal

    try:
        clf = calibrar(fonte_cal, args.segundos)
        testar(clf, fonte_teste, args.segundos)
        if args.vivo:
            vivo(clf, fonte_teste)
    finally:
        for f in {id(fonte_cal): fonte_cal, id(fonte_teste): fonte_teste}.values():
            if hasattr(f, "fechar"):
                f.fechar()


if __name__ == "__main__":
    main()
