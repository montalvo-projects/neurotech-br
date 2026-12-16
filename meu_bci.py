"""
meu_bci.py — Seu sistema pessoal de controle por imaginação motora.

Diferente dos arquivos anteriores, este não é um experimento: é o programa que você usa
todo dia. Ele guarda a sua calibração, lembra de cada sessão, mede a qualidade do sinal e
só age quando tem certeza.

O que ele faz:

  calibrar   Guia você por uma sessão de calibração, grava os dados e treina o modelo.
  testar     Testa o modelo guardado numa sessão NOVA. Este é o número que vale.
  usar       Modo ao vivo: seu comando executa uma ação no computador.
  sessoes    Lista o histórico de sessões e a qualidade de cada uma.
  relatorio  Mostra a evolução: o modelo está melhorando ou piorando?

Cada sessão é gravada em disco com data, hora, qualidade e o modelo resultante. Nada se
perde, e você consegue provar que o número de hoje é real.

Uso:
    python meu_bci.py calibrar --simulado
    python meu_bci.py testar   --simulado
    python meu_bci.py usar     --simulado --acao pausar
    python meu_bci.py sessoes
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

# ============================================================== configuração pessoal
# Estes são os números do SEU sistema. Comece com dois comandos.

PASTA = Path(__file__).parent / "meu_bci"
ARQUIVO_MODELO = PASTA / "modelo.pkl"
ARQUIVO_SESSOES = PASTA / "sessoes.json"

TAXA = 200
JANELA = 2.0
SALTO = 0.25
BANDA = (8.0, 30.0)
COMANDOS = ["esquerda", "direita"]      # os seus dois comandos
MIN_EPOCAS = 20                          # abaixo disso, a sessão não presta


# ============================================================== aquisição de sinal


class FonteSimulada:
    """Sinal sintético, para testar o sistema sem a placa."""

    def __init__(self, canais=4, taxa=TAXA, forca=0.7, ruido=8.0):
        self.canais, self.taxa = canais, taxa
        self.forca, self.ruido = forca, ruido
        self.intencao_atual = None

    def ler(self, n):
        t = np.arange(n) / self.taxa
        sinal = np.random.randn(self.canais, n) * self.ruido
        sinal += np.sin(2 * np.pi * 10 * t)[None, :] * 10.0
        if self.intencao_atual == COMANDOS[0]:
            sinal[2:, :] *= self.forca
        elif self.intencao_atual == COMANDOS[1]:
            sinal[:2, :] *= self.forca
        return sinal

    def qualidade(self):
        return 1.0

    def fechar(self):
        pass


class FontePlaca:
    """OpenBCI Ganglion via BrainFlow. É esta que você usa de verdade."""

    def __init__(self, canais=4, taxa=TAXA):
        try:
            from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds
        except ImportError:
            sys.exit("Instale: pip install brainflow")
        self.canais, self.taxa = canais, taxa
        self._board = BoardShim(BoardIds.GANGLION_BOARD.value, BrainFlowInputParams())
        self._board.prepare_session()
        self._board.start_stream()
        self._eeg = BoardShim.get_eeg_channels(BoardIds.GANGLION_BOARD.value)[:canais]

    def ler(self, n):
        dados = self._board.get_current_board_data(n)
        if dados.shape[1] < n:
            dados = np.pad(dados, ((0, 0), (0, n - dados.shape[1])), mode="edge")
        return dados[self._eeg, -n:]

    def qualidade(self):
        """
        Mede a qualidade do sinal: quanto de ruído de rede (50/60 Hz) e quanto de amplitude
        absurda. Retorna 0 a 1. É o número que diz se vale gravar.
        """
        amostra = self.ler(int(2 * self.taxa))
        amplitude = np.abs(amostra).mean()
        if amplitude > 500 or amplitude < 0.5:
            return 0.0
        from scipy.signal import welch
        freqs, psd = welch(amostra, fs=self.taxa, nperseg=min(256, amostra.shape[1]), axis=-1)
        rede = (freqs >= 48) & (freqs <= 52)
        total = psd.mean()
        razao_rede = psd[..., rede].mean() / (total + 1e-12)
        return float(np.clip(1.0 - razao_rede * 3, 0.0, 1.0))

    def fechar(self):
        self._board.stop_stream()
        self._board.release_session()


# ============================================================== processamento


def filtro(sinal, taxa, banda=BANDA):
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, banda, btype="bandpass", fs=taxa, output="sos")
    return sosfiltfilt(sos, sinal, axis=-1)


def caracteristicas(janela, taxa):
    """
    As características que sobrevivem entre sessões: potência por canal nas duas bandas,
    mais a diferença entre hemisférios (que cancela o ganho da sessão).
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


