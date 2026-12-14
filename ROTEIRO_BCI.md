# Do sonho à primeira versão

**Interface cérebro-computador, código aberto e acessível** — um roteiro para sair do zero até algo
que funcione de verdade, com o que já existe em dezembro de 2026.

---

## 1. A pergunta que decide tudo

Você quer duas coisas muito diferentes, e elas têm caminhos opostos:

| O que você quer | Como o cérebro é lido | Quem pode fazer |
|---|---|---|
| **Controle confiável** de uma perna ou braço protético, com precisão de dedo, uso diário | Implante no cérebro (eletrodos dentro do córtex) | Neurocirurgia + ensaio clínico + milhões |
| **Um laboratório seu**, onde você aprende, experimenta e constrói a interface | EEG (eletrodos no couro cabeludo) | Você, com R$ 1.500 a R$ 8.000 |

**A boa notícia**: a parte que quase ninguém domina — transformar sinal em decisão, com software
próprio, em tempo real — é exatamente a parte que se aprende com EEG em casa. E é essa parte que os
laboratórios contratam.

**A verdade que precisa ser dita**: EEG de fora do crânio **não** vai mover uma prótese com a
confiabilidade que um paraplégico precisa para andar. A literatura de 2025 mostra o teto: em um
estudo publicado na *Nature Communications*, 21 voluntários treinados controlaram uma mão robótica
em tempo real com **80,56% de acerto** para dois dedos e **60,61%** para três dedos
(Ding et al., 2025). Funciona em demonstração; ainda não é o que se entrega para alguém depender
dele. Para isso, hoje, o caminho é implante — e só em ensaio clínico.

Então o roteiro abaixo é o **caminho honesto**: você constrói o cérebro do sistema (o software),
com EEG, e fica pronto para plugar num implante, num exoesqueleto ou numa cadeira de rodas quando a
parte do hardware chegar.

---

## 2. O que já existe (e por que você não precisa inventar)

### O hardware que você pode comprar hoje

| Placa | Canais | Preço aproximado | Para quê serve |
|---|---|---|---|
| **OpenBCI Ganglion** | 4 | US$ 625 | começar; cabe na cabeça, sem fio |
| **OpenBCI Cyton** | 8 | US$ 1.249 | o padrão de pesquisa de baixo custo |
| **Cyton + Ultracortex** | 8 | ~US$ 2.150 | touca completa, pronta para usar |
| **Cerelog ESP-EEG** | 8 | código aberto | montar você mesmo (ESP32 + ADS1299) |

*Preços de dezembro de 2026, da loja da OpenBCI e de comparativos publicados. O Ganglion é o ponto de
partida mais barato que ainda tem qualidade de pesquisa.*

### O software que faz o trabalho pesado

- **BrainFlow** — biblioteca em Python/C++ que fala com quase toda placa de EEG. É a base de tudo.
- **MNE-Python** — o padrão mundial para processar sinal cerebral (filtros, artefatos, épocas).
- **MOABB** — *Mother of All BCI Benchmarks*: dezenas de bases de dados públicas de EEG, com o
  código de avaliação pronto. **Você pode começar hoje, sem comprar hardware nenhum**, treinando em
  dados de outras pessoas.
- **LSL (Lab Streaming Layer)** — o "USB" dos sinais fisiológicos: faz placa, software e robô se
  enxergarem em tempo real.

### O que o implante já consegue

Em 2025, um participante tetraplégico do estudo CONVOY, da Neuralink, passou a controlar um braço
robótico com o pensamento e a se alimentar sozinho — e a empresa recebeu aprovação da FDA para
estudar o uso do braço robótico **sem supervisão de engenheiros**, em casa. É a prova de que o
conceito funciona. O que falta não é a ideia: é o acesso.

---

## 3. O caminho em cinco fases

### Fase 0 — Aprender o vocabulário (2 a 4 semanas, R$ 0)

Sem hardware, sem gastar. O objetivo é entender o que é um sinal de EEG e por que ele é difícil.

- Ler o livro aberto **"Brain-Computer Interfaces"** (material do curso de BCI da Universidade de
  Columbia, gratuito) ou o *Neurotech Development Kit*.
- Assistir às aulas abertas do canal da **Neurotech** e da **OpenBCI**.
- Instalar `mne`, `moabb`, `scikit-learn` e rodar o tutorial do MOABB com uma base pública.

**Entregável**: você entende o que é um espectro de potência, banda mu/beta, ERD/ERS e artefato de
piscada.

### Fase 1 — Um classificador que funciona em dados de outros (1 a 2 meses, R$ 0)

Aqui você prova que sabe fazer o **software**.

