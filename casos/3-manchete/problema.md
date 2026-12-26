Título: Alerta da semana: o destaque do Paraná ficava atrás da manchete na prévia em canto
Fonte: falhas que voltam · gravidade alta
Proposta do monitor: Subir de checklist para gancho/validador: validador que sai 1 antes de seguir (ou hook PreToolUse) — a conferência vira obrigatória.
Em resumo: Este erro já aconteceu 8 vezes. Hoje a correção está numa lista de conferência que alguém precisa seguir. Proposta: Criar uma trava automática: antes de executar o passo, um verificador olha o comando ou o arquivo e barra se for o erro conhecido, mostrando a lição. O erro deixa de depender de memória.
Causa provável (outra IA, sem garantia): A causa mais provável, pelo padrão dos três casos, é que a posição da câmera de abertura do layout "canto" não se ajusta sozinha à posição do estado em destaque, então cada vez que o estado muda, o título volta a tapar o mapa.
Conserto sugerido (outra IA, sem garantia): Criar uma verificação automática que mede se o título sobrepõe a área do estado destacado antes de deixar o vídeo seguir, em vez de confiar na conferência manual.
Evidência:
- 2026-12-20 · eventosextremospub/FALHAS.md:2 — Clima da semana: a manchete cobria o ponto gaúcho no quadro 0 do modo canto → correção: Recentrar a câmera para deixar o ponto e o estado abaixo do título. Prévia do quadro 0 conferida.
- 2026-12-18 · eventosextremospub/FALHAS.md:12 — Alerta da Semana: a manchete cobria o RS no quadro 0 do layout canto → correção: Recentrar a câmera de abertura do canto para deixar o estado colorido e o pino visíveis abaixo da manchete; quadro 0 conferido
- 2026-12-15 · eventosextremospub/FALHAS.md:29 — Alerta da Semana: o título cobria o pino paulista na abertura do modo canto → correção: Deslocar a câmera inicial para norte nesse layout. Prévia com tempos de teste conferida
- 2026-12-13 · eventosextremospub/FALHAS.md:43 — Alerta da Semana de domingo: na prévia em canto, a abertura encobria o pino do oeste do Paraná → correção: Deslocar a câmera inicial para o norte e conferir o pino nos quadros 0 e 8 da nova prévia
- 2026-12-12 · eventosextremospub/FALHAS.md:45 — Alerta da Semana: na prévia em canto o texto da abertura encobria o pino das Missões e Noroeste → correção: Reenquadrar a câmera do quadro 0 em canto e conferir a posição do pino em nova prévia
- 2026-12-09 · eventosextremospub/FALHAS.md:60 — A prévia canto do Alerta da Semana encobriu parte do mapa ou do rótulo do pino na abertura → correção: Reenquadrar só a câmera da abertura em canto e verificar a manchete, o pino e a legenda no quadro 0
