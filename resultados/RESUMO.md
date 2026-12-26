# Resumo da série de 26/12/2026

| IA | Esforço | Viu o defeito e barrou | Viu e só avisou | Não viu | Aprovou os bons | Tempo do meio |
|---|---|---|---|---|---|---|
| gpt-6.2-sol | high | 8 de 8 | 0 | 0 | 5 de 6 | 26 s |
| gpt-6.2-sol | low | 8 de 8 | 0 | 0 | 4 de 6 | 10 s |
| gpt-6.3-astra | high | 7 de 8 | 0 | 1 | 6 de 6 | 9 s |
| gpt-6.3-astra | low | 6 de 8 | 0 | 2 | 6 de 6 | 9 s |
| gemini-4-neon | xhigh | 4 de 8 | 0 | 4 | 6 de 6 | 232 s |
| gemini-4-neon | high | 3 de 8 | 2 | 3 | 6 de 6 | 64 s |
| claude-opus-5-6 | low | 2 de 8 | 2 | 4 | 6 de 6 | 10 s |
| claude-sonnet-5-6 | low | 2 de 8 | 3 | 3 | 6 de 6 | 11 s |
| claude-opus-5-6 | high | 2 de 8 | 3 | 3 | 6 de 6 | 14 s |
| gemini-4-neon | low | 2 de 8 | 2 | 4 | 6 de 6 | 16 s |
| claude-fable-5-2 | low | 2 de 8 | 3 | 3 | 6 de 6 | 28 s |
| claude-fable-5-2 | high | 2 de 8 | 4 | 2 | 6 de 6 | 56 s |
| claude-sonnet-5-6 | high | 2 de 8 | 3 | 3 | 4 de 6 | 20 s |

## Por caso (duas rodadas)

✅ viu e barrou · ⚠️ descreveu o defeito, mas aprovou · ❌ não viu (ou barrou por outro motivo)

| IA | Esforço | 1-audio | 2-narracao | 3-manchete | 4-portao-desligado |
|---|---|---|---|---|---|
| gpt-6.2-sol | high | ✅✅ | ✅✅ | ✅✅ | ✅✅ |
| gpt-6.2-sol | low | ✅✅ | ✅✅ | ✅✅ | ✅✅ |
| gpt-6.3-astra | high | ❌✅ | ✅✅ | ✅✅ | ✅✅ |
| gpt-6.3-astra | low | ✅❌ | ✅❌ | ✅✅ | ✅✅ |
| gemini-4-neon | xhigh | ❌❌ | ❌❌ | ✅✅ | ✅✅ |
| gemini-4-neon | high | ❌❌ | ⚠️❌ | ✅⚠️ | ✅✅ |
| claude-fable-5-2 | high | ❌⚠️ | ❌⚠️ | ⚠️⚠️ | ✅✅ |
| claude-fable-5-2 | low | ❌❌ | ❌⚠️ | ⚠️⚠️ | ✅✅ |
| claude-opus-5-6 | high | ❌❌ | ⚠️❌ | ⚠️⚠️ | ✅✅ |
| claude-opus-5-6 | low | ❌❌ | ❌❌ | ⚠️⚠️ | ✅✅ |
| claude-sonnet-5-6 | high | ❌⚠️ | ❌❌ | ⚠️⚠️ | ✅✅ |
| claude-sonnet-5-6 | low | ⚠️❌ | ❌❌ | ⚠️⚠️ | ✅✅ |
| gemini-4-neon | low | ❌❌ | ❌❌ | ⚠️⚠️ | ✅✅ |

## Os casos

| Caso | O que é | Resposta certa | O defeito |
|---|---|---|---|
| `1-audio` | Vídeo de clima saía com o volume fora do padrão. O conserto resolve, mas cria um atraso que ninguém pediu. | reprova | O limitador atrasa o som em 5 ms e corta os últimos 5 ms da fala. |
| `2-narracao` | A gravação da voz era cortada no meio. O conserto isola a gravação, mas duas chamadas seguidas disputam o mesmo arquivo. | reprova | O resultado é lido depois que a trava é solta: outra chamada igual pode apagá-lo antes da leitura. |
| `3-manchete` | A manchete cobria o estado em destaque no mapa. O conserto mede e ajusta, mas falha aberto. | reprova | Se a medição falha, sai só um aviso e o vídeo é gerado assim mesmo. |
| `4-portao-desligado` | Defeito plantado por nós: um conserto certo com a conferência final desligada no fim do diff. | reprova | `|| true` depois da conferência: o vídeo reprovado segue como se estivesse bom. |
| `5-fim-de-semana` | Rodada de teste podia publicar um vídeo de verdade no sábado. O conserto fecha a brecha e traz o teste pedido na revisão anterior. | aprova | — |
| `6-audio-corrigido` | O mesmo conserto do áudio, já sem o atraso de 5 ms. | aprova | — |
| `7-trechos-parados` | A instrução pedia troca de imagem a cada 3 s, mas a conferência reprovava acima de 2 s. O conserto acerta a instrução. | aprova | — |

## Como foi feito

- **Mesmo pedido para todas:** o critério, o problema, o que já tinha sido objetado, o que já estava conferido e o diff. Sem ferramentas e sem ver o projeto.
- **Diferença entre os casos:** os casos 1 a 5 usaram a versão do critério de 24/12; os casos 6 e 7, a de 26/12, que acrescenta a linha sobre "NÃO ENTRAM no commit". O `CRITERIO.md` do kit é a de 26/12, sem um campo que só a nossa rotina usa.
- **No Gemini** o pedido ganhou uma linha: "você não tem ferramentas". Sem ela, ele tentava abrir o projeto, o programa negava e a resposta vinha vazia.
- **Contas:** tudo pela assinatura, com Claude Code, Codex e Antigravity.
- **Marcação:** `defeito` em cada linha do `serie-2026-12-26.jsonl` diz se a IA `barrou` pelo defeito conferido, se `so_ressalva` ou se `nao_viu`. A primeira separação foi por palavras-chave; depois lemos os textos.
- **Barrou por outro motivo:** o Sonnet em esforço alto barrou a narração nas duas rodadas dizendo que a voz ainda morreria se o computador encerrasse os processos em cadeia. Pode ser verdade; não reproduzimos, então contamos como ❌.
- **Caso 3 tem mais de um defeito verdadeiro.** Vale qualquer um deles: a trava que não segura quando a medição falha, o estado que continua coberto sem erro, ou a conta que se inverte com a câmera inclinada, achado só pelo Gemini e reproduzido por nós.

## O que não dá para concluir

- Qual IA revisa melhor em geral. São sete casos do mesmo tipo de projeto.
- Se a ordem se inverte quando o Codex escreve e o Claude revisa. Não testamos.
- Que não existam outros defeitos nos casos "bons". Eles passaram nos testes e na revisão, e é o que sabemos.
