# Experimentos

Um registro por experimento: hipótese, mudança, score, tokens/custo, por que funcionou ou falhou.

## 000 — Esqueleto (2026-12-29)

- **Hipótese:** nenhuma ainda; é a linha de base para comparar.
- **Mudança:** worker + 1 revisão por conversa nova; Neon em `high` e Opus em `max`, como nos samples; histórico só cresce, com reinício por notas acima de 150 mil tokens.
- **Score:** não medido.
- **Tokens/custo:** não medidos; nenhum modelo real foi chamado.
- **Infra:** `kit check --cancel-test` sem falhas para Neon e Opus 5.5, com um modelo simulado local. Avisos: `files` (nada commitado) e `artifacts` (nenhuma avaliação rodada).
- **A medir primeiro:** `VERIFY_ROUNDS` 0 contra 1; Neon em `high` contra `xhigh`.

## 001 — Diagnóstico da linha de base em 3 tarefas (2026-12-29)

- **Hipótese:** nenhuma; medir onde o esqueleto (000) perde pontos e tokens. Nenhuma otimização feita.
- **Configuração:** código igual ao de 000, só com outro modelo: `gpt-6.2-sol` em `high`, via login do Codex. **Não é modelo da competição**, então as notas não preveem Neon nem Opus.
- **Escopo:** previstas 6 tarefas, rodadas 3, uma vez cada. A pedido do usuário, paramos com 70% da janela de 5 h usada. Não rodaram `les-mesh-resolution`, `footing-settlement-verification` e `permission-to-operate-memo`: **nenhuma tarefa `rubric` foi medida**.

| Tarefa | Nota (só a primeira é do runner) | Como foi obtida | Entrada (cache) | Saída | Chamadas ao modelo |
|---|--:|---|--:|--:|--:|
| heat-rejection-life-cycle-cost | 0,386 | `eval/run.py`, completa | 10,18 mi (94%) | 92 mil | 123 |
| roof-deck-design | 0,329 | corretor local sobre a entrega anterior às correções da revisão; execução cancelada | 12,95 mi (95%) | 144 mil | 147 |
| lv-cable-sizing | 0,87 a 0,92 | corretor local sem os 3 itens de juiz (faixa: todos falham / todos passam); execução cancelada antes de a revisão terminar | 2,30 mi (91%) | 60 mil | 37 |

**Pontos: o que aconteceu**
- As duas notas baixas vêm de projetos quase certos zerados por restrição *hard* (`G = 0`), com 82% a 96% das verificações aprovadas.
- Folga mínima: o otimizador parou a 0,10% de um limite pelo cálculo próprio, e o corretor recalculou 0,07% acima dele.
- Ótimo insuficiente: outro item ficou em 97,2% da melhor solução conhecida, com mínimo de 99%.
- Registro de requisitos: em `roof-deck-design` o projeto cumpriu as 21 *hard*, mas 4 não foram creditadas no registro, regra que o enunciado explica. Sem essa perda a nota seria ~0,82.
- `lv-cable-sizing` passou em tudo o que foi verificado por código.

**Tokens: o que aconteceu**
- Contexto cresce até 150 mil e recomeça por notas; 6 recomeços (3 em cada uma das duas tarefas longas).
- Revisor: 36% da entrada em `heat-rejection`, sem apontar nenhuma das duas falhas. Em `roof-deck-design`, 5 achados; os 4 lidos por inteiro não eram a causa da perda e o quinto era um erro do registro, em outra linha.
- Pelos preços do Neon, estes tokens custariam ~US$ 12,2 (~4,1 por tarefa, com duas incompletas): entrada nova 34%, cache lido 29%, saída 36%. Estimativa com tokens de outro modelo.
- O tempo é quase todo do modelo: em `roof-deck-design`, ~56 min de chamadas contra ~6 min de ferramentas.

**A testar depois (hipóteses, uma execução por tarefa não prova):** folga de segurança nos limites; conferência do registro contra o enunciado; revisor restrito a restrições *hard*; `VERIFY_ROUNDS` 0 contra 1.

**Conferido em 2026-12-30**
- Por papel, somando o registro da ponte por conversa (heat): trabalho 5,35 mi, revisão 3,68 mi (36%), correções 1,15 mi. Em roof: 10,91 / 1,16 / 0,92 mi. "Chamadas" são chamadas ao modelo; o `serve_requests` do runner (117, 148, 35) conta pedidos ao contêiner da tarefa.
- Os 4 requisitos perdidos em roof: 1 por sinal de menos tipográfico (`−` lido como positivo), 2 por uma linha com cinco valores em que um não foi aceito, 1 por omissão real. Reenviando ao corretor o registro com as duas linhas reescritas, só a omissão continua faltando.
- Diferença entre o valor declarado pelo agente e o recalculado pelo corretor em heat: até 0,26% (4 grandezas). A folga que falhou era 0,10%.

## 002 — Telemetria por papel e proxy com rubric (2026-12-30)

- **Hipótese:** nenhuma; instrumentação. Prompts, ferramentas, revisor e limites iguais aos de 000.
- **Mudança:** `telemetry.py` novo; `serve.py` imprime uma linha `telemetry {json}` por fase (`worker/work`, `checker/review`, `worker/fix`) e o total no serve log, inclusive após erro ou cancelamento. Só números e rótulos fixos.
- **Score:** não medido. **Tokens/custo:** zero; só modelo simulado.
- **Validação:** com 429 injetados, os totais são iguais ao que o servidor simulado cobrou (entrada, cache lido, cache escrito, saída, raciocínio), nos backends Chat e Anthropic. `kit check --cancel-test` sem falhas para Neon e Opus 5.5 (modelo simulado); avisos só de `files` (nada commitado) e `artifacts`.
- **Limites:** tentativa que falha ou é cortada não traz uso do provedor, então aparece só em `failed_calls`. `unassigned` acusa tokens que o provedor põe no total mas não em entrada nem saída; conferir na primeira execução com o Neon.
- **Proxy:** às 3 tarefas de 001 somam-se `fire-test-validation-memo` (mecânica, 48 critérios, imagem leve, sem MCP) e `solar-supplemental-review` (elétrica, 22 critérios, ambiente MCP). Escolhidas por disciplina, número de critérios e custo, antes de qualquer nota nossa.

## 003 — Quanto o revisor rende, e primeira `rubric` (2026-12-30)

- **Hipótese:** o revisor aberto não paga o que custa. **Mudança:** nenhuma no harness. Modelo gpt-6.2-sol `high`; não prevê Neon nem Opus.
- **heat, antes do revisor:** não havia snapshot. Versão reconstruída a partir da entrega final, desfazendo as 8 linhas do registro, a seção do memorial e as notas dos desenhos: 0,385714 em todas as etapas, igual à final. Ganho do revisor: 0,000 (reconstrução; o comando de correção está cortado no log).
- **fire-test-validation-memo:** juiz Opus 5.5 via `claude` CLI, 3 leituras do mesmo arquivo: 0,548 / 0,500 / 0,548 (média 0,532). Juiz gpt-6.2-sol: 0,452 / 0,500 / 0,452. O revisor respondeu `PASS`: ganho 0,000.
- **Tokens/tempo (fire-test):** trabalho 937 mil entrada, 19,9 mil saída, 397 s; revisão 462 mil (33%), 5,7 mil, 133 s.
- **Por que perdeu pontos:** os critérios de cálculo passaram. Falharam conclusões deixadas implícitas (peso 10 cada), ausência de registro e identificador da simulação não apontada (24 de 208 pontos) e um item de lista tratado como pronto para fechar.
- **Ruído do juiz:** cerca de 0,05 entre leituras; diferença desse tamanho em uma execução não prova ganho.
- **solar-supplemental-review:** não medida. A montagem da imagem (~17 GB) passou de 43 min e foi interrompida ao desligar a máquina.

## 004 — Variantes de um mecanismo só: protocolo, escrito antes dos resultados (2026-12-30)

- **Baseline (V0):** cópia congelada com sha256. Com as opções novas desligadas, os pedidos ao modelo são iguais aos do V0, byte a byte, nos formatos Chat e Anthropic (modelo simulado, assinaturas simuladas normalizadas). O padrão do repositório continua sendo o V0.
- **V1** = V0 sem revisor (`VERIFY_ROUNDS=0`). Cada uma das outras é V1 mais um mecanismo:
  - **V2** `DELIVERY_CHECK=1`: ferramenta `check_delivery`. O agente declara arquivos, limites (texto e fonte) e um comando que lê os valores entregues; o código abre os arquivos, compara e mostra as folgas. Sem limiar próprio.
  - **V3** `EXPERIMENT_LOG=1`: ferramenta `run_experiment`, com registro das tentativas que sobrevive à limpeza de contexto e mostra o gasto. Usar, continuar ou parar é decisão do agente.
  - **V4** `FINAL_CHECK=1`: uma mensagem ao final, com o texto original da tarefa, pedindo para conferir cada item pedido na entrega.
- **Deixado de fora por vir da leitura dos corretores:** folga mínima de 0,5% e regra do sinal de menos tipográfico.
- **Medidas:** nota, tokens por fase, custo a preço do Neon, tempo. `rubric` com juiz Opus 5.5.
- **Comparação pareada:** V4 e V0 só diferem de V1 depois que o trabalho acaba; o snapshot tirado nesse ponto dá a nota de V1 na mesma execução.
- **Tarefas:** triagem em `heat-rejection-life-cycle-cost` e `fire-test-validation-memo`. Generalização em tarefas cujas falhas não foram analisadas: `landscape-sheet-revision` e `wind-diaphragm-shear`.
- **Critério para promover:** média maior que a de V1 além do ruído (juiz ~0,05, mais a variação entre execuções), em pelo menos 3 execuções por tarefa de triagem, sem piora nas de generalização, e fora da região dominada em nota × custo. Sem isso, nada muda no padrão.
- **Limite:** gpt-6.2-sol; o resultado precisa ser repetido no Neon antes da submissão.

### 004, resultados parciais (triagem; nada promovido)

Juiz Opus 5.5, 3 leituras por versão, mesma execução antes e depois da última etapa. As duas versões foram julgadas com a mesma mensagem final. Custo a preço do Neon.

| Execução | Etapa medida | Antes | Depois | Ganho | Custo da etapa | Tempo |
|---|---|--:|--:|--:|--:|--:|
| V0 `solar-supplemental-review` | revisor + correção | 0,918 | 0,918 | 0,000 | US$ 0,50 de 1,32 | 170 s |
| V4 `fire-test` r1 | checagem final | 0,484 | 0,532 | +0,048 | US$ 0,16 de 0,70 | 96 s |
| V4 `fire-test` r2 | checagem final | 0,452 | 0,548 | +0,096 | US$ 0,24 de 0,95 | 126 s |