- Base pública: **BCI Competition IV 2a** (4 classes: mão esquerda, mão direita, pés, língua) ou o
  conjunto do estudo da CMU (controle de dedos, citado acima).
- Pipeline: filtro passa-banda 8–30 Hz → CSP (Common Spatial Patterns) → LDA ou Random Forest.
- Meta realista: **65% a 80%** em 4 classes com 2 segundos de janela. Abaixo de 60%, algo está
  errado.

**Entregável**: um repositório com o código, os resultados e um gráfico. É o seu primeiro portfólio.

### Fase 2 — Hardware na mesa (2 a 4 meses, R$ 1.500 a R$ 8.000)

- Compre o **Ganglion** (4 canais) ou o **Cyton** (8). 4 canais bastam para 2 comandos confiáveis.
- Monte o pipeline em tempo real: BrainFlow → janela deslizante → classificador → saída.
- Primeiro alvo **deliberadamente simples**: mover um cursor na tela para a esquerda e para a
  direita. Depois, acender e apagar uma luz. Só então pense em motor.
- Calibração: 5 a 10 minutos por sessão, gravando exemplos rotulados do próprio usuário.

**Entregável**: um vídeo seu movendo algo na tela só com o pensamento. Esse vídeo abre portas.

### Fase 3 — O atuador (3 a 6 meses, R$ 1.000 a R$ 15.000)

Aqui o "cérebro" encontra o "músculo". Duas rotas:

**Rota A — simulação primeiro (recomendada).** Use um **gêmeo digital**: um braço ou perna em
simulação (MuJoCo, PyBullet, Gazebo) que responde aos seus comandos classificados. Custa R$ 0, não
machuca ninguém e ensina tudo sobre controle. Muitos laboratórios testam assim antes de tocar num
robô.

**Rota B — hardware acessível.** Servo motores + Arduino/ESP32 + impressão 3D. Um protótipo de mão
com 5 servos custa algumas centenas de reais. A prótese de perna é bem mais difícil (equilíbrio,
torque, segurança) — comece pelo braço.

> **Segurança, e isso não é detalhe:** um membro protético que se move sozinho pode machucar quem o
> usa. Antes de qualquer teste em pessoa, o sistema precisa de limites de força, parada de
> emergência, e aprovação de um comitê de ética (CEP) se houver seres humanos envolvidos.

### Fase 4 — O instituto (o passo que muda tudo)

Você não precisa de um laboratório próprio para fazer pesquisa séria. Precisa de **um laboratório
que te aceite**. E o Brasil tem um, forte, exatamente nessa área:

- **Instituto Santos Dumont (ISD)**, em Macaíba/RN — tem o **Programa de Pós-Graduação em
  Neuroengenharia** e publica, em 2025, estudos com interface cérebro-computador em pessoas com lesão
  medular: treino de marcha robótico combinado com BCI melhorando função urinária
  (*Scientific Reports*, 2025), e revisões sobre BCI na reabilitação de AVC e lesão medular.
  Professores como **Denis Delisle-Rodriguez** e **Caroline Cunha do Espírito Santo** trabalham
  exatamente no que você quer.
- **UFES** (Vitória/ES) — o grupo do professor **Teodiano Bastos-Filho** é referência nacional em
  neuroengenharia e reabilitação.

O caminho prático: entre em contato por e-mail com um parágrafo dizendo o que você quer fazer e
**anexando o seu repositório da Fase 1 ou o vídeo da Fase 2**. Um aluno com código funcionando e
dados próprios é recebido de forma diferente de um aluno com só uma ideia.

---

## 4. O que a lei exige (Brasil)

- **Pesquisa com seres humanos** → aprovação de Comitê de Ética em Pesquisa (CEP), via Plataforma
  Brasil. Sem isso, nada de coletar dados de pacientes.
- **Dispositivo para uso em paciente** → a ANVISA regula. Um protótipo de pesquisa não é produto;
  virar produto exige registro.
- **Implante no cérebro** → além de tudo, é cirurgia. Nenhum caminho individual leva aí. Só ensaio
  clínico conduzido por instituição.
- **Dados neurais são dados sensíveis** pela LGPD (Art. 5º, II — dado referente à saúde). Coletar,
  guardar e usar exige consentimento específico e cuidado redobrado.

---

## 5. O que construir primeiro (o seu "Delta" da neurotech)

Se você quer um projeto de software que já nasça com identidade própria e utilidade real, comece por
um destes — todos fazem diferença para alguém **hoje**, sem implante:

1. **Comunicador por piscada/atenção** para pessoas com ELA ou tetraplegia: EEG detecta piscada e
   foco atencional; a tela monta frases. Existe versão comercial caríssima; a sua pode ser livre.