# ============================================================== modelo pessoal


class ModeloPessoal:
    """O classificador + o limiar de recusa, guardados juntos."""

    def __init__(self, modelo=None, limiar=0.0):
        self.modelo = modelo
        self.limiar = limiar

    def treinar(self, X, y):
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        self.modelo = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis())
        self.modelo.fit(X, y)
        escalonador, lda = self.modelo[0], self.modelo[1]
        self._centroides = np.array(
            [escalonador.transform(c.reshape(1, -1))[0] for c in lda.means_])
        razoes = [self._razao(x) for x in X]
        self.limiar = float(np.median(razoes) * 0.5)
        return self

    def _razao(self, x):
        z = self.modelo[0].transform(x.reshape(1, -1))[0]
        dist = np.linalg.norm(self._centroides - z, axis=1)
        perto = int(np.argmin(dist))
        outra = dist[1 - perto]
        return float(np.clip((outra - dist[perto]) / (outra + 1e-9), 0, 1))

    def decidir(self, x):
        """Devolve (comando, confiança) ou (None, confiança) se não tiver certeza."""
        z = self.modelo[0].transform(x.reshape(1, -1))
        indice = int(self.modelo[1].predict(z)[0])
        conf = self._razao(x)
        return (COMANDOS[indice] if conf >= self.limiar else None), conf

    def salvar(self, caminho=ARQUIVO_MODELO):
        import pickle

        PASTA.mkdir(exist_ok=True)
        with open(caminho, "wb") as f:
            pickle.dump({"modelo": self.modelo, "limiar": self.limiar,
                         "centroides": self._centroides,
                         "comandos": COMANDOS, "criado": datetime.now().isoformat()}, f)

    @classmethod
    def carregar(cls, caminho=ARQUIVO_MODELO):
        import pickle

        if not Path(caminho).exists():
            sys.exit("Nenhum modelo treinado. Rode: python meu_bci.py calibrar")
        with open(caminho, "rb") as f:
            d = pickle.load(f)
        m = cls(d["modelo"], d["limiar"])
        m._centroides = d["centroides"]
        return m


# ============================================================== sessões


def registrar_sessao(tipo, acuracia=None, epocas=0, qualidade=0.0, obs=""):
    PASTA.mkdir(exist_ok=True)
    historico = json.loads(ARQUIVO_SESSOES.read_text(encoding="utf-8")) \
        if ARQUIVO_SESSOES.exists() else []
    historico.append({
        "data": datetime.now().isoformat(timespec="minutes"),
        "tipo": tipo,
        "acuracia": round(acuracia, 4) if acuracia is not None else None,
        "epocas": epocas,
        "qualidade": round(qualidade, 2),
        "observacao": obs,
    })
    ARQUIVO_SESSOES.write_text(json.dumps(historico, indent=2, ensure_ascii=False),
                               encoding="utf-8")


# ============================================================== protocolo


def coletar(fonte, comando, segundos, com_pausa=True):
    """Grava janelas de uma intenção. Devolve (X, y, qualidade média)."""
    if hasattr(fonte, "intencao_atual"):
        fonte.intencao_atual = comando
    n_janela, n_salto = int(JANELA * TAXA), int(SALTO * TAXA)
    n_total = int(segundos * TAXA)

    buffer = fonte.ler(n_janela)
    X, y, qualidades = [], [], []
    lidas = n_janela
    while lidas < n_total:
        buffer = np.concatenate([buffer, fonte.ler(n_salto)], axis=1)[:, -n_janela:]
        X.append(caracteristicas(buffer, TAXA))
        y.append(COMANDOS.index(comando))
        qualidades.append(fonte.qualidade())
        lidas += n_salto
        if com_pausa:
            time.sleep(SALTO)
    return np.array(X), np.array(y), float(np.mean(qualidades)) if qualidades else 0.0