- **Revisor (V0):** ganho 0,000 em 3 tarefas (heat por reconstrução; fire-test e solar com snapshot real).
- **Juiz:** o mesmo arquivo da solar recebeu 0,623 do gpt-6.2-sol e 0,918 do Opus 5.5. Notas `rubric` só valem com o Opus.
- **V4:** sinal positivo nas 2 execuções, pela maior parte em conclusões que passaram a ser escritas. Não basta: n=2, uma tarefa, e a nota final (0,53–0,55) é a mesma do V0 na única execução dele (0,532).

| V2 `heat` r1 | nota | custo (Neon) | tempo |
|---|--:|--:|--:|
| V0 (com revisor) | 0,386 | US$ 4,58 | — |
| V2 | 0,386 | US$ 2,52 | 1436 s |

- **V2 não melhorou a nota.** As duas falhas são as mesmas do V0: ANNEX (água, folga de 0,13% na conta do agente) e LAB (economia em 97,3% da melhor conhecida).
- O agente chamou `check_delivery` por conta própria, uma vez; a etapa final custou 0 chamadas ao modelo. A diferença de custo não é atribuível ao gate: V1 na heat não foi rodada, e é uma execução contra uma.
- **Defeito do gate:** o agente mandou a distância até o limite ("water headroom"), não o valor. Se o limite declarado foi 0 (o log corta os argumentos, então é inferência), a margem virava infinita e a linha ia para o fim, sem alerta. Corrigido no repositório: comparação com 0 aparece à parte, como margem desconhecida, e a descrição pede o valor. A V2 medida é a de antes da correção; a corrigida (V2b) ainda não foi rodada.
- O gate não tem como achar a falha do LAB: ela é de otimização, não de limite. É o alvo da V3.

## 005 — Auditoria das execuções salvas (2026-12-30, zero cota)

- **Mudança:** nenhuma. Fontes: telemetria, registro por chamada, `artifacts.json` do corretor e leituras do Opus 5.5. Uso só para diagnóstico; nenhum valor do corretor vai para o harness.
- **heat, mesma falha em 2 execuções independentes (V0 e V2):**

| Grandeza | V0 declarado / recalculado | V2 declarado / recalculado | Exigido |
|---|--:|--:|--:|
| ANNEX, água (kgal) | 12.587 / 12.608 | 12.588 / 12.608 | ≤ 12.600 |
| LAB, economia (US$) | 296.422 / 287.345 | 296.877 / 287.833 | ≥ 99% de 295.687 |
| LAB, energia (kWh) | 3.171.177 / 3.179.386 | 3.170.451 / 3.178.888 | — |

- **Correção de 001 e 004:** "ótimo insuficiente" no LAB não está provado. Pela conta do agente o projeto já superava a referência; a conta dele difere da do corretor em 0,27% na energia, e a economia, por ser diferença entre dois custos grandes, sai 3% maior. O mesmo tipo de desvio (0,17%) explica a água. Causa do desvio: desconhecida. A hipótese da V3 (faltou busca) fica mais fraca, não refutada.
- **heat, custo:** V0 sem revisão e correção custa US$ 2,51; V2 custou US$ 2,52. A economia da V2 vem toda da retirada do revisor.
- **fire-test:** os mesmos 9 critérios (84 de 208 pontos, teto de 0,596) se perdem nas entregas finais de V0, V4 r1 e V4 r2, em todas as leituras. A V4 não recuperou nenhum; ganhou critérios que o V0 já cumpria.
- **V4, ressalva:** "antes" e "depois" foram julgados com a mesma mensagem final, a de depois.
- **Tempo:** 94% é espera pelo modelo (3.267 de 3.484 s em 5 execuções). **Custo:** entrada nova 42%, saída 34%, cache 24%.
- **Validação da versão corrigida (V2b):** `kit check --cancel-test` sem falhas para Neon e Opus 5.5, com modelo simulado.

## 006 — Origem do desvio na heat e dos 9 critérios da fire-test (2026-12-30, zero cota)

- **Mudança:** nenhuma. Scripts fora do repositório, porque leem o corretor.
- **heat, LAB:** clima, cargas e horas coincidem. O desvio nasce em 1 de 180 bins (bulbo úmido 67 °F, seco 97,5 °F, 54 h), no número de chillers ligados: agente 3, corretor 2. Vale US$ 9,1 mil, praticamente toda a diferença de economia.
- **Quem está certo:** o DC-02 §6.5 pede o menor número cuja capacidade, na temperatura de operação, atenda a carga. Com 2 máquinas a água sobe a 78,3 °F e a capacidade cai a 964 t para 972,5 t de carga: não atende. O laço do corretor alterna entre 2 e 3 e para em 2 no limite de iterações. O agente segue o texto. **Não há mecanismo legítimo a criar para isso**; adaptar o harness seria ajustar ao corretor.
- **Desvio secundário:** evaporação 0,26% menor na mediana, com as mesmas entradas; causa não isolada. Na ANNEX é o candidato para a folga de água negativa.
- **fire-test:** nos 9 critérios as premissas foram lidas (até o turno 15) e nenhuma conclusão aparece nos rascunhos gravados. Não é falta de leitura; também não há sinal de texto escrito e depois removido.

## 007 — Auditoria da arquitetura contra a pontuação (2026-12-30, zero cota, nada alterado)

- **Sem visão:** nenhuma ferramenta devolve imagem; `mcp_text` troca imagens por "content not shown". Na fire-test (V0) havia 1 PNG e cerca de 11 das 35 chamadas foram para decifrá-lo por código (5 do trabalho, 6 do revisor), inclusive um OCR escrito à mão. Efeito na nota: não medido.
- **Falha de rede:** 5 novas tentativas, 230 s de espera somada, em tarefas de até 6 h. Depois disso `ModelError` sai de `solve` e a tarefa termina em erro ou com a última mensagem.
- **Tempo:** as execuções completas de hoje usaram de 7 a 24 min do limite de 360.
- **Esforço:** Neon vai em `high`; aceita `xhigh`. Não medido.
- **Prontidão:** zero execuções com Neon ou Opus reais, nenhum commit, sem `artifacts/`, sem Writeup. Prazo: 2027-01-05.

## 008: base V5 e primeiro contato com o Neon (2026-12-30, interrompido, sem nota)

- **Hipótese**: visão e retry longo, sem o revisor (ganho zero em 3 tarefas, 33% a 45% do custo), dão uma base melhor e mais barata. O julgamento passa a ser no Neon, não mais no GPT.
- **Mudança**: chaves `VISION` e `PATIENT_RETRY`, desligadas por padrão. V5 = as duas ligadas e `VERIFY_ROUNDS=0`. O `submission.yaml` do repositório ainda não mudou.
- **Testes**: com as chaves desligadas, os pedidos são idênticos aos do V0 (Gemini e Claude, modelo simulado). Imagem e retry testados nos três formatos de pedido. `kit check --cancel-test` passou para Neon e Opus com modelo simulado.
- **Neon**: acessado pelo `agy` com uma ponte local, fora do repositório. O `agy` acrescenta instruções próprias, então o resultado é próximo do oficial, não idêntico.
- **`fire-test`, Neon `high`**: parada a pedido do usuário após 34 respostas em 2,6 min. Até ali: 91.795 tokens novos, 684.858 de cache e 13.828 de saída, cerca de US$ 0,59 (estimativa mínima: algumas respostas vieram sem contagem). Sem nota.
- **Descontinuadas, sem nota**: V3 em `heat` e V5 em `fire-test` no GPT. A primeira tentativa da V5 falhou porque o checkpoint congelava o container na partida; corrigido.
- **Conclusão**: nenhuma sobre qualidade. A V5 ainda não tem evidência para ser promovida.

## 009: auditoria do corpus público do Kaggle (2026-12-30 e 31, zero cota, nada alterado)

- **Fontes**: dataset `ghazarosbarseghyan91/ple-harness-audit-corpus` (versão de 2026-12-31) e três notebooks: `ghazarosbarseghyan91/ple-harness-audit-daily`, `hosseinbadrnezhad/ple-harness-audit-corpus-etl-eda-visualize-model`, `devraai/ple-harness-trajectory-and-reward-audit`. Código e saída publicada foram lidos, não executados aqui. As estatísticas principais foram refeitas com script próprio.
- **O que o corpus é**: uma execução por tarefa do Pi 1.1.0 com Opus 5.5, sem as saídas das ferramentas. As notas batem com o manifesto do template oficial em 29 de 29 tarefas (média 0,4912). Com n = 1 por tarefa, não separa efeito de ruído.

**Correlação (não é ganho)**

| Achado do Barseghyan | Releitura |
|---|---|
| 56 hipóteses até 30/12, 25 "aceitas" com \|rho\| ≥ 0,3 e p ≤ 0,1 | Sem correção para testes múltiplos |
| `max_repeat`, rho −0,55, o sinal mais forte | Artefato: 65% dos comandos estão cortados em 200 caracteres. Nas 3 trajetórias completas conferidas há 0 repetições reais |
| `writes_after_verify` | Sem as 2 execuções cortadas e as 3 de outro lote: rho −0,31, p = 0,13 |
| `final_len` | No mesmo recorte: rho 0,30, p = 0,15 |
| Regras aos pares | A nota define o alvo. Passam 20 de 36; embaralhando os rótulos passam 8,1 em média |

- **Notebook do Hossein**: agrupa arquivos por tamanho e comprimento de texto (KMeans, k = 8, silhueta 0,42). Lê só `deliverable_files.csv` e não usa a nota. Não traz evidência sobre pontuação.
- **Notebook do devraai**: o classificador de zeros acerta 0,897, contra 0,862 de responder sempre "não zero", e acha 1 de 4 zeros. A regressão usa `gate_band`, que é derivado da própria nota.

**Ganho estimado (pelo autor, nunca executado)**: impedir término sem entregável +0,042; reverificação final +0,031. O primeiro supõe que 2 tarefas zeradas recuperem a mediana.

**Ganho experimental**: nenhum dos três notebooks tem. O nosso é a checagem final da V4, +0,048 e +0,096 (uma tarefa, n = 2), e o revisor, 0,000 em 3 tarefas.

**Cruzamento com as nossas execuções**
- **Zeros por falta de arquivo, 2 de 29 no template**: `foundation-strategy` terminou num comando sem resultado gravado, no passo 73, sem tocar na pasta de saída. `solar-witness-test-package` recebeu o resultado do passo 22 e o modelo não continuou. Causa não registrada nos dois.
- **O nosso código tinha caminhos para o mesmo desfecho**: aceitava qualquer texto final sem olhar o disco, e um pedido recusado pelo provedor encerrava a tarefa.
- **`heat`**: o LAB parece falhar também com outro modelo e outro harness (inferido da nota 0,692), o que reforça a entrada 006.
- **`fire-test`**: pela minha leitura, não a do juiz, o memorando do template cobre 5 dos 9 critérios que sempre perdemos (44 pontos, cerca de 0,21). Modelo, visão e tamanho diferem, então a causa não está isolada.
- **Visão**: o template abriu imagens em 23 de 29 tarefas. As nossas execuções com nota não tinham visão.
- **Decisão**: atacar primeiro o término sem entregável. É defeito de código com desfecho conhecido (nota 0), e não depende das correlações acima.

