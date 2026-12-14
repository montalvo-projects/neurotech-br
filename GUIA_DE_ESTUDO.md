# GUIA_DE_ESTUDO.md

Os 15 conceitos que você precisa saber para defender este projeto — em português simples, com a
linha exata do seu código onde cada um aparece.

Leia um por dia. Em duas semanas você explica qualquer coisa aqui.

---

## 1. O que é EEG

**O que é**: a medição da atividade elétrica do cérebro, feita com eletrodos **no couro cabeludo**.

**Por que importa**: é a única forma não invasiva de ler cérebro. É barata e segura. Também é
fraca: o crânio filtra o sinal, e você lê a soma de milhões de neurônios, não de um.

**Onde está no código**: `sim_nao.py`, classe `FonteSimulada` — cada linha do array é um eletrodo
("canal"). Quando você vê `canais=4`, são quatro eletrodos na cabeça.

**A pergunta que vão fazer**: *"Por que não usar implante?"* → Porque exige cirurgia. EEG é o que
se pode fazer hoje, em casa, sem risco.

---

## 2. Taxa de amostragem (Hz)

**O que é**: quantas vezes por segundo o sinal é medido. 200 Hz = 200 medições por segundo.

**Por que importa**: a faixa que interessa para movimento (8–30 Hz) precisa de pelo menos o dobro,
por um teorema (Nyquist). 200 Hz é suficiente.

**Onde está no código**: `TAXA = 200` no topo do `sim_nao.py`.

**A pergunta que vão fazer**: *"Por que 200 e não 1000?"* → Mais amostras não trazem informação que
não existe; só gastam bateria e banda.

---

## 3. Filtro passa-banda

**O que é**: um filtro que deixa passar só as frequências que interessam.

**Por que importa**: o sinal de EEG está cheio de lixo — 50/60 Hz da tomada, movimento do corpo,
suor. Você corta tudo e fica só com 8–30 Hz, onde vive a imaginação motora.

**Onde está no código**: `sim_nao.py`, função `filtro()` — `butter(4, banda, btype="bandpass")`.
O `4` é a ordem: quanto maior, mais nítido o corte, e mais instável.

**A pergunta que vão fazer**: *"Por que 8–30?"* → Abaixo de 8 Hz está o movimento dos olhos; acima
de 30 Hz está o músculo da testa.

---

## 4. Banda mu e banda beta

**O que é**: faixas de frequência com significado biológico.
- **mu (8–13 Hz)**: ritmo do córtex motor em repouso. Quando você imagina um movimento, ele **cai**.
- **beta (13–30 Hz)**: movimento e atenção.

**Por que importa**: o BCI não lê "pensamento" — lê **mudança de potência** nessas bandas.

**Onde está no código**: `sim_nao.py`, em `caracteristicas()` — o laço `for f_ini, f_fim in [(8, 13), (13, 30)]`.

**A pergunta que vão fazer**: *"O que é ERD?"* → Event-Related Desynchronization: a queda de
potência quando você imagina o movimento. É o que o sistema detecta.

---

## 5. Hemisfério contralateral (a base de tudo)

**O que é**: o lado **direito** do cérebro controla a mão **esquerda**, e vice-versa.

**Por que importa**: é isso que permite distinguir "mão esquerda" de "mão direita". Se você imagina
a mão direita, a potência cai no **hemisfério esquerdo**.

**Onde está no código**: `sim_nao.py`, `FonteSimulada.ler()` — `sinal[2:, :] *= self.forca` para
"confirmar" (reduz o lado direito).

**A pergunta que vão fazer**: *"Como você sabe qual canal é qual lado?"* → Canais 0–1 = esquerdo,
2–3 = direito, no simulador. Na placa real, depende do posicionamento (10-20).

---

## 6. Janela deslizante

**O que é**: você não decide a cada amostra, mas a cada pedaço de sinal (aqui, 2 segundos), e
avança de 0,25 s em 0,25 s.

