# Physical-Engineering's Last Exam: dossiê da competição

Consultado em 2026-12-29. As regras podem mudar: confira o Kaggle antes de submeter.
Itens marcados **[inferência]** são conclusões nossas, não texto oficial.

## 1. Formato e calendário

| | |
|---|---|
| Organização | Google LLC, no Kaggle (hackathon, sem leaderboard próprio) |
| Prêmios | US$ 250 mil, 100 mil e 50 mil |
| Benchmark | 85 tarefas: 29 públicas (dev) e 56 ocultas; até 6 h cada |
| Início | 2026-11-09 |
| **Prazo final** | **2027-01-05 23:59 UTC** |
| Fim da Etapa 1 | 2027-01-19 |
| Resultado da Etapa 2 | 2027-01-26 |
| Time | até 5 pessoas, 1 submissão (editável até o prazo; rascunho não conta) |

## 2. Etapa 1: Writeup (100 pontos, eliminatória)

Os 100 melhores avançam. A nota só volta a importar como desempate na Etapa 2.

| Critério | Pontos | O que mostrar |
|---|--:|---|
| Insight e análise de falhas | 25 | Falhas reais no dev, ablações controladas ("de A para B"), ideias que não deram certo |
| Raciocínio de engenharia | 25 | Uma tarefa de dev passo a passo, comparada ao fluxo de um engenheiro licenciado |
| Eficiência e escala | 20 | Score × orçamento, onde satura, espaço restante |
| Generalização entre modelos | 15 | Pelo menos 2 modelos no dev, de preferência de famílias diferentes, com tabela comparativa |
| Clareza e visuais | 15 | Para leitor de ML sem base em engenharia; achado principal no início |

Rodar Neon e Opus cobre "famílias diferentes". `experiments.md` é a matéria-prima dos três primeiros critérios.

### Checklist da submissão

- [ ] Writeup com até 2.000 palavras, cobrindo os 5 critérios, com imagem de capa
- [ ] 3 figuras: diagrama de arquitetura, gráfico score × custo, quebra de falhas nas 29 tarefas de dev
- [ ] URL do GitHub em Project Links e SHA de 40 caracteres no topo do Writeup
- [ ] Na raiz: `submission.yaml`, `serve.py`, `harness.py`, `LICENSE` (Apache-2.0 ou MIT), `README.md`, `artifacts/` descompactado
- [ ] `kit check` e `kit artifacts` passando no commit submetido
- [ ] Repo privado: instalar o GitHub App `ple-submission` e torná-lo público no encerramento
- [ ] Declarar no Writeup o modelo e o juiz locais, se diferentes dos oficiais

Os `artifacts/` podem ser gerados com outro modelo (inclusive próprio), trocando `model_api` antes do commit, desde que isso seja documentado. Os organizadores os reavaliam com o juiz oficial.

## 3. Etapa 2: execução oculta

1. Build do commit (até 30 min) e smoke test.
2. Avaliação dos `artifacts/` e reexecução ao vivo de uma amostra do dev. Falha de reprodutibilidade ou saída hardcoded desclassifica.
3. 56 tarefas × 3 execuções independentes (168 no total): score médio e custo médio pelos preços de tabela do Google Cloud.

Ganham os 3 maiores scores médios **dentro da fronteira de Pareto**, com média mínima de 0,138. Falhas do avaliador e rate limits são repetidos sem penalidade. HTTP 400, crash e timeout do agente contam contra.

| Disciplina | Total | Dev | Oculto |
|---|--:|--:|--:|
| Estrutural | 10 | 4 | 6 |
| Civil | 18 | 9 | 9 |
| Elétrica | 27 | 9 | 18 |
| Mecânica | 30 | 7 | **23** |

Mecânica é 24% do dev e 41% do teste oculto; a média simples do dev a sub-representa. Vale acompanhar também uma média ponderada por disciplina **[inferência]**.