## 010: entregável conferido no disco (2026-12-31, modelo simulado, sem nota)

- **Hipótese**: parte dos zeros vem de execuções que terminam sem arquivo. O código consegue detectar isso sem conhecer a tarefa.
- **Mudança**
  - Antes de aceitar o fim, o código procura no disco os arquivos que o enunciado cita e abre os novos. Se falta um, ou um não abre, devolve ao agente, no máximo 2 vezes. Reserva 600 s para isso.
  - Pedido recusado pelo provedor reinicia a conversa a partir dos arquivos, no máximo 2 vezes. Antes encerrava a tarefa.
  - A retentativa de falha de rede vai até o fim do tempo, sem chave. `VERIFY_ROUNDS=0` e `VISION=1` no `submission.yaml`.
  - Removida a ferramenta `check_delivery` (V2). O código ficou menor.
- **Regra testada nas 29 tarefas públicas**: dos nomes citados e ausentes da entrega, só `Municipal_Witness_Test_Package.docx` nunca aparece em nenhuma saída da execução. É uma das duas que zeraram. A outra cita `submission.zip`, mas ali o nome aparece nas saídas, então esta leitura não prova que o arquivo faltava no disco.
- **Testes**: 8 em `tests/`, todos passam. No código anterior com o revisor desligado, 5 falham, entre eles parar no meio, pedido recusado e zip corrompido.
- **Infra**: `kit check --cancel-test` passou para Neon e Opus 5.5, 30 chamadas simuladas e nenhum HTTP 400. A busca levou 0,02 s e 0,32 s nas duas imagens de tarefa disponíveis.
- **Score e custo**: não medidos. Execução que entrega tudo não ganha chamada extra. Nome que é só exemplo (`CALC_P.csv`) custa uma chamada.
- **Limites**: não cobre queda do próprio serviço nem do avaliador. Se o enunciado não cita nome de arquivo, qualquer documento novo fora de `/tmp` conta como entrega, inclusive um rascunho. Visão ligada e revisor desligado são decisão do plano, ainda sem nota que as sustente.

## 011: fechamento que escreve a conclusão e nomeia o que falta (protocolo escrito em 2026-12-31, antes das execuções)

- **Hipótese**: memorando perde ponto por conclusão não escrita, alcance não declarado e registro ausente não nomeado. Uma releitura final dirigida a isso recupera parte.
- **Por que agora**: nos dados brutos do `redline` (Opus 5.5, 3 execuções contra 2), as etapas extras rendem +0,134 ± 0,042 em memorandos, mas só +0,042 em 3 tarefas de mecânica. A nossa V4, com texto genérico, deu +0,048 e +0,096 em uma tarefa. `redline` e `veritas` chegaram à regra de nomear o registro ausente.
- **Mudança**: texto novo da mensagem `FINAL`, e `FINAL_CHECK=1` no `submission.yaml`. Removida a ferramenta `run_experiment` (V3), que nunca teve nota.
- **Desenho**: antes e depois do fechamento na mesma execução, 3 leituras do Opus 5.5 por versão, cada versão com a própria mensagem final. Trabalho em gpt-6.2-sol `high`.
- **Tarefas**: `fire-test` uma vez, como diagnóstico, fora da decisão porque conhecemos os critérios. Decidem `les-mesh-resolution`, `fire-solve-convergence` e `footing-settlement-verification`, 2 execuções cada. Os critérios das três não foram lidos.
- **Decisão (6 pares)**: fica ligado com ganho médio ≥ 0,04 e no máximo 1 par pior por mais de 0,05. Desliga com ganho < 0,02. Entre os dois, mais uma execução em cada tarefa de mecânica, e fica com média total ≥ 0,03. Se custar mais de 25% dos tokens, encurta antes de promover.
- **Não prova**: que o ganho se repete no Neon ou no Helium.

## 012: resultado longo que pode ser relido (2026-12-31, modelo simulado, sem nota)

- **Hipótese**: cortar o meio de uma saída sem dizer onde lê-lo gasta chamadas de releitura e deixa trechos sem leitura.
- **Evidência**: 15 de 128 chamadas de ferramenta cortadas nas conversas gravadas: 11 de 95 no GPT (4 execuções) e 4 de 33 no Neon (1 execução), que depois releu vários dos mesmos documentos página a página. Todos os cortes vieram do `bash`; `read_file` não foi chamado nenhuma vez. Efeito na nota: desconhecido.
- **Mudança**: acima de 30 mil caracteres, a saída inteira vai para um arquivo em `/tmp` e o aviso traz o comando `sed -n 'A,Bp' arquivo`. Em `read_file` o aviso aponta para o próprio arquivo, então não foi criado parâmetro de trecho. A descrição do `bash` avisa do limite. Acima de 100 KB o avaliador já entrega a saída incompleta, e agora o agente é avisado. O limite não mudou.
- **Fontes**: o `bash` do Pi grava a saída inteira e informa o caminho. No SWE-agent (arXiv 2405.15793), mostrar o arquivo todo rendeu menos que uma janela de 100 linhas (12,7% contra 18,0%), com GPT-4 Turbo; por isso o limite não subiu.
- **Testes**: 5 novos, 3 deles falham no código anterior; 17 de 17 passam. `kit check --cancel-test` passou para Neon e Opus 5.5 sem HTTP 400; nele, o modelo simulado perdeu um trecho, seguiu o comando do aviso e o leu.
- **Score e custo**: não medidos.

## 013: les-mesh no Neon, primeira nota com o modelo de submissão (2026-12-31)

- **Hipótese**: a nota de 0,183 (GPT) se repete no Neon. Leitura fixada antes: até 0,30 repete; 0,43 ou mais está na faixa pública.
- **Configuração**: commit `e7f236a`, Neon `high` pelo `agy` (que acrescenta instruções próprias), 1 execução, juiz Opus 5.5 com 3 leituras por versão.
- **Nota**: 0,524 antes do fechamento e **0,622** depois (+0,098), iguais nas 3 leituras. A mediana pública é 0,53.
- **Custo**: US$ 5,20 a preço de tabela (trabalho 3,80, fechamento 1,40). O fechamento usou 21% dos tokens e 27% do custo. As 130 chamadas são 90 respostas reais do modelo: a ponte divide uma resposta com várias ferramentas em várias, e as 40 extras aparecem sem contagem. Os totais batem com os eventos brutos do `agy`. Cota: 7 pontos da semana, 19 da janela de 5 h.
- **Tempo**: 22 min de agente, 6,5 milhões de tokens, 2 recomeços por notas. No GPT foram 6 min e 1,1 milhão.
- **Saídas cortadas (012)**: 9 em 126 chamadas de ferramenta. Nenhuma das 6 cópias salvas do `bash` foi lida: o agente extraiu de novo os documentos de origem. A correção não mostrou uso neste caso.
- **Não prova**: por que a nota subiu. Mudaram o modelo e o corte, e é uma execução contra uma. O +0,098 é um par; o protocolo de 011 pede 6, no GPT.

## 014: o pedido em andamento sobrevive ao recomeço (2026-12-31, modelo simulado, sem nota)

- **Defeito**: ao recomeçar, a conversa trazia só a tarefa e as notas. O fechamento, o aviso de arquivo faltando e as correções do revisor se perdiam, salvo se o modelo os citasse nas notas. Na 013 ele citou.
- **Segundo defeito**: se o contexto estourava durante o pedido de notas, o pedido sumia e a resposta seguinte do modelo virava as notas.
- **Mudança**: `Agent` guarda o último pedido em `request`, e `restart` o repete literalmente. Nenhuma regra nova no prompt, nenhuma chamada extra. O limite de 150 mil não mudou.
- **Fontes**: arXiv 2608.11242: os compactadores retêm em média 17% das restrições do usuário; guardá-las fora do resumo leva a mais de 90%. arXiv 2611.25673: com retenção de 10%, o acerto cai para 56,7%. São outros agentes e compressões; não preveem ganho aqui.
- **Testes**: 6 novos, 5 deles falham no código anterior; 23 de 23 passam. `kit check --cancel-test` sem falhas para Neon e Opus 5.5, sem HTTP 400.
- **Score e custo**: não medidos.

## 015: o registro de requisitos é o que trava a nota de projeto (2026-12-31, corretores locais, sem cota)

- **Pergunta**: por que quase todas as entradas públicas ficam perto de 0,3 nas tarefas de projeto.
- **Medida**: 8 entradas públicas, 8 tarefas de projeto, corrigidas aqui com os corretores das próprias tarefas. No `seismic`, 6 das 8 cumprem todas as restrições *hard* e mesmo assim levam `G=0`, por linha que falta no registro. Com o registro completo e o mesmo projeto, iriam de 0,27 a 0,32 para 0,80 a 0,83 (calculado). No `roof-deck`, 3 das 8 estão no mesmo caso.
- **Prova**: no `roof-deck`, acrescentar só as 2 ou 3 linhas que faltavam e corrigir de novo deu 0,357 para **0,846** (`veritas`), 0,329 para **0,831** (`aegis`) e 0,371 para **0,830** (`freehand`).
- **Como a linha falta**: em 116 faltas *hard* nas duas tarefas, 89 citam o documento e a cláusula certos, mas sem um dos valores que ela declara (no `seismic` a cláusula é casada pelo corretor de forma frouxa, então 89 é teto; no `roof-deck` são 33 de 41). O agente registra o valor que governa e omite o que não governa, ou o resultado da tabela e não o coeficiente.
- **O que não funciona**: completar os registros por script, com todo número das cláusulas citadas. O recall subiu em parte deles, mas a nota mal mudou ou caiu: um número errado anula a linha inteira, e só as primeiras 150 são lidas.
- **Mudança**: um item na conferência final (`FINAL`): reabrir cada cláusula aplicada, uma linha por valor declarado, nada que a fonte não diga, e prioridade ao que limita o projeto se houver teto de linhas. Vale para qualquer lista de requisitos com fonte; não cita tarefa, documento nem valor.
- **Onde não basta**: `wind` (7 entradas), `mv-conveyance` e `roof-deck` (5 de 8) também têm falha de projeto.
- **Score do harness**: não medido. As provas são teto do que o registro vale, não efeito do texto no Neon. O texto nasceu de falhas em tarefas de dev, então pode render menos nas ocultas. Ele também muda o fechamento medido na 011: pares novos não se somam aos antigos.

## 016: orçamento de tempo próprio (2026-12-31)

