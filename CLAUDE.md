# PLE Harness — Invariantes

- Leia `AGENTS.md` antes de mexer no protocolo.
- Objetivo: maximizar score médio e eficiência de custo (fronteira de Pareto) nas 29 tarefas de dev em `../ple`, com compatibilidade 100% para `google-cloud/gemini-4-neon` e `google-cloud/claude-opus-5-5`.
- Validação obrigatória de infra: `uv run python -m kit check ../ple-harness --cancel-test` (rodado de dentro de `../ple`).
- Restrições duras: container `serve` roda em `/opt/harness` read-only (2 CPUs, 4GB RAM, sem internet); responder `cancel` em <10s com `done`; zero `HTTP 400`; zero lógica hardcoded para tarefas específicas.
- Todo experimento rodado vai em `experiments.md` (hipótese, mudança, score, tokens/custo, por que funcionou ou falhou).

# A competição em uma página

Detalhes, números e fontes em `docs/competition.md`: leia antes de decidir modelo, orçamento, prompt ou submissão.

**Como se ganha**
- Prazo: 2027-01-05 23:59 UTC (20:59 em Brasília). Uma única submissão por time, editável até o prazo.
- Etapa 1 (eliminatória, top 100): Writeup no Kaggle de até 2.000 palavras. Etapa 2: 56 tarefas ocultas × 3 execuções.
- O prêmio vai para os 3 maiores scores médios entre os sistemas na fronteira score × custo, com piso de 0,138. Quem é dominado (alguém com score maior e custo menor) não ganha, seja qual for o score.
- O dev set é só um proxy: 23 das 56 tarefas ocultas são de mecânica e 18 de elétrica. Prefira mudanças gerais.

**Onde estão os pontos**
- Tarefas com objetivo de projeto valem `s = 0.4·p + 0.6·G·O'` por item: uma única restrição *hard* violada zera `G` e limita o item a 0,4. Primeiro viabilidade, depois custo do projeto.
- O Opus 5.5 cumpre 91% das restrições, mas só 41,3% dos itens cumprem todas as *hard*. Esse é o maior espaço de ganho conhecido.
- Nas demais, um juiz LLM avalia critérios binários nos arquivos entregues e, nas tarefas `rubric`, também no `final_message`.
- Entregue cedo no caminho exato, depois refine. Sem entregável o score é 0.

**Regras que desclassificam ou custam pontos**
- O harness nunca lê os próprios `artifacts/`, nem por git ou rede, e nunca registra conteúdo das tarefas.
- Não edite `artifacts/` à mão e não publique dados das tarefas fora do que `eval/run.py` exporta.
- Ferramentas hospedadas pelo provedor (busca, code execution etc.) retornam 400.

**Armadilhas por modelo**
- Neon: aceita `reasoning_effort` `low|medium|high|xhigh`; `thinkingBudget` dá 400. Os samples enviam `high`, não o máximo. Devolva as thought signatures intactas.
- Opus 5.5: `temperature`, `top_p`, `top_k`, `budget_tokens`, `thinking: disabled` e `tool_choice` forçado dão 400. O cache só existe com `cache_control` no system e na última mensagem.

**Quando as fontes divergem**: Kaggle > repositório `../ple` > `AGENTS.md`. O `AGENTS.md` é cópia literal do site e está desatualizado na lista de modelos (não cita o Neon); não o edite, baixe de novo de `https://ple-bench.com/agents.md`.