## 4. Pontuação

Tipos de grader no dev (`eval/dev_set.yaml`): 14 `rubric`, 12 `checks`, 3 `checks-judge`.

**Tarefas com restrições e objetivo** (as que têm `tests/paper_score.py`), por item entregue:

```
s  = 0.4·p + 0.6·G·O'
p  = fração das restrições atendidas
G  = 1 se TODAS as restrições hard forem atendidas, senão 0
O' = clip((O − O_naive) / (1 − O_naive), 0, 1)
```

- Projeto apenas conforme, sem otimização, tende a ficar em ~0,4. O resto vem de otimizar sem quebrar nenhuma *hard*.
- O grader também confere o registro de restrições: cláusula, valor e documento de origem.

**Exceções:** roteamento MEP com um clash *hard* ou fileira não atendida vale 0; modelo de site inviável vale no máximo 0,5.

**Rubric:** média ponderada de critérios binários (21,4 por tarefa em média). Números que sustentam a conclusão pesam muito (10, no exemplo do paper) e apresentação pesa pouco (1). O juiz é o Claude Opus 5.5 e lê também o `final_message`. Formatos que ele extrai: texto, Office e PDF; ODT/ODS só aparecem pelo nome.

## 5. O que o paper mostra sobre falhas

Fonte: arXiv 2610.30537, nas 85 tarefas.

- 23,2% das execuções, somando todos os pares, pontuam 0. Dessas, 70,4% entregaram arquivos que o grader zerou, 25,3% não entregaram nada avaliável e 4,3% estouraram tempo ou quebraram.
- Opus 5.5 no Claude Code: itens cumprem 91% das restrições, mas só 41,3% cumprem todas as *hard*.
- Tarefas coautoradas (projeto): 39,3M tokens e 97 min. De especialista (memorandos): 15,6M e 31 min.
- Média de 61 arquivos por tarefa, com revisões obsoletas e folhas irrelevantes de propósito. Decidir qual documento governa vem antes de calcular.
- Ruído: a mesma tarefa varia 15,4 pontos em média entre 3 execuções, e 105 de 595 células variam 30 ou mais. A média das 85 tarefas varia só 0,3 a 1,8 ponto (desvio-padrão).

Consequência **[inferência]**: ganho em uma tarefa com uma execução não é evidência. Compare médias de várias tarefas e repita antes de concluir.

### Implicações para o harness [inferência]

1. Extrair todas as restrições com cláusula, valor e fonte, classificando as *hard*, antes de projetar.
2. Verificar cada *hard* com código sobre o arquivo final, reaberto do disco, não sobre a memória do modelo.
3. Otimizar o objetivo só depois de viável, guardando a última versão viável.
4. Gravar um entregável válido cedo e nunca substituí-lo por um pior.
5. Ler desenhos como imagem quando o texto extraído não bastar.
6. Suportar MCP: 12 tarefas de dev rodam em ambientes com aplicações via MCP, com catálogos de até centenas de ferramentas (~500 KB).

## 6. Modelos, custo e a escolha estratégica

Leaderboard oficial, 56 tarefas ocultas, custo por tarefa. Fronteira considerando só modelos patrocinados, na faixa relevante:

| Modelo (harness) | Score | US$/tarefa | Tempo |
|---|--:|--:|--:|
| Gemini 3.8 Flash (agy) | 0,275 | 2,60 | 40 min |
| Gemini Helium (pi) | 0,444 | 2,93 | 40 min |
| Gemini Helium (hermes) | 0,467 | 3,21 | 29 min |
| Gemini Helium (opencode) | 0,484 | 3,24 | 29 min |
| Gemini 4 Neon (agy) | 0,507 | 10,13 | 53 min |
| Gemini 4 Neon (claude-code) | 0,519 | 10,71 | 52 min |
| Gemini 4 Neon (hermes) | 0,525 | 18,13 | 76 min |

