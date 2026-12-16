# Um modelo de barreira com rede neural para prever a popularidade de jogos na Steam

Este é o repositório do meu Trabalho de Conclusão de Curso do Bacharelado em Estatística da UFRGS.
Aqui está todo o caminho do trabalho: a coleta dos dados na API da Steam, a limpeza, a análise
exploratória, os modelos estatísticos clássicos e a rede neural que propus no final.

**Autor:** Davi Augusto Farinela da Silva
**Orientador:** Prof. Dr. João Henrique Ferreira Flores

## A pergunta

A maioria dos jogos lançados na Steam passa quase despercebida. A loja não divulga vendas nem
número de jogadores, então usei o total de avaliações de usuários como medida de popularidade. É o
dado público mais próximo do tamanho do público de um jogo.

Essa contagem tem duas características que guiaram o trabalho inteiro. Um em cada cinco jogos não
tem nenhuma avaliação, e a cauda à direita é enorme: metade dos jogos tem menos de 10 avaliações,
enquanto alguns passam de um milhão. Um modelo para esse dado precisa tratar bem o zero e
precisa admitir uma variância muito maior que a média.

## O que eu propus

A proposta é a **NB-HNN** (*Negative Binomial Hurdle Neural Network*), uma rede neural de barreira
com distribuição Binomial Negativa. A rede recebe as 56 variáveis da página do jogo na loja e tem
dois neurônios de saída:

- o primeiro dá `π`, a probabilidade de o jogo receber pelo menos uma avaliação;
- o segundo dá `μ`, a média de uma Binomial Negativa truncada em zero, que descreve quantas
  avaliações o jogo recebe quando recebe alguma.

A dispersão da Binomial Negativa é um parâmetro único, treinado junto com os pesos. A perda é a
log-verossimilhança negativa (NLL) do modelo de barreira, a mesma que se maximiza num GLM.

A rede entrega uma distribuição inteira para cada jogo, e não só um número. Dessa distribuição eu
tiro a previsão pela mediana, que já sai como um inteiro e dá zero exato quando
`P(Y = 0) ≥ 0,5`, e também a probabilidade de passar de 1.000 ou de 10.000 avaliações.

O modelo de barreira clássico (regressão logística para o zero e Binomial Negativa truncada para os
positivos) é a mesma rede sem as camadas ocultas. Isso me permitiu separar quanto do ganho vem da
estrutura de barreira e quanto vem das camadas ocultas.

## Os dados

| | |
|---|---|
| Aplicativos coletados | 171.769 (99,998% do tipo `game`) |
| Jogos lançados, depois da limpeza | 118.596 |
| Data de referência da coleta | 10/08/2026 |
| Jogos com pelo menos 12 meses de loja (coorte modelada) | 101.112 |
| Variáveis de entrada | 56 (16 contínuas e 40 binárias) |

A coleta usa dois endpoints da Steam: o `appdetails`, com os metadados da página do jogo, e o
`appreviews`, com o total de avaliações. A primeira versão da coleta lia o total de avaliações de
um campo do `appdetails` que a Steam omite abaixo de um limiar não documentado, e isso deixava 86,7%
dos jogos sem o dado. Na segunda versão passei a consultar o `appreviews`, que devolve o total para
qualquer jogo, inclusive o zero, e o dado faltante caiu para 0,3%.

Depois rodei uma consulta complementar no `IStoreBrowseService/GetItems` para recuperar a data em
que cada jogo entrou na loja. Quando um jogo sai do Acesso Antecipado, a Steam troca a data de
lançamento pela da versão 1.0. Sem essa correção, um jogo à venda desde 2015 apareceria como lançado
em 2024.

**A partição é temporal**, pela data efetiva de lançamento:

| Conjunto | Período | Jogos | Sem avaliação |
|---|---|---|---|
| Ajuste | até 08/2023 | 66.474 | 14,8% |
| Validação | 08/2023 a 08/2024 | 15.402 | 24,8% |
| Teste | 08/2024 a 08/2025 | 19.236 | 26,4% |