**Por que importa**: uma amostra só é ruído. Dois segundos têm informação suficiente. O passo de
0,25 s dá fluidez.

**Onde está no código**: `JANELA = 2.0` e `SALTO = 0.25`, e a linha
`buffer = np.concatenate([buffer, fonte.ler(n_salto)], axis=1)[:, -n_janela:]`.

**A pergunta que vão fazer**: *"Por que não 0,5 s?"* → Menos tempo = menos informação = menos
acurácia. Mais tempo = mais lento para reagir.

---

## 7. Características (features)

**O que é**: o resumo numérico de cada janela. O classificador não vê o sinal — vê esse resumo.

**Por que importa**: **a escolha das características vale mais que a escolha do modelo.** Foi o
que descobrimos: trocar as características subiu a acurácia de 44% para 82%.

**Onde está no código**: `sim_nao.py`, `caracteristicas()` — devolve 12 números por janela.

**A pergunta que vão fazer**: *"Por que 12?"* → 8 de potência absoluta (2 bandas × 4 canais) +
4 de diferença entre hemisférios.

---

## 8. Potência absoluta vs. diferença entre canais

**O que é**: potência absoluta é quanto sinal tem num canal. A diferença é quanto um lado tem a
mais que o outro.

**Por que importa**: **esta é a lição mais importante do projeto.** A potência absoluta muda de um
dia para o outro (suor, eletrodo, impedância). A **diferença** cancela esse efeito — porque o
ganho é o mesmo nos dois lados e desaparece na subtração.

**Onde está no código**: `sim_nao.py`, no fim de `caracteristicas()`:
`relativa = np.concatenate([esq - dir_, dir_ - esq])`.

**A pergunta que vão fazer**: *"Por que a acurácia caiu quando você testou em outra sessão?"* →
Porque o modelo aprendeu o ganho da sessão, não o padrão cerebral. Corrigir isso é o que salvou o
projeto.

---

## 9. CSP (Common Spatial Patterns)

**O que é**: um filtro **espacial** — combina os canais de forma a maximizar a diferença entre as
classes.

**Por que importa**: em vez de usar cada eletrodo isolado, o CSP descobre a "direção" que separa
melhor. É o padrão da área há 20 anos.

**Onde está no código**: `fbcsp.py`, `CSP(n_components=4, log=True)`.

**A pergunta que vão fazer**: *"O que são os 4 componentes?"* → O CSP gera vários filtros; você
fica com os 2 melhores de cada classe. 2 + 2 = 4.

---

## 10. FBCSP (Filter Bank CSP) — o que você fez

**O que é**: em vez de um filtro (8–30 Hz), você aplica **seis filtros** (8–12, 12–16, …) e faz CSP
em cada um. Junta tudo e escolhe o melhor.

**Por que importa**: cada pessoa responde numa faixa diferente. Um filtro único desperdiça isso.
Foi o que subiu a média de 53% para 62%, e dois sujeitos a 73–77%.

**Onde está no código**: `fbcsp.py`, classe `BancoDeFiltros` dentro de `montar_pipeline()`.

**A pergunta que vão fazer**: *"Por que seis bandas e não dez?"* → Custo computacional e
sobreajuste. Seis é o que a literatura usa.

---

## 11. LDA (Linear Discriminant Analysis)

**O que é**: um classificador que traça uma **reta** separando as classes.

**Por que importa**: é simples, rápido e funciona com poucos exemplos. Em BCI, menos parâmetros =
menos sobreajuste. É a escolha certa.

**Onde está no código**: `sim_nao.py` e `fbcsp.py`, `LinearDiscriminantAnalysis()`.

**A pergunta que vão fazer**: *"Por que não uma rede neural?"* → Precisa de muito mais dados. Com
~500 exemplos, a rede decora; o LDA generaliza.

---

## 12. Validação cruzada e sobreajuste (overfitting)

**O que é**: sobreajuste é o modelo decorar os dados de treino e falhar nos novos. Validação
cruzada é dividir os dados em pedaços e testar em pedaços que o modelo não viu.

