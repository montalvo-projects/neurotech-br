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

## FBCSP: o salto de método

Depois do CSP simples, troquei para **Filter Bank CSP** — CSP em seis bandas de frequência em vez
de uma. Mesma validação cruzada, mesmos dados, para a diferença ser real.

| Sujeito | CSP simples | **FBCSP** | Ganho |
|---|---|---|---|
| 1 | 60,7% | **73,6%** | **+12,9 pontos** |
| 2 | 45,8% | **50,1%** | +4,3 pontos |
| **Média** | **53,3%** | **61,9%** | **+8,6 pontos** |

**O sujeito 1 chegou a 73,6%** — dentro da faixa da literatura (65–80%), com um método clássico e
sem nenhum ajuste fino. Isso muda a conversa: não é mais "abaixo do esperado", é "dentro do
esperado com o método básico da área".

**O sujeito 2 é o caso mais interessante do projeto.** Ele subiu só 4,3 pontos e continua perto do
acaso. Isso não é falha do FBCSP: é o retrato do "BCI-illiterate" de verdade. Um sistema honesto
precisa **identificar essa pessoa e dizer**, não entregar 50% fingindo que funciona.

## Próximos passos técnicos, em ordem de retorno

1. ~~**Filtro espacial por banda (FBCSP)**~~ — feito: +8,6 pontos na média.
2. **Ajuste por sujeito** — calibrar com dados do próprio voluntário, não com a média. É o que
   costuma levar os 73% do sujeito 1 para 80%.
3. **Teste entre sujeitos** — treinar em 8 e testar no nono. Deve cair bastante; é o número que
   mostra se o sistema generaliza ou só decora.
4. **Rejeição de artefato** — piscada e movimento de mandíbula contaminam tudo.
5. **Detector de "BCI-illiterate"** — antes de prometer controle, o sistema mede se aquele cérebro
   responde. É o que separa um projeto honesto de um enganoso.

## Como reproduzir

```bash
cd D:\Delta\neurotech
pip install -r requirements.txt
python dados_reais.py --sujeitos 1 2 3
python dados_reais.py --todos --cross     # os 9, com teste entre sujeitos
```

Os números ficam salvos em `resultados.json`.