def calibrar(fonte, segundos=20.0):
    print("\n" + "=" * 60)
    print(" CALIBRAÇÃO")
    print("=" * 60)
    print(f"Você vai imaginar dois movimentos, {segundos:.0f} segundos cada.")
    print("Não force: imagine como se estivesse fazendo, sem mexer o corpo.")
    print("Se cansar, pare. Cansaço estraga o sinal mais que qualquer coisa.\n")
    input("Pressione ENTER quando estiver pronto... ")

    Xs, ys, qs = [], [], []
    for comando in COMANDOS:
        print(f"\n→ Imagine a {comando.upper()} por {segundos:.0f}s")
        for i in range(3, 0, -1):
            print(f"   começa em {i}...", end="\r")
            time.sleep(1)
        print("   AGORA!           ")
        X, y, q = coletar(fonte, comando, segundos)
        Xs.append(X); ys.append(y); qs.append(q)
        print(f"   {len(X)} janelas | qualidade do sinal: {q*100:.0f}%")

    X = np.concatenate(Xs); y = np.concatenate(ys)
    q = float(np.mean(qs))

    if len(X) < MIN_EPOCAS:
        print(f"\nPoucos dados ({len(X)} janelas, mínimo {MIN_EPOCAS}). Repita a calibração.")
        registrar_sessao("calibracao-falhou", epocas=len(X), qualidade=q,
                         obs="dados insuficientes")
        return None

    if q < 0.4:
        print(f"\nATENÇÃO: qualidade do sinal em {q*100:.0f}%. Verifique o contato dos")
        print("eletrodos e o gel antes de continuar. Um modelo treinado assim não vale.\n")

    from sklearn.model_selection import cross_val_score, StratifiedKFold

    modelo = ModeloPessoal().treinar(X, y)
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    notas = cross_val_score(modelo.modelo, X, y, cv=cv)
    acuracia = float(notas.mean())

    print(f"\n{'='*60}")
    print(f" Acurácia (validação cruzada): {acuracia*100:.1f}%  (acaso: 50%)")
    print(f" Limiar de recusa: {modelo.limiar:.2f}")
    print(f"{'='*60}")
    print("\nATENÇÃO: este número é dentro da mesma sessão. Ele é OTIMISTA.")
    print("O número que vale é o do comando 'testar', em outro dia.\n")

    modelo.salvar()
    registrar_sessao("calibracao", acuracia=acuracia, epocas=len(X), qualidade=q)
    print(f"Modelo salvo em {ARQUIVO_MODELO}")
    return modelo


def testar(fonte, segundos=20.0):
    print("\n" + "=" * 60)
    print(" TESTE — o número que vale")
    print("=" * 60)
    modelo = ModeloPessoal.carregar()
    print("Modelo carregado. Agora é uma sessão NOVA: este resultado é o real.\n")
    input("Pressione ENTER quando estiver pronto... ")

    Xs, ys, qs = [], [], []
    for comando in COMANDOS:
        print(f"\n→ Imagine a {comando.upper()} por {segundos:.0f}s")
        for i in range(3, 0, -1):
            print(f"   começa em {i}...", end="\r")
            time.sleep(1)
        print("   AGORA!           ")
        X, y, q = coletar(fonte, comando, segundos)
        Xs.append(X); ys.append(y); qs.append(q)

    X = np.concatenate(Xs); y = np.concatenate(ys)
    q = float(np.mean(qs))

    acertos = recusas = 0
    confusao = np.zeros((2, 2), dtype=int)
    for linha, rotulo in zip(X, y):
        comando, conf = modelo.decidir(linha)
        if comando is None:
            recusas += 1
            continue
        previsto = COMANDOS.index(comando)
        confusao[rotulo][previsto] += 1
        acertos += (previsto == rotulo)

    respondidas = len(y) - recusas
    acuracia = acertos / respondidas if respondidas else 0.0

    print(f"\n{'='*60}")
    print(f" Janelas: {len(y)} | recusou: {recusas} ({recusas/len(y)*100:.0f}%)")
    print(f" ACURÁCIA REAL: {acuracia*100:.1f}%   (acaso: 50%)")
    print(f"{'='*60}")
    print("\nMatriz de confusão (linha = real, coluna = decidido):")
    print(f"             {'esquerda':>10s} {'direita':>10s}")
    for i, nome in enumerate(COMANDOS):
        print(f"  {nome:9s} {confusao[i][0]:10d} {confusao[i][1]:10d}")

    if acuracia >= 0.85:
        print("\n→ Excelente. Pronto para usar no dia a dia.")
    elif acuracia >= 0.70:
        print("\n→ Utilizável. Recalibre em outro dia para melhorar.")
    else:
        print("\n→ Ainda não. Tente: mais gel, eletrodos mais firmes, mais descanso.")

    registrar_sessao("teste", acuracia=acuracia, epocas=len(y), qualidade=q,
                     obs=f"recusou {recusas}/{len(y)}")
    return acuracia


ACOES = {
    "pausar": "tecla de mídia (play/pause)",
    "proxima": "próxima música",
    "janela": "alternar janela (alt+tab)",
    "nada": "só mostrar no terminal",
}


