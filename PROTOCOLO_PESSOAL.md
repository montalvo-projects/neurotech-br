# PROTOCOLO PESSOAL — seu BCI

O plano para ter um sistema de controle por imaginação motora que funcione **em você**.

---

## O princípio

Um BCI para uma pessoa só não precisa generalizar para ninguém. Precisa funcionar **no seu
cérebro, no seu ambiente, com os seus eletrodos**. Isso elimina o problema que trava os outros e
muda a meta: não é "acurácia média", é **um comando que você usa todo dia sem pensar**.

---

## Fase 1 — O comando único (4 a 6 semanas)

**Meta**: um comando binário com **85% de acerto**, usado de verdade.

**Por que só um**: um comando a 85% é útil. Dez comandos a 60% são brinquedo. Comece pelo que
você usaria hoje — pausar música, trocar de janela.

**Como**:
1. Placa OpenBCI Ganglion (4 canais) + gel.
2. Calibre **10 minutos por dia, sempre no mesmo horário**.
3. Não olhe o resultado durante a semana.
4. No sétimo dia, rode `testar`. **Esse é o número real.**
5. Recalibre. Repita por quatro semanas.

**O que medir**: acurácia do teste, qualidade do sinal, hora do dia, horas de sono.

---

## Fase 2 — Os três comandos (2 a 3 meses)

Só depois que o primeiro comando passar de 85% em três semanas seguidas.

**Como**: menu em dois níveis. "Confirmar" abre o menu; "descartar" fecha. Dentro do menu,
esquerda/direita navegam. Assim você controla 6 coisas com dois sinais.

**Por que funciona**: você nunca precisa de mais de duas intenções simultâneas. A complexidade
mora na navegação, não no cérebro.

---

## Fase 3 — O que a sua mente realmente pode controlar

| O que | Dá para fazer? | Com quê |
|---|---|---|
| Ligar/desligar, pausar, trocar | **Sim** | 2 comandos, 85% |
| Navegar em menus | **Sim** | 2 comandos em níveis |
| Mover cursor em 2D | Parcial | 4 comandos, lento |
| Digitar texto | Sim, devagar | seletor de letras |
| Braço robótico preciso | **Não** com EEG | precisa de implante |
| Andar | **Não** com EEG | precisa de implante |

**A verdade que a literatura mostra**: EEG lê **intenção motora grosseira**, não pensamento. O que
é possível é discreto, lento e confiável. O que não é possível é fluido e preciso.

---

## Fase 4 — O software é seu

O `meu_bci.py` já faz o essencial:

```bash
python meu_bci.py calibrar --placa     # treina com o seu cérebro
python meu_bci.py testar   --placa     # o número que vale
python meu_bci.py usar     --placa --acao-exec pausar
python meu_bci.py relatorio            # a evolução, sessão por sessão
```

**O que ele já garante**:
- **Recusa honesta**: só age acima do limiar de confiança.
- **Intervalo mínimo** entre disparos (1,5 s) — sem repetir sem parar.
- **Qualidade do sinal** medida em cada sessão (ruído de rede, amplitude).
- **Histórico completo** em `meu_bci/sessoes.json` — data, acurácia, qualidade.
- **Evolução** em gráfico de barras no `relatorio`.

---

## O diário de bordo (faça isso desde o dia 1)

Anote, toda sessão:

| Campo | Por quê |
|---|---|
| Data e hora | o sinal muda com o horário |
| Horas de sono | sono ruim = sinal ruim |
| Café/remédio | cafeína muda o EEG |
| Qualidade do sinal | se caiu, foi eletrodo |
| Acurácia do teste | a única que conta |
| Como você se sentiu | cansaço estraga mais que ruído |

Sem esse diário, em três semanas você não sabe por que melhorou ou piorou. Com ele, sabe.

---

## O que fazer quando não funciona

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Qualidade < 40% | eletrodo solto ou sem gel | reposicionar, mais gel |
| Acurácia caiu de repente | cansaço, sono, cafeína | testar outro horário |
| Acurácia sempre ~50% | você é "BCI-illiterate" nesse paradigma | tentar outra imaginação (pés, língua) |
| Funciona calibrando, falha testando | overfitting / sessão diferente | mais dados, normalização entre canais |
| Dispara sozinho | limiar baixo | recalibrar; o limiar sobe sozinho |

---

## A regra que protege o projeto

**Nunca aumente o número mudando o método de medir.** Se a acurácia cair, ela caiu. O valor deste
projeto é que os números são reais — e isso vale mais que qualquer resultado bonito.