- **Problema**: o `roof-deck` no Neon passou de 1 h (execução com a 015). A primeira entrega saiu em 25 min, com 87 chamadas e US$ 4,80. Nos 36 min seguintes, 78 chamadas e US$ 4,09 foram para otimizadores de custo. A versão nova só saiu 40 min depois da primeira e baixou o custo do projeto em 0,3% (objetivo de 0,7663 para 0,7686, no máximo +0,0014 na nota).
- **Causa**: o prompt dizia 360 minutos e mandava melhorar o objetivo. O modelo gera 132 tokens/s; não era lentidão da ponte nem da máquina.
- **O que havia a ganhar**: o objetivo da primeira entrega já era 0,7663. O melhor entre as 8 entradas públicas é 0,7666.
- **Mudança**: `WORK_MINUTES=40` para o trabalho, e é esse número que o modelo vê. A conferência final e cada devolução têm 15 min próprios. Espera por queda do provedor não conta. Nenhum texto novo no prompt.
- **Testes**: 4 novos, 2 deles falham no código anterior; 27 de 27 passam. Um pegou erro na primeira versão: a espera do provedor consumia o orçamento.
- **Score e custo**: não medidos. Os 40 min são um palpite com base em duas execuções (22 min no `les-mesh`, 25 min até a entrega aqui). O risco é cortar cedo tarefa mais longa, como `mv-conveyance`.

## 017: a conferência final recupera o registro no Neon (2026-12-31)

- **Desenho**: `roof-deck` no Neon, com o código da 015. Parei a execução na verificação final, por cota, congelei o container e rodei só a conferência a partir do estado e da conversa reais. Um par, corretor de código, sem ruído de juiz.
- **Resultado**: 0,286 para **0,357**. Das 6 restrições *hard* que perdiam crédito só pelo registro, 5 foram recuperadas. O registro foi de 122 para 144 linhas (o teto é 150), e as linhas erradas de 3 para 5.
- **Custo**: 5 min, 33 chamadas, US$ 1,11.
- **O que ainda zera `G`**: (a) uma linha antiga que junta quatro limites ficou como estava, e um número recusado pelo corretor anulou os outros três; (b) uma falha de projeto: a sucção relatada foi a pressão da tabela (74,2 psf), e o corretor quer a demanda da combinação 0,9D + 1,0W (67,9). Sem as duas, a nota seria 0,847 (calculado).
- **Mudança**: o item agora manda dividir a linha que junta vários valores. Ainda não medido.
- **Não virou regra**: o caso (b). É leitura de um termo ambíguo em uma tarefa; uma regra só para ele seria ajuste ao dev.
- **Limites**: uma tarefa, um par, e o texto nasceu desta mesma tarefa. Falta repetir em outra tarefa com registro.

## 018: a ponte local escondia resultados longos (2026-12-31, auditoria sem cota)

- **Achado**: o `agy` corta sozinho todo resultado de ferramenta acima de cerca de 10 mil caracteres e aponta para um arquivo fora do container, que o modelo não alcança. Nas execuções `les-mesh` (013) e `roof-deck` (017), 94 de 330 resultados foram cortados sem o harness saber.
- **O que isso invalida**: a 013 e a 017 dizem ou sugerem que a cópia salva da 012 não teve uso. O nosso aviso existia em 17 resultados e chegou ao modelo em 0. A 012 continua sem medida no Neon.
- **O que fica em dúvida**: notas, custo e número de recomeços no Neon. Na submissão o modelo vê até 30 mil caracteres: lê mais por chamada e enche a conversa mais depressa. O par da 017 continua valendo como comparação, porque o corte valia nos dois lados.
- **Correção**: só nos testes locais, `TOOL_RESULT_CHARS` de 9.500 na cópia de teste, para o nosso aviso chegar. Falta conferir na próxima execução. A submissão não passa pelo `agy` e não muda.
- **Limite de 150 mil tokens**: simulei limites maiores com as duas execuções. 300 mil custaria de 12% a 15% mais, com menos recomeços. A conta herda o corte da ponte, então não decide nada; o limite fica como está.
- **Defeito da 016**: o prazo de um comando olhava o tempo da tarefa e podia passar do orçamento em até 10 min. Agora respeita o orçamento. 1 teste novo, que falha no código anterior.

## 019: sete defeitos achados em revisão de código (2026-12-31, modelo simulado, sem nota)

- **Origem**: `/code-review` das mudanças 012 a 018. Nenhum dos sete foi visto em execução real; todos foram reproduzidos em teste.
- **Orçamento de 40 min (016)**
  - A resposta em andamento era descartada no fim do orçamento, com horas sobrando. Agora o orçamento só impede chamadas novas; a que já corre tem até 15 min a mais (`GRACE_SEC`), sem invadir a reserva final da tarefa. O resumo final tem o tempo dele mesmo depois desse atraso.
  - Um comando no fim do orçamento podia receber 1 s. Agora recebe ao menos 120 s. Antes disso continua valendo o limite da 018.
  - Chamada que falha por queda do provedor devolve ao orçamento também o tempo dela, não só a espera.
  - Sem limite de tempo na tarefa, uma queda permanente repetia para sempre. Agora desiste depois das 5 esperas, como antes da 016.
  - O revisor (`VERIFY_ROUNDS=1`, desligado na submissão) e as correções dele têm 15 min cada.
- **Mensagem final**: um comentário ao lado de uma chamada de ferramenta podia substituir o resumo pronto. Nas etapas seguintes ao trabalho, só uma resposta completa o substitui.
- **Resultados longos (012)**
  - Em texto de uma linha só, o comando sugerido devolvia o mesmo corte. Agora, com linhas longas, o aviso usa bytes: `tail -c +N arquivo | head -c M`.
  - Meio emoji na saída trocava o resultado inteiro por um erro. Agora só o caractere inválido é trocado, antes de salvar e de enviar ao modelo.
- **Testes**: 11 novos, 10 deles falham no código anterior; 39 de 39 passam.
- **Infra**: `kit check --cancel-test` passou para Neon e Opus 5.5 com modelo simulado, 20 chamadas em cada e nenhum HTTP 400.
- **Custo possível**: até 15 min a mais por etapa quando uma resposta está em andamento. Os 15 min são palpite, não medida.
- **Limite conhecido**: um provedor mudo perto do fim do orçamento é cortado pela tolerância e tratado como fim do tempo, não como queda.
- **Score e custo**: não medidos.

## 020: chamadas de ferramenta paralelas e fechamento sem tool_choice (2026-12-31)

- **Hipótese**: chamadas independentes de ferramenta emitidas no mesmo turno serializavam esperas externas; executá-las no limite de oito do protocolo reduz a latência do lote. Uma escolha explícita para desativar ferramentas não é necessária no fechamento e evita incompatibilidade entre provedores.
- **Mudança**: lotes rodam com concorrência máxima de oito, preservando a ordem dos resultados e associando imagens à chamada que as produziu. Turnos sem ferramentas agora omitem as definições das ferramentas e `tool_choice` nos backends Chat e Anthropic.
- **Fontes consultadas**: `docs/competition.md` e referências/achados já registrados sobre o PLE (arXiv 2610.30537) e o SWE-agent (arXiv 2405.15793); o protocolo permite até oito pedidos simultâneos. O artigo Oppi solicitado não pôde ser carregado neste ambiente.
- **Validação**: 67 testes unitários passam, incluindo chamadas paralelas limitadas a oito, ordem/imagens pareadas e payloads de fechamento sem opções de ferramenta. `kit check` e dev set não rodaram: o clone vizinho necessário não está acessível nesta sessão.
- **Score, custo e latência real**: não medidos; nenhum modelo ou tarefa de dev foi executado.

## 021: ferramentas em ordem, cache preservado e entrega grande sem falso defeito (2026-12-31)

- **Origem**: análise dos PRs #1 e #2, que entraram sem `kit check`. Corrige a 020; o resto dos dois PRs fica.
- **Ferramentas em paralelo (020)**
  - Quatro `edit_file` no mesmo arquivo respondiam "replaced" e só o último ficava salvo. Gravar um script e rodá-lo na mesma resposta falhava.
  - Nas 15 conversas gravadas do Neon, 46 de 305 respostas com ferramentas trazem mais de uma chamada, e 5 dessas 46 dependem da ordem.
  - O ganho seria de no máximo 220 s em 1.643 s de ferramentas; só com leituras, 32 s. As chamadas voltam a rodar em ordem.
- **Fechamento sem as ferramentas (020)**
  - As definições vêm antes da conversa no cache; sem elas, o prefixo muda. Isso atingia também as notas de compactação, que nas 7 gravadas leram de 135 mil a 150 mil tokens do cache: de US$ 0,38 a 0,43 a mais por compactação, se nada fosse lido do cache.
  - A documentação da Anthropic diz que mudar as ferramentas invalida tudo. No Neon é inferência.
  - Voltam `tools` e `tool_choice: none`. O que dá 400 no Opus é a escolha forçada, não `none`.
- **Streaming**: fragmento sem id e sem nome abria uma chamada sem nome. Agora continua a anterior, e um `{}` provisório dá lugar aos argumentos reais. Visto só com dados sintéticos.
- **Entrega grande**: arquivo acima de 10 MB, ou zip que abre em mais de 200 MB, voltava ao agente como defeito. Agora só vai para o log. Se um zip não pôde ser lido, os nomes que faltam também não são cobrados, pois podem estar dentro dele.
- **Testes**: 11 novos ou reescritos falham no código da 020; 74 de 74 passam.
- **Infra**: `kit check --cancel-test` passou para Neon e Opus 5.5 com modelo simulado, 40 chamadas ao todo e nenhum HTTP 400. Com compactação forçada, o código da 020 recebe 400 do simulador no Opus, porque ele amarra a assinatura do raciocínio às ferramentas; este código não recebe.
- **Score e custo**: não medidos.

## 022: logs sem conteúdo da tarefa (2026-12-31)

