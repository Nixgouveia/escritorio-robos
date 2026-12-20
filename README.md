# Escritório dos robôs (DEMO)

Escritório virtual de robôs de trading com **dinheiro fictício**. Os preços vêm ao vivo da API pública da Binance e os
resultados são calculados no browser (56 robôs em 4 moedas, sala de mercados em 3D, estratégias aprovadas no laboratório, velas de 4 horas, valores em euros fictícios).

Não tem chaves, contas nem acesso a dinheiro. Resultados passados não garantem resultados futuros. Não é recomendação de investimento.

## Sala Mundo (`?sala=mundo`)
21 robôs de tendência em 14 mercados tradicionais (ETF de ações, obrigações, ouro, prata, petróleo, matérias-primas, agricultura, dólar, euro, iene), que compram ou fazem short.
`ferramentas/mundo.py` vai buscar os preços diários ao Yahoo Finance e escreve `mundo.json`; corre sozinho no GitHub Actions (`.github/workflows/mundo.yml`) em cada dia útil. Sem contas nem chaves. Dinheiro fictício.
