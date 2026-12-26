Título: Impacto Sul: a sessão encerrou a narração com SIGTERM
Fonte: falhas que voltam · gravidade alta
Proposta do monitor: Subir de texto para gancho/validador: validador que sai 1 antes de seguir (ou hook PreToolUse) — a conferência vira obrigatória.
Em resumo: Este erro já aconteceu 4 vezes. Hoje a correção está só anotada num arquivo — depende de alguém lembrar de ler. Proposta: Criar uma trava automática: antes de executar o passo, um verificador olha o comando ou o arquivo e barra se for o erro conhecido, mostrando a lição. O erro deixa de depender de memória.
Causa provável (outra IA, sem garantia): A causa mais provável, pelo padrão repetido, é disputa pela vaga de processamento gráfico: quando uma tentativa anterior de narração ainda não foi liberada, a nova tentativa é encerrada à força antes de terminar.
Conserto sugerido (outra IA, sem garantia): Seguir o padrão que já funcionou nos três casos anteriores: ao retomar, encerrar só a tentativa anterior (não o processo todo) e rodar a narração num processo isolado com tempo limite, evitando a disputa pela vaga que causa o corte.
Evidência:
- 2026-12-19 · eventosextremospub/FALHAS.md:8 — Terremoto grande: a sessão da voz encerrou com código 143 e a retomada no terminal deixou um ffmpeg suspenso → correção: Encerrar apenas a tentativa anterior e retomar na vaga de GPU por unidade transitória com entrada fechada e teto de execução. Narração e 10 falas conferidas
- 2026-12-18 · eventosextremospub/FALHAS.md:11 — Alerta da Semana: a sessão de narração encerrou com código 143 antes de concluir → correção: Retomar na vaga de GPU por unidade transitória com teto de execução; cache preservado e 11 falas conferidas
- 2026-12-18 · eventosextremospub/FALHAS.md:14 — Clima do DIA: a sessão da narração encerrou com saída 143, com o processo de voz ainda em execução → correção: Aguardar o processo já na vaga e retomar montagem com unidade transitória; as 11 falas foram validadas
- 2026-12-15 · eventosextremospub/FALHAS.md:24 — Impacto Sul: a sessão encerrou a narração com SIGTERM → correção: Retomar o cache em unidade transitória com a vaga de GPU. Dez falas verificadas e montagem concluída