def usar(fonte, acao="pausar", duracao=120.0):
    print("\n" + "=" * 60)
    print(" MODO DE USO")
    print("=" * 60)
    modelo = ModeloPessoal.carregar()
    print(f"Ação: {acao} — {ACOES.get(acao, '?')}")
    print("Faça a imaginação. Ele só age com confiança suficiente.\n")
    print("(Ctrl+C para parar)\n")

    n_janela, n_salto = int(JANELA * TAXA), int(SALTO * TAXA)
    buffer = fonte.ler(n_janela)
    historico = []
    inicio = time.time()
    ultimo_disparo = 0.0
    INTERVALO_MINIMO = 1.5   # segundos entre dois disparos (evita repetir sem parar)

    def executar(comando):
        if acao == "nada":
            print(f"  >>> {comando.upper()} <<<", flush=True)
            return
        try:
            import pyautogui
        except ImportError:
            print("  (pyautogui não instalado — só mostra)", flush=True)
            return
        if acao == "pausar":
            pyautogui.press("playpause")
        elif acao == "proxima":
            pyautogui.press("nexttrack")
        elif acao == "janela":
            pyautogui.hotkey("alt", "tab")
        print(f"  >>> {comando.upper()} → {acao} <<<", flush=True)

    try:
        while time.time() - inicio < duracao:
            buffer = np.concatenate([buffer, fonte.ler(n_salto)], axis=1)[:, -n_janela:]
            comando, conf = modelo.decidir(caracteristicas(buffer, TAXA))
            historico.append((comando, conf))
            if len(historico) >= 4:
                ultimos = [c for c, _ in historico[-4:]]
                agora = time.time()
                if (ultimos[0] and len(set(ultimos)) == 1
                        and agora - ultimo_disparo >= INTERVALO_MINIMO):
                    executar(ultimos[0])
                    ultimo_disparo = agora
                    historico.clear()
            time.sleep(SALTO)
    except KeyboardInterrupt:
        pass
    print("\nEncerrado.")


def listar_sessoes():
    if not ARQUIVO_SESSOES.exists():
        print("Nenhuma sessão registrada ainda.")
        return
    sessoes = json.loads(ARQUIVO_SESSOES.read_text(encoding="utf-8"))
    print(f"{'data':17s} {'tipo':14s} {'acurácia':>9s} {'qualidade':>10s}  obs")
    print("-" * 70)
    for s in sessoes:
        ac = f"{s['acuracia']*100:.1f}%" if s["acuracia"] is not None else "—"
        print(f"{s['data']:17s} {s['tipo']:14s} {ac:>9s} {s['qualidade']*100:9.0f}%  "
              f"{s.get('observacao', '')}")


def relatorio():
    if not ARQUIVO_SESSOES.exists():
        print("Nenhuma sessão registrada ainda.")
        return
    sessoes = json.loads(ARQUIVO_SESSOES.read_text(encoding="utf-8"))
    testes = [s for s in sessoes if s["tipo"] == "teste" and s["acuracia"]]
    if not testes:
        print("Nenhum teste ainda. O teste é o número que vale — rode 'testar'.")
        return

    print("=" * 60)
    print(" EVOLUÇÃO DOS TESTES")
    print("=" * 60)
    for s in testes:
        barra = "█" * int(s["acuracia"] * 40)
        print(f"{s['data']}  {s['acuracia']*100:5.1f}%  {barra}")

    primeira, ultima = testes[0]["acuracia"], testes[-1]["acuracia"]
    delta = (ultima - primeira) * 100
    print(f"\nDo primeiro ao último teste: {delta:+.1f} pontos")
    if delta > 3:
        print("→ Está melhorando. Continue no mesmo horário e no mesmo lugar.")
    elif delta < -3:
        print("→ Piorou. Verifique eletrodos, cansaço e sono — os três afetam o sinal.")
    else:
        print("→ Estável. Para subir, tente calibrar com mais bandas (FBCSP).")


def main():
    ap = argparse.ArgumentParser(description="Seu BCI pessoal")
    ap.add_argument("acao", choices=["calibrar", "testar", "usar", "sessoes", "relatorio"])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--simulado", action="store_true")
    g.add_argument("--placa", action="store_true")
    ap.add_argument("--segundos", type=float, default=20.0)
    ap.add_argument("--acao-exec", dest="acao_exec", default="pausar", choices=list(ACOES))
    args = ap.parse_args()

    if args.acao == "sessoes":
        listar_sessoes(); return
    if args.acao == "relatorio":
        relatorio(); return

    if not (args.simulado or args.placa):
        sys.exit("Escolha --simulado (sem hardware) ou --placa (com a OpenBCI).")

    np.random.seed(int(time.time()) % 2**32)
    fonte = FonteSimulada() if args.simulado else FontePlaca()
    try:
        if args.acao == "calibrar":
            calibrar(fonte, args.segundos)
        elif args.acao == "testar":
            testar(fonte, args.segundos)
        elif args.acao == "usar":
            usar(fonte, args.acao_exec)
    finally:
        fonte.fechar()


if __name__ == "__main__":
    main()