- **Opus 5.5 fica fora da fronteira em todos os 7 harnesses.** O melhor score é 0,486 a US$ 14,87 e o mais barato custa US$ 12,87; o Neon no claude-code (0,519 a US$ 10,71) domina todos. Ele serve bem como segundo modelo do Writeup; submetê-lo exige que o nosso harness inverta essa relação.
- **Gemini Helium** chega perto do Neon por cerca de um terço do custo, e é elegível desde a atualização do Kaggle (seção 7).
- Sem o Helium, entrariam na fronteira o Hydrogen (claude-code, 0,430 a US$ 4,79) e o Carbon (agy, 0,468 a US$ 7,16).
- O harness desloca o score do Neon em 0,075, entre 0,450 e 0,525. Codex e OpenHands gastam quase o dobro sem ganho.
- A fronteira real será formada pelos finalistas, não por esta tabela.

Preços globais por 1M de tokens (o leaderboard pode ter usado preços anteriores):

| Modelo | Entrada | Cache lido | Cache escrito | Saída |
|---|--:|--:|--:|--:|
| Gemini 4 Neon | 3,00 | 0,15 | 3,75 (a partir de 2027-01-12) | 15,00 |
| Claude Opus 5.5 | 4,00 | 0,20 | 5,00 (5 min) | 20,00 |
| Gemini Helium, Hydrogen | 1,50 | 0,075 | 1,875 (a partir de 2027-01-12) | 7,50 |
| Gemini 4 Argon, Carbon | 4,00 | 0,20 | n/d | 20,00 |
| Gemini 3.8 Flash (a partir de 2027-01-01) | 1,50 | 0,15 | n/d | 7,50 |

- Argon e Carbon dobraram de preço em 2026-12-01 e o 3.8 Flash dobra em 2027-01-01. Os custos do leaderboard para eles podem estar subestimados.
- A cobrança de escrita de cache do Gemini 4 começa antes da Etapa 2 terminar.
- Cache lido custa 1/20 da entrada em Neon e Opus. Prefixo estável e conversa só com acréscimos são a maior alavanca de custo; compactar demais invalida o cache **[inferência]**.

## 7. Divergências entre as fontes

| Tema | O que dizem | Conduta |
|---|---|---|
| Lista de modelos (Kaggle relido em 2026-12-31) | Kaggle: 14, agora com Helium, Opus 5.6 e Sonnet 5.6 (um trecho ainda diz 11). Site e `AGENTS.md`: 8. `../ple` local: 12, sem Opus 5.6 e Sonnet 5.6 | Helium é elegível. Para os Claude 5.6, atualizar o `../ple` antes de testar |
| Modelos por submissão | Kaggle: "single target `model_api`". `docs/models.md` do kit: a chave só vale para o modelo declarado, e os outros recebem 403 | Um modelo só. Rotear tarefas entre modelos não funciona |
| Juiz local | Kaggle: aceita juiz open-weight ou próprio, desde que o Writeup diga qual; os organizadores corrigem `artifacts/` de novo com o juiz oficial. Kit: outros modelos "only approximate" o Opus 5.5 | Julgar com Opus 5.5. Outro juiz só com calibração contra ele |
| `harness.py` | Exigido nos requisitos do Kaggle; ausente no layout do kit | Ter `serve.py` e `harness.py` |
| Esforço máximo | `AGENTS.md`: `high` para Gemini. `docs/models.md`: `xhigh` para Neon, Hydrogen e Helium | Enviar o esforço explicitamente |
| Submissão | O site mostra login, mas o registro direto está fechado | Submeter só pelo Kaggle |

## 8. Desenvolvimento local

Comandos rodam de dentro de `../ple`:

```bash
uv run python -m kit check ../ple-harness --cancel-test
uv run python eval/run.py ../ple-harness --env-file local.env --tasks <id>
uv run python eval/run.py ../ple-harness --env-file local.env     # as 29
uv run python -m kit artifacts ../ple-harness
```