**Por que importa**: **é a diferença entre ciência e enganação.** O primeiro teste mostrou 95,8% no
treino e 44,4% em dados novos. Sem validação cruzada, você publicaria os 95,8%.

**Onde está no código**: `dados_reais.py`, `avaliar_por_sujeito()` — `cross_val_score(..., cv=ShuffleSplit(n_splits=5, test_size=0.25))`.

**A pergunta que vão fazer**: *"Qual a acurácia do seu sistema?"* → **Nunca** responda o número do
treino. Responda o da validação, e diga em qual sujeito.

---

## 13. Confiança e recusa (o diferencial do projeto)

**O que é**: o sistema mede o quanto está seguro, e **não decide** quando não tem certeza.

**Por que importa**: um sistema que decide sempre erra em silêncio. Um que sabe calar é seguro para
quem depende dele.

**Onde está no código**: `sim_nao.py`, `Classificador._razao()` — mede a posição entre os
centróides das classes.

**A pergunta que vão fazer**: *"Por que não usar predict_proba?"* → **Porque testamos e não
funciona.** O LDA satura em 0% ou 100% mesmo em ruído puro. A probabilidade não mede confiança.

---

## 14. Acurácia, acaso e BCI-illiterate

**O que é**: acurácia é o percentual de acerto. O acaso é o que se obtém chutando (25% em 4
classes). BCI-illiterate é a pessoa cujo cérebro não produz o padrão esperado (15–30% das pessoas).

**Por que importa**: **58% com 4 classes não é "58% bom"** — é 2,3× o acaso. E o sujeito 2, com
50%, está praticamente no acaso: ele não deve usar esse sistema, e o projeto precisa dizer isso.

**Onde está no código**: `RESULTADOS.md`, e a linha `print(f"Acaso (4 classes): 25.0%")`.

**A pergunta que vão fazer**: *"Seu sistema funciona para todos?"* → Não. E o que mede isso é o
passo 5 da lista de próximos passos.

---

## 15. Ética: por que isso não é dispositivo médico

**O que é**: pesquisa não é produto. Dispositivo médico exige ANVISA, CEP e ensaio clínico.

**Por que importa**: alguém pode confiar no seu código para se locomover. Se ele errar, a
responsabilidade é real.

**Onde está no código**: `README.md`, seção "Aviso".

**A pergunta que vão fazer**: *"Você testaria em um paciente?"* → Só com aprovação de CEP, e nunca
prometendo resultado.

---

## Como estudar isso em duas semanas

| Dia | Conceitos | O que fazer |
|---|---|---|
| 1–2 | 1, 2, 3 | Rode `sim_nao.py` e mude `TAXA` e `BANDA`. Veja o que acontece |
| 3–4 | 4, 5, 6 | Mude `forca` no simulador e veja a acurácia reagir |
| 5–6 | 7, 8 | Comente a linha da `relativa` e rode. Veja a acurácia cair |
| 7–8 | 9, 10 | Rode `fbcsp.py` e compare com `dados_reais.py` |
| 9–10 | 11, 12 | Leia `cross_val_score` na documentação do scikit-learn |
| 11–12 | 13 | Explique em voz alta por que `predict_proba` não serve |
| 13–14 | 14, 15 | Leia `RESULTADOS.md` inteiro e conte a história do sujeito 2 |

**Regra de ouro**: se você não consegue explicar em voz alta, sem olhar, você não sabe ainda.

---

## A pergunta que separa você de quem só usou IA

Não é "você escreveu o código?". É:

> **"Por que você fez assim, e o que você tentou antes que não funcionou?"**

Você tem uma resposta para isso em **três casos** — e são verdadeiros:

1. O `predict_proba` que saturava → trocado pela posição no espaço de características.
2. A potência absoluta que não generalizava → trocada pela diferença entre hemisférios.
3. O CSP simples a 53% → trocado pelo FBCSP a 62%.

**Essas três histórias são suas.** O código é o que menos importa.