- **Problema**: o `AGENTS.md` proíbe registrar conteúdo das tarefas. O log levava até 400 caracteres dos argumentos de cada ferramenta, até 2.000 da resposta do revisor e as mensagens de erro, que podem citar o pedido.
- **Mudança** (parte do PR #3, ajustada)
  - Ferramenta: só o nome e, em `mcp_call`, o nome da ferramenta MCP se ela estiver no catálogo. O PR gravava também os nomes dos argumentos, que vêm do modelo.
  - Erro do modelo: categoria, código HTTP, tipo do erro e os campos do pedido que a mensagem cita. O PR deixava só a categoria, e um 400 ficava sem causa.
  - Erro inesperado: tipo e linhas do código onde aconteceu, sem a mensagem.
  - Revisão: só o tamanho.
- **O que se perde**: pouco. As linhas do harness não trazem mais os comandos, mas o `relay.log` do kit local já grava cada comando e a sua saída.
- **Infra**: `kit check --cancel-test` passou para Neon e Opus 5.5 com modelo simulado, 40 chamadas ao todo e nenhum HTTP 400.
- **Testes**: 5 novos e 1 alterado falham no código anterior; 79 de 79 passam.
- **Score e custo**: não medidos; nenhum texto enviado ao modelo mudou.

## 023: baseline real do código atual no Neon (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: o orçamento de 40 min (016 e 019), os PRs do Copilot e as correções 021 e 022 só rodaram com modelo simulado.
- **Checagem final desligada** (`FINAL_CHECK=0`), por decisão do usuário: a regra da 011 pedia 6 pares e nenhum foi feito. Os pares que existem são todos positivos, mas não atendem a regra: `fire-test` no GPT +0,048, +0,096 e +0,067 (o último, com o texto atual, não estava registrado aqui), `les-mesh` no Neon +0,098 e `roof-deck` no Neon +0,071. Só volta com ganho líquido por ponto de cota.
- **Recalcular limites por prompt**: descartado por decisão do usuário, sem medida. A V2, parente próxima, não mudou a nota da `heat`.
- **Ponte local corrigida** (fora do repositório; a submissão não passa por ela)
  - O `agy` corta cada resultado em cerca de 10 mil bytes: 112 de 368 nas conversas gravadas. Dividir em blocos ou recursos não evita o corte.
  - Agora a ponte entrega partes de até 9.500 bytes, e o modelo pede a seguinte com `more_output`, que a própria ponte responde. Nada se perde, e o harness roda sem alteração, com o limite de 30 mil.
  - Prova com o Helium `low`: três códigos escondidos em 28.799 caracteres; antes, 0 de 3; agora, 3 de 3. A ponte também passou a contar cortes.
  - Diferença que sobra em relação à submissão: resultado longo custa chamadas a mais.
- **Desenho**: `roof-deck-design`, Neon `high`, 1 execução, corretor de código. Freio em 8 pontos da cota semanal, 30% da janela de 5 h ou 4 GB livres no C:.
- **Comparação**: a execução da 015 antes da conferência final deu 0,271 na primeira entrega e 0,286 na última, com US$ 10,14. Uma contra uma, com a ponte diferente: diz onde o código está, não prova ganho.
- **Leitura fixada antes**: a execução é válida se terminar em `done` e com 0 cortes.
- **Resultado** (commit `f5695ca`): **0,329**, terminou em `done`, 0 cortes em 28 resultados longos. Execução válida pela leitura fixada acima.

| | 015, antes da conferência final | 023 |
|---|--:|--:|
| Nota da primeira entrega | 0,271 | 0,329 |
| Nota da última entrega | 0,286 | 0,329 |
| `hard_pass_rate` | 0 | 0 |
| `objective_raw` | 0,769 | 0,767 |
| Custo | US$ 10,13 (178 respostas) | US$ 7,41 (120 respostas; as 13 extras no registro são chamadas que a ponte divide) |

- **Tempo e cota**: 37,8 min de trabalho; 7 pontos da cota semanal (38% para 31%).
- **O que zera `G`**
  - H19, projeto: o modelo soma 0,9D à resistência e relata a pressão da tabela como demanda (74,2). O corretor desconta 0,9D da demanda (67,9). A verificação física é a mesma; muda o número relatado. É a mesma causa (b) da 017, agora em duas execuções.
  - S07, projeto: cenário governante errado em uma zona. Causa não investigada. **Correção (029)**: a S07 é *soft*; custa crédito parcial e não fecha `G`.
  - H08, H11 e H12: cumpridas no projeto, sem crédito no registro.
- **Depois da primeira entrega** (cerca de 27 min): ao menos US$ 2,1 e 6 linhas a mais no registro, com a mesma nota. Combina com a 016.
- **O que isto não diz**: uma contra uma, com ponte, texto e código diferentes. A diferença de 0,04 não prova ganho.

## 024: parar na primeira entrega completa (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: a cota semanal restante (31 pontos, mais 100 em 04/01) dá cerca de 4,5 por tarefa para as 29; a `roof-deck` custou 7. Seguir depois da primeira entrega não rendeu nessa tarefa (016 e 023).
- **Mudança**: `STOP_ON_DELIVERY=1`. Depois de cada resposta com ferramenta, o código olha o disco; se todos os arquivos que a tarefa nomeia existem e abrem, pede o resumo final e encerra. O prompt troca "escreva cedo, depois melhore" por "monte e confira em `/tmp`, e ponha os arquivos no lugar por último", porque com a regra antiga o corte pegaria um rascunho.
- **Quando não corta**: a tarefa não nomeia arquivo (caso da `fire-test`), ou todos os nomeados já existiam no início (tarefas de edição).
- **Risco conhecido**: a evidência é só da `roof-deck`. Na `les-mesh`, o arquivo saiu na primeira de três conversas, e a nota desse rascunho não foi medida.
- **Testes**: 5 novos; suíte completa com 84 de 84. `kit check --cancel-test` passou para o Neon, sem HTTP 400. Com o corte a tarefa simulada acaba antes do `cancel`, enviado aos 45 s, então o simulador precisou demorar nesse estágio. Com o Opus não foi repetido.
- **Desenho**: `roof-deck-design`, Neon `high`, 1 execução, mesma ponte da 023. As execuções anteriores já eram em `high`, então a única diferença é o corte com o seu texto.
- **Leitura fixada antes**
  - Previsão: na 023, a primeira entrega veio com US$ 5,28 de 7,41 (71%), o que dá cerca de 5 pontos, acima dos 4,5.
  - Cobertura: até 4 pontos, destrava as 29 tarefas; 5 ou mais, não basta.
  - Nota: compara com 0,329. Uma execução não separa queda de ruído; só uma nota perto de zero ou uma entrega inválida reprova o corte.
- **Opus 5.5 pelo `agy`**: texto longo, chamadas paralelas e imagem funcionam (3 de 3 códigos, todas as respostas certas). Mas dois diálogos curtos levaram a cota semanal de Claude de 100% para 93%, então ela não cobre nem uma tarefa. A API real segue sem teste: não há chave nesta máquina.
- **Resultado** (commit `c211680`): **0,271**, terminou em `done`, 0 cortes da ponte. O corte disparou uma vez, na primeira entrega completa.

| | 023, sem corte | 024, com corte |
|---|--:|--:|
| Nota | 0,329 | 0,271 |
| Custo | US$ 7,41 | US$ 6,16 (−17%) |
| Cota semanal | 7 pontos | 5 a 6 (31 para 26; uma leitura marcou 25) |
| Primeira entrega, desde a primeira resposta | cerca de 25 min | cerca de 34 min |
| Famílias sem crédito no registro | 3 | 7 |
| `objective_raw` | 0,767 | 0,752 |

- **Leitura pela regra fixada**: não destrava a cobertura (passou de 4 pontos). A nota não reprova o corte, mas é menor, e uma execução contra uma não separa isso de ruído.
- **Por que economizou menos que o previsto**: com o novo texto o modelo entregou mais tarde. Parte do refino saiu de depois da entrega para antes dela.
- **O que zera `G` agora**: só o registro (H01, H05, H08, H11, H12, H15 e H21). A H19 passou, então o erro do 74,2 não acontece sempre: 2 de 3 execuções no Neon.
- **Efeito colateral**: nada fica salvo até o fim; uma interrupção antes disso valeria zero.

## 025: conferência final religada, corte desligado, e um plano de rotas descartado (2026-12-31, sem cota)

- **Mudança**: `FINAL_CHECK=1` e `STOP_ON_DELIVERY=0` no `submission.yaml`, por decisão do usuário. Isso reverte a escolha da 023 e a mudança da 024. O código fica igual.
- **Por que**
  - Conferência: 5 de 5 pares positivos, média de +0,076. Três são a mesma tarefa, e a regra de 6 pares da 011 continua sem ser cumprida.
  - Corte: não chegou à meta de 4 pontos de cota (gastou de 5 a 6) e deixa a entrega para o fim. A nota menor (0,271 contra 0,329) é uma execução contra uma e não prova queda.
- **Descartado: Helium em projeto e Neon em memorando.** A submissão declara um modelo só, e a chave recusa os outros com 403 (`docs/competition.md`, seção 7). A escolha entre Helium e Neon vale para as 56 tarefas.
- **Helium é elegível**: o Kaggle foi atualizado e agora lista 14 modelos, com ele.
- **Score e custo**: não medidos com esta combinação. Conferência ligada e corte desligado custam mais por tarefa que a 024.
- **Testes**: 84 de 84 passam, em containers isolados. Rodados direto nesta máquina eles travam, porque a busca de entregáveis parte de `/` e varre `/mnt/c`; no container da tarefa esse disco não existe.
- **Infra**: `kit check --cancel-test` passou para Neon, Opus 5.5 e Helium com modelo simulado, 51 chamadas ao todo e nenhum HTTP 400.

## 026: configuração atual em elétrica e em projeto fora da `roof-deck` (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: a combinação da 025 nunca rodou em modelo real, e o Neon não tem nota em elétrica (18 das 56 ocultas).
- **Desenho**: `lv-cable-sizing`, Neon `high`, 1 execução, `submission.yaml` da 025, juiz Opus 5.5, mesma ponte da 023. A tarefa é de elétrica e usa a mesma fórmula com portão `G`, então junta duas execuções do plano em uma. Imagem leve.
- **Freio**: 8 pontos da cota semanal, 30% da janela de 5 h ou 4 GB livres no C:.
- **Comparação**: GPT, 0,87 a 0,92 sem os itens do juiz (001). Outro modelo, com revisor e sem conferência final.
- **Leitura fixada antes**
  - Válida se terminar em `done`, com 0 cortes da ponte.
  - `G`: abaixo de 0,5, separar registro de projeto por família. Acima de 0,8, o portão abre fora da `roof-deck`, e o `G=0` não é geral.
  - Conferência final: comparar a entrega salva antes dela com a final, se o corretor local permitir.
- **Não prova**: nada sobre memorandos de elétrica, nem a média da disciplina. É uma execução.
- **Resultado**: **0,833**, terminou em `done`, 0 cortes da ponte. Execução válida.

| Versão no disco | Nota | Linhas no registro | Custo do trecho (preço de tabela) |
|---|--:|--:|--:|
| Primeira entrega (19:58) | 0,8329 | 78 | US$ 5,03 |
| Fim do trabalho (20:06) | 0,8329 | 99 | US$ 1,98 |
| Depois da conferência final (20:12) | 0,8329 | 123 | US$ 1,38 |

- **Portão**: aberto em 21 de 22 itens. As *hard* do registro foram todas creditadas. O item fechado (`B-08`) é falha de projeto (F15), não de registro. O `G=0` da `roof-deck` não é geral.
- **Conferência final**: ganho **0,000** neste par. São agora 6 pares: 5 positivos e 1 nulo, média de +0,063. Ela acrescentou 24 linhas ao registro, e nenhuma valeu ponto: as 6 famílias sem crédito são as mesmas nas três versões.
- **Depois da primeira entrega**: US$ 3,36 de 8,39 (40%) sem mudar a nota. É a terceira execução em que isso rende pouco ou nada (016 e 023 na `roof-deck`).
- **O que falta para 1,0**: 0,07 por requisitos sem crédito, 0,07 por custo do projeto acima da referência do corretor e cerca de 0,02 pelo `B-08`.
- **Cota e tempo**: 7 a 8 pontos da semana (26% para 19%, 18% logo depois); 34 min.
- **Contra o GPT**: 0,87 a 0,92 na 001. O GPT teve 22 de 22 itens com portão aberto. Modelo e código diferentes, uma execução cada.
- **Desvio do protocolo**: o freio da janela de 5 h passou de 30% para 10% no meio, para não perder a execução. O semanal não mudou.

## 027: Helium na `roof-deck` (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: o Helium é elegível e custa cerca de um terço do Neon no placar oficial, mas não tem nota neste harness.
- **Desenho**: `roof-deck-design`, Helium `high`, 1 execução, código e opções da 025; só o modelo muda. Mesma ponte e freio da 024.
- **Leitura fixada antes**: a comparação com o Neon não é limpa, pois nenhuma das notas dele (0,271, 0,329 e 0,357) usou a combinação da 025. Medir custo, cota e se as *hard* passam. Só nota perto de zero ou protocolo quebrado reprova o Helium; diferença menor que 0,15 não decide.
- **Resultado**: **0,300**, terminou em `done`, 0 cortes da ponte. Não reprova o Helium pela leitura fixada; a diferença para o Neon é menor que 0,15 e não decide.

| Versão no disco | Nota | `objective_raw` | Linhas no registro | Custo do trecho |
|---|--:|--:|--:|--:|
| Primeira entrega (20:42) | 0,300 | 0,695 | 99 | US$ 1,37 |
| Fim do trabalho (20:53) | 0,286 | 0,763 | 114 | US$ 3,26 no total, com a linha de baixo |
| Depois da conferência final (20:58) | 0,300 | 0,763 | 148 | |

- **Custo**: US$ 4,63 (Neon: 7,41 na 023 e 6,16 na 024). Usou mais tokens que o Neon (14,5 milhões contra 7,3 na 023), a metade do preço. Cota: 4 pontos da semana (19% para 15%), contra 7 e 5 a 6. Tempo: 22 min.
- **O que zera `G`**: o mesmo do Neon. Cinco famílias sem crédito só no registro (H01, H11, H12, H15, H21), mais H19 no projeto. A S07 também falha, mas é *soft* e não fecha `G` (corrigido na 029). A H19 piorou depois da primeira entrega.
- **Conferência final**: +0,014. Recuperou uma família (H08).
- **Depois da primeira entrega**: 70% do custo para terminar com a mesma nota.
- **Soma dos pares com a 026 e a 028**: 8 pares, 7 positivos e 1 nulo, média de +0,058. Projeto: 3 pares, +0,071, 0,000 e +0,014.
- **Desvio do protocolo**: o freio da janela de 5 h foi para 3%, porque a execução começou antes da renovação.

## 028: conferência final em tarefa nova, no GPT (protocolo escrito em 2026-12-31, antes da execução)

- **Desenho**: `fire-solve-convergence`, gpt-6.2-sol `high`, código e opções da 025, 1 execução. Entrega antes e depois da conferência, 3 leituras do Opus 5.5 em cada, cada uma com a própria mensagem final.
- **Leitura fixada antes**: ganho de 0,04 ou mais apoia a conferência em tarefa nova; menos de 0,02, ou perda, pesa contra. Um par sozinho não decide (regra da 011).
- **Freio**: 40% da janela de 5 h do Codex.
- **Execução descartada**: a primeira foi cortada após 5 chamadas, porque o freio contava o uso total da janela do Codex (já em 49%), não o desta execução. As três notas 0,0 dela não valem. O freio passou a contar só o gasto próprio.
- **Resultado** (segunda execução): **+0,072**, apoia a conferência pela leitura fixada.

| Leitura do Opus 5.5 | Antes | Depois |
|---|--:|--:|
| 1 | 0,426 | 0,566 |
| 2 | 0,519 | 0,550 |
| 3 | 0,504 | 0,550 |
| Média | 0,483 | 0,556 |

- **O que é firme**: um critério de 8 pontos em 129 (+0,062) passou de 0 em 3 para 3 em 3 leituras: nomear os dados que faltam. O resto é variação do juiz, que na versão de antes foi de 0,09 entre leituras.
- **O que a conferência não recuperou**: 8 critérios, 52 pontos em 129, falham em todas as leituras das duas versões com peso 3 ou mais.
- **Custo**: US$ 0,68 de 1,52 a preço do Neon (45%), e 56% dos tokens. Passa do teto de 25% dos tokens da 011. Tempo: 356 de 780 s.
- **Soma dos pares até aqui**: 7 pares, 6 positivos e 1 nulo, média de +0,065. Memorandos: 5 pares, +0,076. Projeto: 2 pares, +0,071 e 0,000. Três dos pares de memorando são a mesma tarefa.

## 029: parada seguida da conferência, e linhas do registro com vários valores (2026-12-31, sem cota, sem nota de modelo)

- **Por que**: H11 e H12 ficaram sem crédito na 023, na 024 e na 027. O corretor local mostra a mesma causa nas três: os limites da cláusula 10.2 foram postos em uma linha só ("2 chapas, 3 padrões, 12 zonas, 14 retângulos, módulo de 6 ft"). O 14 não está entre os valores que o corretor aceita para a cláusula, e um número recusado anula a linha inteira.
- **Conferido sem cota**: as mesmas entregas, só com essa linha separada em uma por limite, no corretor local.

| Entrega | Nota | Só essa linha separada | Todas as linhas com dois ou mais valores separadas |
|---|--:|--:|--:|
| 023 | 0,329 | 0,357 | 0,343 |
| 024 | 0,271 | 0,300 | 0,286 |
| 027 | 0,300 | 0,329 | 0,243 |

- **O que isso diz**: +0,028 em cada uma, e `G` continua fechado nas três por outras famílias. Separar tudo é pior; na 027 o registro passou do teto de 150 linhas. Por isso o verificador só aponta linhas com três ou mais valores, no máximo 20, e lembra do teto.
- **H19 não é erro de transcrição**: a demanda de sucção informada (74,2 psf) é a pressão líquida da zona de vento, e o corretor espera 67,9. É a definição da grandeza, não cópia errada.
- **Mudança**
  - `verify_delivery.packed_rows`: acha essas linhas em qualquer tabela com colunas `clause` e `value` (csv, xlsx ou dentro de zip). A conferência final recebe a lista e o modelo corrige. O código não altera a entrega.
  - `STOP_ON_DELIVERY=1` junto com `FINAL_CHECK=1`. A 024 só testou a parada sem a conferência.
  - A parada só vale se a tarefa pede dados ou desenhos que não existiam no início. Memorando não é cortado, porque a nota da primeira entrega em memorando nunca foi medida.
- **Economia esperada**: o trabalho entre a primeira entrega e a conferência. US$ 1,98 de 8,39 na 026 (24%), cerca de 1,95 de 4,63 na 027 (42%) e 2,13 de 7,41 na 023 (29%). Os 40% e 70% citados antes incluíam a conferência.
- **Validação**: 91 testes passam. `kit check --cancel-test` passa com modelo simulado para Neon, Opus 5.5 e Helium, com 51 chamadas e nenhum 400.
- **Não provado**: que o modelo separa as linhas quando recebe a lista, e que a parada com a conferência mantém a nota. Falta uma execução real.

## 030: parada seguida da conferência, no Neon (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: a 029 nunca rodou em modelo real. A 024 (parada sem conferência) teve 7 falhas só de registro, contra 3 na 023 (sem parada).
- **Desenho**: `roof-deck-design`, Neon `high`, 1 execução, código do commit da 029, mesma ponte da 023 e da 024, corretor de código.
- **Freio**: 8 pontos da cota semanal, 3% da janela de 5 h ou 60 GB livres no C:.
- **Custo esperado**: US$ 6,4 a 6,7, contra 7,41 na 023. A 023 não teve conferência, então a queda esperada é de 10% a 14%.
- **Válida se**: termina em `done`, 0 cortes da ponte, a parada dispara uma vez e a conferência roda.
- **Leitura fixada antes**
  - Até 3 falhas só de registro, com H11 e H12 creditadas: a 029 fica.
  - 6 ou mais falhas só de registro: `STOP_ON_DELIVERY` volta a 0; a lista de linhas fica.
  - 4 ou 5, ou H11 ou H12 sem crédito: inconclusivo; a 029 fica.
- **Não prova**: diferença de nota entre 0,271 e 0,357 está dentro do que já variou.

**Resultado (2026-12-31, 22:30): 0,844. A 029 fica.**

| | Antes da conferência | Final |
|---|--:|--:|
| Nota | 0,286 | **0,844** |
| Linhas do registro (erradas) | 78 (1) | 148 (1) |
| *Hard* creditadas no registro | 74% | **100%** |
| Falhas só de registro | 7 (H04, H05, H07, H08, H11, H12, H19) | **0** |
| `objective_raw` | 0,764 | 0,764 |

- **Válida**: `done`, 0 cortes da ponte, uma parada, conferência com 16 linhas na lista. O corretor local repete as duas notas. Os arquivos do corretor não aparecem nos pedidos ao modelo.
- **Por que funcionou**: o projeto já cumpria todas as *hard* antes da conferência, com a mesma função objetivo. Só o registro mudou, e isso abriu `G` pela primeira vez nesta tarefa. S07 continua falhando.
- **Custo**: US$ 8,40, **acima** dos 6,4 a 6,7 previstos e dos 7,41 da 023. O trabalho custou 6,74 e a conferência 1,66. A parada não deu a economia esperada. Cota: 6 a 7 pontos da semana.
- **Risco**: 148 linhas, a 2 do teto de 150 que o corretor lê. Passar do teto derruba a nota (029).
- **Não prova**: é uma execução. A lista de linhas e o resto da conferência agiram juntos, então não se sabe quanto coube a cada um. Uma falha *hard* a mais levaria a nota para perto de 0,37.

## 031: Helium em memorando (protocolo escrito em 2026-12-31, antes da execução)

- **Por que**: 30 das 56 ocultas são memorandos (inferência) e o Helium não tem nota em nenhum.
- **Desenho**: `les-mesh-resolution`, Helium `high`, 1 execução, mesmo código da 030; só `model_api` muda. Entrega antes e depois da conferência, 3 leituras do Opus 5.5 em cada.
- **Freio**: 5 pontos da cota semanal. Só começa com 6 ou mais.
- **Comparação**: Neon, 0,524 antes e 0,622 depois (013). Não é limpa: a 013 usou código mais antigo e a ponte que cortava resultados longos (018).
- **Leitura fixada antes, média das 3 leituras finais**
  - 0,53 ou mais: o Helium vira candidato, a confirmar em mais 2 ou 3 tarefas.
  - De 0,40 a 0,53: não decide; o Neon fica.
  - Abaixo de 0,40: o Neon fica.

**Resultado (2026-12-31, 22:48): 0,524 antes e 0,524 depois. Não decide; o Neon fica.**

- **Leituras**: as seis dão 0,524, com os mesmos critérios aprovados. São seis avaliações diferentes, não uma repetida: os textos do juiz diferem.
- **Conferência**: mudou o documento e nenhum critério (+0,000). Custou US$ 0,86 de 2,41 (36%).
- **Comparação**: o Neon fez 0,524 antes e 0,622 depois, com código mais antigo. As duas primeiras entregas empatam; a diferença veio da conferência.
- **Custo**: US$ 2,41, 0 cortes da ponte. Cota: cerca de 2 pontos da semana.
- **Desvio do protocolo**: o piso de 6 pontos foi liberado para 3 durante a execução da 030, mas não fez diferença: restavam 8.
- **Soma dos pares da conferência**: 10 pares, média de +0,102. Sem a 030, 9 pares e +0,051.

## 032: correções do code review da 029 (2026-12-31, sem cota, sem nota de modelo)

- **Por que**: a revisão do commit `51fb528` apontou 7 problemas na lista de linhas e na parada.
- **Mudança**
  - `packed_rows` ignora tabelas com coluna `parameter`. Na `lv-cable-sizing`, a conferência podia mandar dividir uma tabela de cálculo que deve ter uma linha por parâmetro.
  - Só tabelas contam no limite de 20 arquivos, e as que a tarefa nomeia vêm primeiro. Um arquivo ilegível não esconde os seguintes. As linhas com mais valores vêm primeiro, somando todas as tabelas.
  - `is_package`: se falta entregar um documento para leitor (`.docx`, `.doc`, `.pptx`), o trabalho não é cortado, mesmo com planilha junto.
  - `FINAL`: contar as linhas e ficar dentro do teto da tarefa.
- **Não mudei**: "split a row that holds several". A revisão pedia o limiar de 3 valores, com base na 027 (0,300 para 0,243). Mas a 030 rodou com esse texto e foi de 0,286 para 0,844. O risco é o teto de linhas, e é ele que o texto novo trata.
- **Conferido**: os testes novos falham no código anterior e passam neste; 96 de 96 no total. `kit check --cancel-test` passa com modelo simulado para Neon, Opus 5.5 e Helium, com 51 chamadas e nenhum 400.
- **Não provado**: efeito na nota. Nenhum modelo rodou com esta versão.

## 033: Sonnet 5.6 na `roof-deck-design` (protocolo escrito em 2027-01-01, antes da execução)

- **Por que**: o Kaggle aceita `claude-sonnet-5-6`, e no placar oficial ele tem média de 0,509 a US$ 10,97 nos 7 harnesses, contra 0,493 a US$ 13,62 do Neon. Nunca rodou neste harness.
- **Bloqueio para submeter**: o `kit check` público ainda recusa esse id. Esta execução só diz se vale insistir.
- **Desenho**: 1 execução, esforço `high`, código do commit `877c2aa`, corretor de código. O modelo vem do `claude` CLI por uma ponte local, sem as ferramentas dele. Um filtro na ponte tira e-mail e nome de usuário do que o modelo escreve.
- **Freio**: 92% da cota semanal do Claude ou 2 h.
- **Comparação**: Neon na 030, 0,844 a US$ 8,40. Não é limpa: a 030 usou o código anterior à 032, e a ponte do Claude põe um aviso do CLI no contexto.
- **Leitura fixada antes**
  - Todas as *hard* creditadas: candidato; confirmar em uma tarefa elétrica e um memorando.
  - Uma ou duas *hard* sem crédito: não decide.
  - Três ou mais: o Neon fica, sem nova execução.

**Resultado (2027-01-01, 02:09): 0,314. O Neon fica, sem nova execução do Sonnet nesta tarefa.**

| | Antes da conferência | Final |
|---|--:|--:|
| Nota | 0,286 | 0,314 |
| Linhas do registro | 83 | 150 |
| *Hard* só de registro | H01, H05, H08, H15 | H05, H15 |
| *Hard* de projeto | H12, H19 | H12, H19 |

- **Por que falhou**: 4 *hard* sem crédito. Duas são do projeto: 28 células de zona dentro de uma abertura da cobertura (H12) e a demanda gravitacional da Z3 em 160,9 contra 144,7 (H19). A conferência corrigiu parte do registro e nenhum erro de projeto.
- **Válida**: `done`, 50 chamadas, 0 erros, uma parada, conferência com 6 linhas na lista.
- **Custo**: US$ 2,61 pelo CLI, a preço de tabela, contra 8,40 do Neon na 030. 50 chamadas contra 157. Um ponto da cota semanal do Claude.
- **Não prova**: é uma execução. O Neon fez 0,271, 0,329 e 0,357 nesta tarefa antes do 0,844, então 0,314 cabe na variação dele. A regra diz para não insistir, não que o Sonnet seja pior.

## 034: Sonnet 5.6 em memorando de mecânica (protocolo escrito em 2027-01-01 03:17, antes da execução)

- **Por que**: a organização confirmou o Sonnet 5.6 na Etapa 2 (US$ 2 / 10 / 0,10). Mecânica é o maior grupo das ocultas (23 de 56), e ele não tem nota em memorando.
- **Desenho**: `les-mesh-resolution`, Sonnet 5.6 `high`, 1 execução, código de `877c2aa`; só o modelo muda. Entrega antes e depois da conferência, 3 leituras do Opus 5.5 em cada. Ponte própria, separada da fila.
- **Freio**: 92% da semana do Claude ou 95% da janela de 5 h. Início em 85% e 55%.
- **Comparação**: Helium 0,524 (031, código quase igual) e Neon 0,622 (013, código antigo e resultados cortados).
- **Leitura fixada antes, média das 3 leituras finais**
  - 0,60 ou mais: o Sonnet vira o candidato principal, a confirmar com o Neon nas mesmas tarefas após 04/01.
  - De 0,50 a 0,60: empate com os dois; decide o custo, e a comparação continua.
  - Abaixo de 0,50: o Neon continua na frente.
- **Limite**: a variação entre execuções já chegou a 15,4 pontos. Uma execução não fecha a escolha. O juiz é da mesma família do Sonnet, mas é o modelo oficial da competição.
- **Primeira tentativa, sem nota (03:17 a 03:30)**: parada pelo freio de disco enquanto a imagem era refeita; o modelo não fez nenhuma chamada. A limpeza de cache de 31/12 tinha apagado as camadas, e o C: caiu de 77 para 62 GB. A segunda usa a imagem já pronta, com o mesmo hash do ambiente (`c7b29cfc9db3f534137a`).

**Resultado (2027-01-01, 03:42): 0,537 antes e 0,634 depois da conferência, iguais nas 3 leituras. Pela leitura fixada, o Sonnet passa de 0,60.**

- **Desvio do protocolo**: a execução não terminou em `done`. O freio de disco, que deixei a 0,5 GB do espaço livre, parou a conferência após 18 chamadas, quando o modelo olhava as páginas prontas. Os arquivos julgados são os recolhidos na parada; as duas versões usam a mensagem final de antes da conferência. A nota vale para os arquivos, não para uma execução completa.
- **Custo**: US$ 1,23 até a parada, a preço fixado (46 chamadas). Neon: US$ 5,20 (013). Helium: US$ 2,41 (031).
- **Conferência**: +0,098. Recuperou o critério 9 (onde registrar o fechamento). São 12 pares, 10 positivos e 2 nulos.
- **O que falta**: critérios 4, 7, 11 e 12 (30 de 82 pontos). Três deles, 24 pontos, são a mesma coisa: o documento já resolve e o memorando passa a decisão à revisora, ou deixa em aberto.
- **Quatro modelos, mesmo defeito**: os critérios 4 e 12 falham no GPT, no Neon, no Helium e no Sonnet. A `FINAL` já diz "What the documents settle is decided, without passing it on to someone", e isso não bastou.
- **Contra os projetos**: o mesmo modelo abre o portão em 1 de 5 tarefas de projeto (036). A escolha do modelo final continua aberta.

## 035: `seismic-diaphragm-shear` no Sonnet 5.6, execução da fila (2027-01-01, 02:54 a 03:23)

- **Desenho**: 1 execução, código de `877c2aa`, esforço `high`, corretor de código. Feita para gerar artefato; não tinha leitura fixada antes.
- **Resultado**: **0,271**, `mean_p` 0,676 e `G` fechado nos 7 itens.
- **Registro**: 189 linhas, nenhuma errada, e só 60% das *hard* com crédito. Das 12 *hard* que faltam, 11 citam a cláusula certa sem o valor que o corretor espera; 1 não cita a cláusula. Refeito no corretor local. É o padrão da 015 (89 de 116).
- **O que isso diz**: número de linhas não mede cobertura. Esta tarefa não tem teto de linhas, e a conferência final rodou.
- **Projeto**: uma falha em 1 dos 7 itens (cisalhamento na zona Z7, 347 contra 333 plf).

## 036: `wind-diaphragm-shear` no Sonnet 5.6, execução da fila (2027-01-01, 03:23 a 03:38)

- **Desenho**: igual ao da 035. Sem leitura fixada antes.
- **Resultado**: **0,267**, `mean_p` 0,667 e `G` fechado nos 7 itens.
- **Projeto e cálculo**: G11, F9, F10 e F12 falham nos 7 itens; F6 em 4; F1, F5 e F7 em 1 cada. Aqui o registro não é a causa única: 88% das *hard* têm crédito e nenhuma linha está errada.
- **Ressalva não verificada**: dois tópicos do Kaggle (772627 e 772200) relatam erro de sinal no corretor desta tarefa, na linha de parede E2. Não conferi se ele explica F9, F10 ou F12.
- **Sonnet em projeto até aqui**: portão aberto em 1 de 5 tarefas (`lv-cable-sizing`).

## 037: quadro de decisão e evidência na conferência de memorandos (protocolo escrito em 2027-01-01, antes da execução)

**Hipótese**: um quadro em `/tmp`, com uma linha por questão e por conclusão (fonte, evidência, disposição, alcance, ação, dado faltante e a frase correspondente no documento), recupera critérios que a `FINAL` atual não recupera.

**O que as falhas salvas dizem antes do teste** (4 memorandos com critérios, última versão de cada um):

- Soma dos pontos perdidos: 206. Conclusão **não escrita**: cerca de 122 (59%). Conclusão escrita e **errada ou condicional**: cerca de 84 (41%), e dentro dela decisão resolvida que foi repassada ou deixada aberta: 16 (8%). A classificação é minha, pelas razões do juiz.
- Na `les-mesh`, o Sonnet leu e citou a regra que resolve a questão, e mesmo assim escreveu "Only you can settle". O erro ali é de julgamento, não de registro.
- A `FINAL` já pede causa, alcance, trabalho feito e planejado, e o que não é afetado. A `fire-test` perde justamente isso.

**Desenho**: mesma conversa e mesmos arquivos gravados da 028 (`fire-solve-convergence`, GPT, esforço `high`), retomados no instante em que a conferência começa. Controle: a mensagem gravada, sem mudança. Tratamento: a mesma mensagem com o quadro no fim. 3 execuções independentes por braço, em paralelo, 1 leitura do Opus em cada. Compactação desligada nos dois braços, porque a 028 terminou a conferência em 150 mil tokens.

**Limites**: testa o quadro na conferência, não antes da redação. Uma tarefa, um modelo que não pode ser submetido. Arquivos de `/tmp` da execução original não existem na retomada, igual nos dois braços.

**Leitura fixada** (diferença entre as médias dos braços):

| Resultado | Decisão |
|---|---|
| +0,05 ou mais, e as 3 do tratamento acima da média do controle | Repetir em outro memorando antes de mudar o harness |
| Entre 0 e +0,05, ou braços misturados | Não muda o harness |
| Abaixo de 0 | Hipótese refutada nesta forma |

**Resultado (2027-01-01): controle 0,563, quadro 0,540 (−0,023). Hipótese refutada nesta forma. O harness não muda.**

| Execução | 1 | 2 | 3 | Média | Desvio | Tempo médio | Saída média |
|---|--:|--:|--:|--:|--:|--:|--:|
| Controle | 0,581 | 0,558 | 0,550 | 0,563 | 0,016 | 394 s | 18,2 mil tokens |
| Quadro | 0,496 | 0,558 | 0,566 | 0,540 | 0,038 | 521 s | 24,3 mil tokens |

- **Válida**: as 6 responderam, o quadro foi escrito nas 3 do tratamento (16 a 32 mil bytes) e em nenhuma do controle. A diferença é menor que a variação entre execuções: não prova que o quadro piora, só que não há ganho à vista, a 32% mais tempo e 34% mais saída.
- **10 critérios falharam nas 6 execuções** (13, 18, 19, 22, 23, 24, 30, 32, 33 e 35; 54 de 129 pontos). O quadro não recuperou nenhum deles.
- **Por que não funcionou**: o quadro registra o que o modelo já concluiu. Três quadros deram a rugosidade do vento como "settled", embora a norma exija que ela venha do registro do local e ela só apareça numa anotação do log. O número de contornos da malha foi lido e não entrou em nenhum quadro. Nos dois casos o dado estava na conversa; faltou a pergunta.
- **Causa provável, não testada**: o modelo aceita um valor ou uma cobertura sem conferir a origem que a norma exige e sem dizer o que o dado não cobre.
- **Limites**: conferência, não redação; uma tarefa; GPT. O quadro antes da redação continua sem teste.
- **Cota**: o Codex foi de 19% a 72% da janela e de 17% a 26% da semana nas 6 execuções.

## 038: onde estamos contra as entradas públicas, e Opus 5.6 no nosso harness (2027-01-01; protocolo escrito antes da execução)

**Medida sem cota**: 180 `artifacts/manifest.json` públicos com nota (148 distintos) e o placar oficial. As notas dos manifestos são declaradas pelos autores, com juízes diferentes.

- **Nas nossas 13 tarefas**: média 0,591. Mediana pública nas mesmas: 0,237. Entre 74 entradas que têm as 13, 2 estão acima. Uma delas (0,730) traz um resolvedor por tarefa pública, o que não vale nas ocultas.
- **A nossa média é otimista**: usa a melhor execução por tarefa e mistura 3 modelos. Na `roof-deck`, o Neon fez 0,271, 0,329, 0,357 e 0,844; com a média das quatro no lugar do 0,844, a nossa cai para 0,561. As entradas públicas de topo ficam entre 0,55 e 0,61 nas mesmas tarefas.
- **Projeto trava todo mundo**: mediana do Neon público de 0,286 na `roof-deck`, 0,286 na `seismic` e 0,279 na `wind`. Abrir o portão com regularidade é o que separaria uma entrada das outras.
- **Placar oculto, média dos 7 harnesses**: Opus 5.6 0,525, Sonnet 5.6 0,509, Neon 0,493, Opus 5.5 0,473, Helium 0,463. Em mecânica (23 tarefas): 0,476, 0,465, 0,444, 0,402 e 0,411.
- **Ponto cego**: o Opus 5.6 lidera o placar, é elegível e nunca rodou aqui. 8 das 13 notas vêm do GPT, que não pode ser submetido.

**Execução**: Opus 5.6, esforço `high`, mesmo código, pela ponte do `claude` CLI. Ordem: `les-mesh-resolution`, `roof-deck-design`, depois as outras que o Sonnet já tem (`heat`, `seismic`, `wind`, `lv-cable`).

**Leitura fixada**: uma execução por tarefa varia 15,4 pontos, então 6 tarefas não separam dois modelos próximos. O placar (168 execuções por harness) pesa mais. O Opus 5.6 vira o modelo final se a média das 6 não ficar mais de 0,05 abaixo da do Sonnet nas mesmas 6 (0,457) e o custo médio ficar abaixo de US$ 10. Senão, decide-se entre Sonnet e Neon.

## 039: o que o nosso harness faz de diferente, e se isso atrapalha (2027-01-01, sem cota)

- **Mesmo modelo, contra entradas públicas** (notas declaradas pelos autores). Neon: `les-mesh` 0,622, mediana pública 0,427; `lv-cable` 0,833 contra 0,773; `roof-deck` 0,343 na mediana de 4 contra 0,286. Helium: `les-mesh` 0,524 contra 0,524; `roof-deck` 0,300 contra 0,264. Nenhum sinal de que o harness atrapalhe. Só 3 tarefas, quase todas com uma execução.
- **Tempo**: o trabalho levou de 3 a 38 min, com limite de 40. Só uma execução chegou perto. O limite não cortou trabalho; o modelo para antes.
- **Compactação aos 150 mil tokens**: acontece de 1 a 6 vezes em quase todo projeto. Duas entradas públicas fortes usam 480 mil e cerca de 1 milhão. A de 0,844 compactou 5 vezes, então não é causa única.
- **Esforço**: usamos `high`. O padrão oficial é `xhigh` no Neon e `max` nos Claude. Nunca comparado aqui.
- **`roof-deck`, 5 execuções**: 1 abriu o portão. As outras perderam de 4 a 7 das 21 famílias *hard*, quase sempre por registro; H19 (demanda informada diferente da recalculada) é erro de cálculo em 3 das 4.
- **Valor perdido na compactação?** No Sonnet, as capacidades de 115,2 e 344,2 kip foram lidas, sumiram das notas, foram lidas de novo depois e mesmo assim não entraram no registro. A falha ali é de seleção, não de memória. Um caso, não prova geral.

## 040: diagnóstico das perdas por componente (2027-01-01, sem cota, nada alterado no harness)

- **Base**: melhor nota de cada uma das 13 tarefas de `writeup/figures.py`, média 0,591: 7 do GPT, 5 do Sonnet e 1 do Neon. Corrige a 038, que dizia 8 do GPT. Peso das ocultas: 30 memorandos e 26 projetos (inferência de `docs/plano-2027-01-05.md`). São tetos de perda, não ganhos previstos.

| Componente | Perda média na amostra | Peso estimado nas ocultas |
|---|--:|--:|
| Memorando: conclusão ausente ou errada (5 tarefas) | 0,368 | 0,197 |
| Projeto: portão `G` fechado (8 tarefas) | 0,30 | 0,14 |
| Projeto: custo, com portão aberto | 0,09 | 0,04 |

- **Memorandos pesam mais que o portão** nesta conta, ao contrário do `CLAUDE.md` e do writeup. A margem é pequena para a amostra.
- **Portão**: fechado em toda execução com nota de `heat`, `eor`, `seismic` e `wind`. Na `eor-review-corrections` (0,380) o registro é perfeito, e um subtotal errado (F15) zera os 34 itens.
- **Custo**: `foundation-strategy` (0,726) e `frame-extension-method` (0,778) têm `p` = 1 e `G` = 1; toda a perda é de custo. A saturação da otimização só foi medida na `roof-deck` e na `lv-cable`.
- **Falta na 035**: D1, D2, D3 e D7 (*soft*, conferência de cálculo) falham nos 7 itens da `seismic`. Não é só registro.
- **Conferência final**: +0,096 em 12 pares; +0,054 sem a 030.
- **Pontos cegos**: `877c2aa` nunca rodou no Neon; nenhum código foi repetido no Neon; 15 das 29 tarefas sem nota; `high` nunca comparado com `xhigh` ou `max`; origem do erro em memorando rastreada só na `fire-test`.

**Estado ao desligar a máquina (2027-01-01, 04:17)**

- **Fila do GPT**: `data-hall-device-takeoff` estava em andamento, sem nota. Faltam `mv-conveyance-study`, `data-hall-mep-routing-offset`, `data-hall-mep-routing` e `data-center-site-model`.
- **Fila do Opus 5.6 (038)**: agendada para 06:21, não começou. Ordem: `les-mesh-resolution`, `roof-deck-design`.
- **Para retomar**: as filas não voltam sozinhas. A do GPT pula tarefa que já tem pasta: mover antes `../ple/runs/q-data-hall-device-takeoff` e `q-division-26-specifications` (parada pelo freio de disco, sem nota).

## 041: artefatos de 14 tarefas, writeup atualizado e modelo simulado refeito (2027-01-01, sem cota)

- **Artefatos**: de 4 para 14 tarefas, importadas com `kit artifacts --from`. GPT 8, Sonnet 4, Neon 1 e Helium 1. Média com o Opus 5.5: 0,606 (a `solar` entra com 0,918, da 004; o manifesto traz 0,623, do juiz GPT). Com as 15 ausentes em zero: 0,293.
- **Versão do harness**: 7 das 14 são anteriores ao `877c2aa`: `fire-solve`, `solar`, `roof-deck`, `les-mesh`, `fire-test`, `landscape` e `engineers-estimate`. O commit `56bda4a` citava só duas entre as dez que importou; eram três, com a `engineers-estimate`.
- **Custo do Sonnet refeito** pelos tokens gravados, a US$ 2 / 10 / 0,10: `roof-deck` 2,04 (a 033 dizia 2,61, valor do CLI), `les-mesh` 1,23, `lv-cable` 2,22, `heat` 3,86, `seismic` 2,26 e `wind` 2,01. Não inclui acréscimo por escrita de cache, que somaria de 6% a 9%.
- **Correções no writeup**: a execução de 0,844 foi a quarta do Neon na `roof-deck`, não a primeira real; a figura de falhas não mostrava o portão fechado da `eor-review-corrections`; a figura agora usa as entregas de `artifacts/`.
- **Modelo simulado**: refeito fora do repositório, em `~/.cache/ple-codex-relay/sim/model.py`. Responde 400 a assinatura alterada, resultado de ferramenta sem par e esforço inválido.