Escolhi a partição temporal porque o uso real do modelo é prever jogos que ainda vão sair. Num
sorteio aleatório, jogos de 2025 ajudariam a prever jogos de 2019. Toda escolha de configuração foi
feita na validação, e o teste só foi usado no fim.

## Resultados principais

Desempenho no conjunto de teste (19.236 jogos). MAE e R² estão na escala `log(1 + y)`. Para as redes,
os valores são a média de três sementes.

| Modelo | NLL | MAE | R² | AUC | Precisão no zero |
|---|---|---|---|---|---|
| GLM Binomial Negativa | 4,376 | 1,101 | 0,456 | 0,832 | 72,0% |
| Modelo de barreira clássico | 4,057 | 1,043 | 0,470 | 0,884 | 80,3% |
| **NB-HNN (128-64)** | **3,773** | 1,026 | 0,539 | 0,890 | 90,8% |
| NB-HNN (64-32-32-16) | 3,768 | 1,018 | 0,547 | 0,888 | 89,0% |
| *Gradient boosting* (previsão contínua) | | 0,970 | 0,608 | 0,891 | |
| Barreira com *gradient boosting* (previsão contínua) | | 0,957 | 0,614 | 0,893 | |

O que eu tiro disso:

1. **A rede supera os dois modelos clássicos com folga.** A NLL cai de 4,376 no GLM e 4,057 na
   barreira clássica para 3,773. Em média geométrica, a rede dá aos valores observados cerca de 1,8
   vez a probabilidade que o GLM dá.
2. **O ganho se divide quase meio a meio.** Do ganho total de 0,603 na NLL, cerca de 53% vem da
   barreira e 47% das camadas ocultas, e os dois passos ficam acima de quatro erros-padrão
   (agrupados por desenvolvedora). A barreira resolve a maior parte do zero; as camadas ocultas
   melhoram principalmente quantas avaliações recebe um jogo que tem alguma.
3. **Mais camadas não ajudaram.** A rede de 64, 32, 32 e 16 neurônios empata com a de 128 e 64 usando
   menos da metade dos parâmetros. Com 56 entradas, o limite parece estar na informação das
   variáveis, e não no tamanho da rede.
4. **A distribuição é útil por si só.** Quando a rede prevê zero, acerta cerca de 91% das vezes. Os
   106 jogos do teste que passaram de 10.000 avaliações recebiam, em média, 28% de probabilidade de
   passar desse patamar, contra menos de 0,5% dos demais.
5. **Na previsão pontual, o *gradient boosting* continua melhor.** A contribuição da rede está em
   entregar a distribuição de cada jogo, coisa que o *boosting* não faz.

Também testei a robustez ao histórico da desenvolvedora, que usa avaliações contadas na data da
coleta. Congelando esse histórico na data de corte, o R² das redes cai cerca de 0,01. Tirando a
variável, cai entre 0,034 e 0,044. Em nenhum dos dois casos a ordem entre os modelos muda.

## Estrutura do repositório

```
.
├── steam-pickle-csv.ipynb        1. Limpeza: do pickle bruto da coleta para o CSV
├── steam-eda-v2.ipynb            2. Análise exploratória
├── steam-modelagem-v2.ipynb      3. Primeiros modelos: preço, exposição, barreira, Poisson x Binomial Negativa
├── steam-redes-neurais-v4.ipynb  4. Redes neurais de barreira e comparação final (resultados do TCC)
├── steam-softplus-hurdle.ipynb   5. Complemento: função do neurônio da média e o corte do zero
│
├── scripts/
│   ├── api-atomica-v2.py           Coleta principal (appdetails + appreviews)
│   ├── api-atomica-v5.py           Datas de entrada na loja (correção do Acesso Antecipado)
│   ├── steam-analise-v2.py         Limpeza: pickle -> CSV (versão em script do notebook 1)
│   ├── steam-features-modelagem.py Variáveis extras do checkpoint e textos das descrições
│   ├── api-atomica-v3.py           Tags de jogador pelo SteamSpy (não entrou no modelo final)
│   ├── api-atomica-v4.py           Compatibilidade com Linux pelo ProtonDB (não chegou a rodar)
│   ├── api-atomica.py              Coleta V1, só como registro
│   └── steam-analise.py            Limpeza da V1, só como registro
│
├── data/
│   └── redes-busca-hiperparametros.csv  Resultado da busca de hiperparâmetros das redes
│
├── archive/          Versões antigas dos notebooks, guardadas como histórico
├── legado/           Scripts originais de coleta que recebi do orientador
└── requirements.txt
```