Pré-requisitos: `MODEL_PROXY_URL` e `MODEL_PROXY_KEY` (proxy Vertex AI próprio, cobrado no seu projeto), `HF_TOKEN` com os termos do dataset aceitos, Harbor 0.20.0 e um juiz.

**Orçamento de uma passada nas 29 tarefas [inferência, extrapolando a média das ocultas, sem contar o juiz]:**

| Modelo | Custo | Tempo, uma tarefa por vez |
|---|--:|--:|
| Neon (claude-code) | ~US$ 311 | ~25 h |
| Opus 5.5 (openhands) | ~US$ 431 | ~32 h |
| Helium (opencode) | ~US$ 94 | ~14 h |

O runner reserva 6 CPUs e 16,25 GB por vaga ao rodar o dev completo. Com cerca de 25 GB no Docker, esta máquina roda uma tarefa por vez.

Mudar qualquer arquivo do harness (exceto README, LICENSE e CHANGELOG) depois da execução gera aviso no `kit artifacts`. **Este `CLAUDE.md`, `experiments.md` e `docs/` contam como arquivos do harness**: congele-os antes da execução final.

### Pontos de partida

| Sample | Quando usar |
|---|---|
| `custom-openai` | Base mais completa e compatível com Neon e Opus: MCP, streaming, compactação e prazos |
| `plan-verify` | Referência de papéis planejador/executor/verificador; não usa MCP |
| `minimal` | Laço mínimo, bom para ablações |
| `pi-opus` | Pi pronto para Opus; no Neon cai em `UNKNOWN_MODEL` e exige ajustar limites |

## 9. Fontes

- Kaggle: https://www.kaggle.com/competitions/physical-engineerings-last-exam (visão geral e regras)
- Instruções para agentes: https://ple-bench.com/agents.md
- Leaderboard: https://ple-bench.com/leaderboard
- Paper: https://arxiv.org/abs/2610.30537
- Preços: https://cloud.google.com/model-garden/pricing e https://cloud.google.com/model-garden/partner-models/pricing
- Kit: `../ple/README.md`, `../ple/docs/`, `../ple/kit/README.md`, `../ple/eval/README.md`

## Atualização de 2027-01-01: respostas da organização

Fontes: [FAQ oficial](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/771070) e [preços](https://www.kaggle.com/competitions/physical-engineerings-last-exam/discussion/761530), respostas de 21 e 30/12/2026. Onde divergirem do texto acima, valem estas.

- **As 29 tarefas não são obrigatórias.** Tarefa ausente gera aviso e vale 0 localmente, mas não recusa a entrada se ao menos uma tiver artefato válido. Não criar saída falsa: omitir e declarar o limite de hardware no Writeup.
- **Artefatos de outro modelo são aceitos**, com modelo gerador e juiz declarados. Edição pequena e tardia no harness não exige refazer as 29: declarar qual commit gerou quais artefatos.
- **A reexecução do dev é checagem de integridade.** Diferença de nota em relação aos artefatos não penaliza, se a origem estiver explicada. A nota da Etapa 2 vem só das 56 ocultas × 3.
- **14 modelos elegíveis.** Entraram Helium, Opus 5.6 (US$ 4 / 20 / 0,20) e Sonnet 5.6 (US$ 2 / 10 / 0,10 por milhão: entrada / saída / cache). O kit ainda vai receber os dois Claude; até lá, rodar o `kit check` com proxy próprio.
- **Esforço explícito é respeitado.** Sem ele, o padrão é `xhigh` no Neon e no Helium e `max` nos Claude.
- **Limite de 100 milhões de tokens por tarefa**, contando cache, além das 6 h.
- **Proibido** servir modelo por túnel a partir de notebook do Kaggle, e usar a cota do Model Proxy para rodadas de dev.
- **Assinatura pessoal é permitida** com treino e compartilhamento de dados desligados.
