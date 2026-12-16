# Arquivo

Versões antigas que guardei como histórico do trabalho. Nada aqui é necessário para reproduzir os
resultados do TCC, e os notebooks podem não rodar a partir desta pasta, porque leem `data/...`
assumindo que estão na raiz do repositório.

## Análise exploratória

- `steam-eda-v2-old.ipynb`, `steam-eda-v2-relatorio.ipynb` e `eda-steam-v2-relatorio.ipynb`:
  versões anteriores do `steam-eda-v2.ipynb`.

## Redes neurais

- `redes-neurais/steam-redes-neurais-v2.ipynb`: primeira rodada das redes. Aqui fiz a busca de
  hiperparâmetros (o arquivo `data/redes-busca-hiperparametros.csv`), comparei a rede com quatro
  funções objetivo, entre elas o erro quadrático, a Binomial Negativa e a barreira, e fiz os
  primeiros testes de robustez.
- `redes-neurais/steam-redes-neurais-v3.ipynb`: os testes intermediários que vieram depois. Correção
  do Acesso Antecipado, redes mais largas e mais profundas, outras funções de ativação, a rede com
  porta, a previsão do zero e a calibração.

Os números citados no TCC como "testes intermediários" (por exemplo, a rede com erro quadrático que
chega a R² de 0,600) saem desses dois notebooks. Os resultados finais estão em
`steam-redes-neurais-v4.ipynb`, na raiz.
