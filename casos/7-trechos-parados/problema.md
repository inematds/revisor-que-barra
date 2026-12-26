Título: apocalipse-seguranca: `--strict` reprovou 20 trechos parados (4ª vez)
Fonte: falhas que voltam · gravidade alta
Proposta do monitor: Subir de texto para teste: teste que reproduz o erro e passa a falhar se ele voltar.
Em resumo: Este erro já aconteceu 4 vezes. Hoje a correção está só anotada num arquivo — depende de alguém lembrar de ler. Proposta: Criar um teste automático que repete a situação do erro. Se alguém (pessoa ou agente) quebrar de novo, o teste fica vermelho antes de publicar: o erro é pego na máquina, não pelo público.
Causa provável (outra IA, sem garantia): Os dados não mostram a causa dos trechos parados. Falta examinar como o vídeo foi montado e por que esses trechos ficaram sem movimento.
Conserto sugerido (outra IA, sem garantia): Reproduzir no teste a verificação que reprovou os trechos parados. Para o caso registrado, a correção incluiu copiar ritmo.py, pular a etapa de leitura e acrescentar movimento ao final do trecho bignum.
Evidência:
- 2026-10-23 · explicavideos/FALHAS.md:92 — apocalipse-seguranca: `--strict` reprovou 20 trechos parados (4ª vez) → correção: `ritmo.py` copiado do guerra-maquinas + pular `leitura` + 1 cinética na cauda de bignum; cadeia sem regerar o visual