O que não está no Git: os checkpoints da coleta (`checkpoints*/`, mais de 2 GB em pickle) e os CSVs
gerados em `data/`. Os dois são grandes e são regenerados pelo próprio pipeline. O único arquivo de
`data/` que versionei é o resultado da busca de hiperparâmetros, que é pequeno e evita ter que
refazer a busca para reproduzir o notebook das redes.

Os notebooks ficam na raiz de propósito. Eles leem `data/...` e `checkpoints_v2/...` a partir da raiz
do repositório, e o Jupyter usa a pasta do notebook como diretório de trabalho. Os scripts em
`scripts/` encontram a raiz sozinhos (`Path(__file__).resolve().parent.parent`), então podem ser
chamados de qualquer lugar.

## Como reproduzir

Usei Python 3.14. Para instalar as dependências:

```
python -m pip install -r requirements.txt
```

O coletor principal precisa de uma chave da Steam Web API na variável de ambiente `STEAM_API_KEY`,
usada só para listar os app IDs. Sem ela o script não roda. A chave não fica no código.

As etapas rodam em ordem, uma de cada vez:

```
python scripts/api-atomica-v2.py           # coleta -> checkpoints_v2/ (leva horas)
python scripts/steam-analise-v2.py         # limpeza -> data/steam-jogos-v2.csv
python scripts/steam-features-modelagem.py # variáveis extras -> data/steam-features-v2.csv
python scripts/api-atomica-v5.py           # datas do Acesso Antecipado -> data/steam-early-access-v5.csv
jupyter notebook steam-eda-v2.ipynb
jupyter notebook steam-modelagem-v2.ipynb
jupyter notebook steam-redes-neurais-v4.ipynb
jupyter notebook steam-softplus-hurdle.ipynb
```

Os coletores podem ser interrompidos sem perder nada. Basta apertar `CTRL+C` uma vez e esperar a
mensagem de confirmação: o checkpoint é salvo de forma atômica, e rodar o script de novo retoma de
onde parou.

A Steam muda o catálogo e as avaliações todos os dias, então uma coleta nova não vai reproduzir os
números exatos do TCC. O código, a lógica de limpeza e os modelos são os mesmos.

## Limitações que vale conhecer

- **Avaliação não é venda.** O total de avaliações é uma medida indireta do público, e a propensão a
  avaliar pode variar entre gêneros e modelos de negócio.
- **Uma coleta só.** Não observo a trajetória das avaliações ao longo do tempo, e o histórico da
  desenvolvedora usa avaliações contadas na data da coleta.
- **O que não está na loja.** Divulgação, criadores de conteúdo e boca a boca não aparecem nos dados
  e devem explicar boa parte dos sucessos virais.
- **Preço em outra moeda.** A coleta não fixou o país da consulta, e cerca de 2 mil jogos pagos
  voltaram com preço em outra moeda. Nos modelos, esses jogos recebem a mediana do preço do ajuste e
  uma indicadora de preço faltante. O script de limpeza ainda grava esses valores sem converter, e a
  correção é feita nos notebooks de modelagem.
- **Busca pequena.** A configuração da rede veio de uma busca de 10 entre 192 configurações, avaliada
  numa única partição temporal com três sementes.
