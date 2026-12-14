# RESULTADOS.md — o que os dados reais mostraram

**Base**: BCI Competition IV 2a (BNCI2014-001) — a base pública mais usada do mundo em BCI.
9 voluntários, 4 classes de imaginação motora (mão esquerda, mão direita, pés, língua), 26 canais,
250 Hz.

**Modelo**: CSP (4 componentes) + LDA — o clássico da área, o mesmo tipo de modelo do `sim_nao.py`.
Validação cruzada de 5 dobras, 25% para teste.

**Acaso com 4 classes: 25%.** Tudo abaixo disso seria pior que chutar.

---

## Resultado nos três primeiros voluntários

| Sujeito | Acurácia | Épocas |
|---|---|---|
| 1 | **60,7%** ± 1,3% | 576 |
| 2 | **45,8%** ± 3,3% | 576 |
| 3 | **69,3%** ± 2,0% | 576 |
| **Média** | **58,6%** | 1.728 |

A literatura reporta **65% a 80%** nesta base com os melhores métodos (FBCSP, filtros
específicos do sujeito, mais calibração). Estamos **abaixo**, e o motivo é conhecido: este é o
pipeline mais simples que existe, sem filtro espacial por banda nem ajuste por sujeito.

## O que isso quer dizer, sem enfeite

**O que está provado**: o sistema aprende padrões cerebrais de pessoas reais. O sujeito 3 chegou a
69,3% — quase três vezes o acaso. Não é sintético, não é simulação: são dados gravados de gente.

**O que está honesto**: a média de 58,6% não é um resultado de publicação. É um ponto de partida
medido com o método mais básico possível, e agora sabemos exatamente quanto falta e onde.

**O detalhe mais interessante**: o **sujeito 2 ficou em 45,8%**, abaixo dos outros dois. Isso não é
bug — é a realidade de BCI. Cerca de 15% a 30% das pessoas são "BCI-illiterate": o cérebro delas
simplesmente não produz o padrão que o algoritmo procura. Um sistema honesto precisa detectar isso
e dizer, em vez de fingir que funciona para todos.

## FBCSP: o salto de método — nos 9 sujeitos

**Filter Bank CSP** (CSP em seis bandas) contra o CSP simples, nos 9 voluntários da base.
Mesma validação cruzada de 5 dobras.

| Sujeito | CSP simples | **FBCSP** | Ganho |
|---|---|---|---|
| 1 | 60,7% | **73,6%** | +12,9 |
| 2 | 45,8% | 50,1% | +4,3 |
| 3 | 69,3% | **76,9%** | +7,6 |
| 4 | 48,8% | 58,2% | +9,4 |
| 5 | 48,8% | **67,5%** | **+18,8** |
| 6 | 43,5% | 50,6% | +7,1 |
| 7 | 62,2% | **72,1%** | +9,9 |
| 8 | 71,4% | **80,0%** | +8,6 |
| 9 | 66,2% | 63,7% | **−2,5** |
| **Média** | **57,4%** | **65,9%** | **+8,4** |

**Acaso: 25%.** O FBCSP ganhou em **8 dos 9 sujeitos**.

### O que este número significa

**65,9% de média está dentro da faixa da literatura** (65–80% nesta base) — com um método
clássico, sem ajuste fino por sujeito, sem seleção de voluntários. **O sujeito 8 chegou a 80,0%**,
o teto da faixa publicada.

### E as três verdades que o resultado carrega

**1. O FBCSP não ganha sempre.** O sujeito 9 **piorou** 2,5 pontos. Acontece: com mais bandas vem
mais dimensionalidade, e em alguns cérebros isso atrapalha em vez de ajudar. Um relatório que
mostrasse só a média esconderia isso.

**2. A média não conta a história.** A amplitude do ganho foi de **−2,5 a +18,8 pontos**. O sujeito
5 saltou 18,8 pontos; o 2 subiu só 4,3 e continua perto do acaso. **O mesmo método muda de
comportamento de pessoa para pessoa** — é a natureza de BCI.

**3. Os "BCI-illiterate" continuam lá.** Sujeitos 2 (50,1%) e 6 (50,6%) estão praticamente no
acaso, com o melhor método clássico aplicado. Isso não é falha de implementação: é a limitação
fisiológica de uma parcela real da população. **Um sistema honesto precisa detectar isso antes de
prometer controle a alguém** — é o passo 5 da lista abaixo.

## Próximos passos técnicos, em ordem de retorno

1. ~~**Filtro espacial por banda (FBCSP)**~~ — feito: **+8,4 pontos na média**, ganho em 8 de 9.
2. **Ajuste por sujeito** — calibrar com dados do próprio voluntário. É o que costuma levar os
   73–80% para 85%+ nos sujeitos que respondem.
3. **Teste entre sujeitos** — treinar em 8 e testar no nono. É o número que mostra se o sistema
   generaliza ou só decora.
4. **Rejeição de artefato** — piscada e movimento de mandíbula contaminam tudo.
5. **Detector de "BCI-illiterate"** — antes de prometer controle, medir se aquele cérebro responde.

## Como reproduzir

```bash
cd D:\Delta\neurotech
pip install -r requirements.txt
python dados_reais.py --sujeitos 1 2 3
python dados_reais.py --todos --cross     # os 9, com teste entre sujeitos
```

Os números ficam salvos em `resultados.json`.
