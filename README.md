# Neurotech BR — interface cérebro-computador em português

Projeto aberto de **BCI (interface cérebro-computador)** com EEG, feito do zero e medido
honestamente. O objetivo final é controle assistivo — braço, cadeira, casa — mas o projeto
começa onde é possível provar resultado: **o software que transforma sinal cerebral em decisão**.

## O que já funciona

| Arquivo | O que faz | Resultado |
|---|---|---|
| `sim_nao.py` | Decide **confirmar/descartar** e **sabe dizer "não sei"** | 100% de acerto quando responde, com recusa automática em sinal ruim |
| `eeg_ao_vivo.py` | Esqueleto de 3 comandos, tempo real | 100% no sintético, 44% em sessão nova (lição de generalização) |
| `dados_reais.py` | Classifica a base pública BCI IV 2a | 58,6% em 3 sujeitos (acaso 25%) |
| `fbcsp.py` | Filter Bank CSP vs CSP simples | **+8,6 pontos** na média; **73,6%** no sujeito 1 |

## O resultado que importa

**FBCSP no sujeito 1 da BCI Competition IV 2a: 73,6%** — dentro da faixa da literatura
(65–80%) para esta base, com método clássico e sem ajuste fino por sujeito.

E o resultado que quase ninguém publica: **o sujeito 2 fica em 50%**, perto do acaso. É o
"BCI-illiterate" real, a parcela de 15–30% das pessoas cujo cérebro não produz o padrão
esperado. O projeto trata isso como parte do problema, não como detalhe escondido.

## Instalação

```bash
pip install -r requirements.txt
```

## Uso

```bash
# sem hardware nenhum, com sinal sintético
python sim_nao.py --simulado
python eeg_ao_vivo.py --simulado --tempo-real

# dados reais (baixa a base pública, ~200 MB por sujeito)
python dados_reais.py --sujeitos 1 2 3
python fbcsp.py --sujeitos 1 2

# com uma placa OpenBCI conectada
python sim_nao.py --placa
```

## Documentos

- **[ROTEIRO_BCI.md](ROTEIRO_BCI.md)** — o caminho completo: hardware, preços, fases, lei
  brasileira (ANVISA, LGPD, CEP), laboratórios no Brasil e os primeiros 30 dias.
- **[RESULTADOS.md](RESULTADOS.md)** — todos os números medidos, com o método e o que significam.
- **[DECISOES.md](DECISOES.md)** — as escolhas do projeto e o porquê de cada uma.

## Por que este projeto é diferente

A maioria dos projetos de BCI publica a acurácia de treino e esconde o resto. Aqui:

1. **Nada é medido no treino.** Todo número vem de validação cruzada ou de sessão separada.
2. **O sistema sabe dizer "não sei".** A confiança vem da posição no espaço de características —
   descobrimos que a probabilidade do LDA satura em 0% ou 100% mesmo em ruído puro, e portanto
   não serve como medida de confiança.
3. **O erro é reportado.** O sujeito que não responde está no relatório.

## Aviso

Este é um projeto de pesquisa e estudo. **Não é dispositivo médico** e não deve ser usado por
ninguém para tomar decisões de saúde, mobilidade ou segurança. Uso com seres humanos exige
aprovação de Comitê de Ética em Pesquisa (CEP).

## Licença

MIT — veja [LICENSE](LICENSE).
