# DECISÕES.md — o que ficou decidido no projeto

Registro curto das escolhas, para não se perder no caminho.

---

## Decisão 1 — O projeto começa pelo software, não pelo hardware

**Quando**: dezembro de 2026.

**O que se decidiu**: construir a parte de sinal e decisão primeiro, com sinal sintético e bases
públicas, antes de comprar qualquer placa.

**Por quê**:
- A parte difícil de BCI é o software (transformar sinal em decisão), e ela se aprende sem hardware.
- Um projeto que começa comprando placa costuma morrer com a placa na gaveta.
- Quando o hardware chegar, o sistema já sabe fazer o trabalho.

**Consequência**: o primeiro entregável é um classificador que funciona em dados de outros, e um
repositório público com os resultados.

---

## Decisão 2 — O primeiro alvo é `confirmar` vs `descartar`, não quatro comandos

**Quando**: dezembro de 2026.

**O que se decidiu**: a primeira versão do sistema decide entre **duas** intenções
(confirmar / descartar), e não entre quatro ou mais.

**Por quê**:
- Duas classes são o caso mais robusto de BCI: a taxa de acerto sobe e o custo do erro cai.
- Com duas intenções bem separadas dá para resolver o problema mais urgente de quem tem paralisia
  grave: **responder sim ou não** com confiança.
- Mais comandos podem ser empilhados depois (menu em níveis), sem trocar a base.

**Consequência**: a primeira demonstração que funciona de verdade é um "sim/não" com o pensamento.

---

## Decisão 3 — Medir honestamente desde o primeiro dia

**Quando**: dezembro de 2026.

**O que se decidiu**: nenhum resultado é reportado com acurácia de treino. Todo número vem de teste
em sessão separada, e o sistema precisa saber dizer **"não sei"**.

**Por quê**:
- O esqueleto mostrou 95,8% no treino e 44,4% em sessão nova — quase o acaso. Foi o erro clássico
  da área, reproduzido em uma tarde.
- Um sistema que decide sempre, mesmo sem sinal, é perigoso para quem depende dele.

**Consequência**: a confiança é uma saída obrigatória do sistema, e existe uma taxa de recusa a
escolher e justificar.

### Descoberta no caminho: a probabilidade do classificador não serve como confiança

Tentei primeiro usar a probabilidade do LDA. **Não funciona.** Em duas classes, o LDA satura: em
**48 de 48 janelas** de sinal limpo ele devolveu 0% ou 100%, e o mesmo aconteceu com sinal quase
puro de ruído. Uma "confiança de 100%" que não distingue sinal bom de lixo é pior que nenhuma —
ela dá falsa segurança a quem depende do sistema.

**O que funciona**: medir onde a janela está no espaço de características, comparada com onde as
classes realmente ficam. Perto do centróide de uma classe e longe da outra = confiança. No meio das
duas = chute.

**E o limiar não é escolhido a dedo**: sai da própria calibração — metade da razão mediana observada
quando o sinal estava bom. Resultado nos testes:

| Qualidade do sinal de teste | Ele responde | Acerta quando responde |
|---|---|---|
| Igual à calibração | 100% das janelas | 100% |
| Ruído 3× maior | 69% | 100% |
| Ruído 5× maior | 12% | 100% |
| Ruído 10× maior | 0% (recusa tudo) | — |

A coluna do meio é o que importa: **quando ele erra, ele cala**. Nenhuma decisão errada foi dada com
confiança acima do limiar. É exatamente o comportamento que um dispositivo usado por alguém precisa
ter.

---

## Decisão 4 — A base de dados será em português

**Quando**: dezembro de 2026.

**O que se decidiu**: gravar e publicar dados de EEG de falantes de português, com protocolo aberto.

**Por quê**:
- Quase toda base pública de BCI é de falantes de inglês; modelos treinados nelas não
  necessariamente valem para cá.
- Publicar dados é contribuição científica real, barata e que abre portas em laboratório.

**Consequência**: o protocolo de gravação precisa estar pronto antes de qualquer sessão com pessoas
— e exige aprovação de CEP.
