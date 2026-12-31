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