2. **Treino de imaginação motora gamificado**: um jogo que só funciona se o jogador "imaginar" o
   movimento certo. É reabilitação — e há evidência de que BCI treina o cérebro de verdade.
3. **Controle de casa por BCI**: luz, ar-condicionado, chamar o cuidador. Poucos comandos, altíssimo
   valor para quem tem mobilidade reduzida.
4. **Banco de dados aberto em português**: quase toda base de EEG é de falantes de inglês. Gravar e
   publicar dados brasileiros é contribuição científica real e barata.

---

## 6. O que já está no seu computador

Junto com este roteiro tem um esqueleto de BCI que **já roda hoje**, sem hardware nenhum:

```bash
cd D:\Delta\neurotech
pip install -r requirements.txt
python eeg_ao_vivo.py --simulado --tempo-real
```

E a primeira versão que decide com recusa honesta:

```bash
python sim_nao.py --simulado
```

Ele calibra três intenções (esquerda, direita, parado), treina um classificador e decide em tempo
real, com suavização por votos. Quando você tiver a placa, é trocar `--simulado` por `--placa`.

**E ele já ensina a lição mais importante da área, de graça.** Nos meus testes, com a potência
absoluta de cada canal (o jeito "de livro"), o classificador acertou 95,8% no treino e caiu para
**44,4%** quando testei em outra sessão com ruído um pouco diferente — quase o acaso (33,3%). A
informação estava lá (a diferença entre hemisférios separava bem as intenções), mas o **ganho da
sessão** enganava o modelo.

Trocando as características para diferenças **entre canais** — o ganho comum se cancela na subtração
— a acurácia em sessão nova subiu para **81,9%** com o mesmo ruído de calibração, **56,9%** com ruído
intermediário e caiu para o acaso quando o ruído era muito maior que o da calibração.

Três lições que valem mais que qualquer tutorial:

1. **Acurácia de treino não vale nada.** Sempre teste em dados de outra sessão.
2. **A normalização entre canais é o que salva o sistema** de um dia para o outro.
3. **Rever a calibração a cada sessão não é preguiça — é requisito.** Quando o sinal fica pior que o
   da calibração, o sistema precisa saber que perdeu confiança, em vez de adivinhar.

A terceira **já está implementada** em `sim_nao.py` — e foi ali que apareceu a descoberta mais
útil do dia: a probabilidade do classificador não serve como medida de confiança. O LDA satura em
0% ou 100% mesmo em ruído puro. A confiança que funciona vem da posição no espaço de
características, com limiar tirado da própria calibração. Detalhes em `DECISOES.md`.

---

## 7. Primeiros 30 dias, concretamente

| Semana | O que fazer | Custo |
|---|---|---|
| 1 | Instalar Python + `mne` + `moabb`; rodar o tutorial com BCI IV 2a | R$ 0 |
| 2 | Treinar o primeiro classificador; anotar a acurácia | R$ 0 |
| 3 | Melhorar: filtros, CSP, janela; comparar resultados | R$ 0 |
| 4 | Escrever o README do projeto e publicar no GitHub | R$ 0 |

No fim do mês você tem: um repositório público, uma acurácia medida e a certeza de que sabe fazer a
parte mais difícil. Aí sim faz sentido gastar com hardware.

---

## 8. O que não fazer

- **Não** comece comprando hardware caro. A maioria dos projetos morre com a placa na gaveta.
- **Não** prometa a um paciente que ele vai andar. Isso machuca pessoas.
- **Não** tente ler "pensamentos" ou "decisões" em texto. EEG lê **estado** e **intenção motora
  grosseira**, não frases. O que existe de "decodificar fala" é com implante e ainda experimental.
- **Não** faça projeto sozinho para sempre. A parte clínica precisa de fisioterapeuta, médico e
  engenheiro juntos.

---

## Fontes

- Ding, Y. et al. *EEG-based brain-computer interface enables real-time robotic hand control at
  individual finger level*. Nature Communications, 2025. — 80,56% (2 dedos), 60,61% (3 dedos), 21
  voluntários.
- Neuralink, atualizações de 2025 e aprovação da FDA para o estudo CONVOY (uso independente de braço
  robótico). Cobertura: The Robot Report, TechTimes.
- Serafini, E. et al. *Cortical modulation through robotic gait training with motor imagery BCI
  enhances bladder function in individuals with spinal cord injury*. Scientific Reports, 2025 —
  Instituto Santos Dumont.
- Revisão sistemática: *Brain-Computer Interfaces in the Rehabilitation of Stroke and Spinal Cord
  Injury*, Cureus, 2025.
- Preços de hardware: loja oficial da OpenBCI e comparativos publicados em 2026.
- OpenBCI, BrainFlow, MNE-Python, MOABB, LSL — documentação oficial dos projetos.
