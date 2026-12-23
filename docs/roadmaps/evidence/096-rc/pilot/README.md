# Development probes only

The two sets are separate working-tree probes with synthetic prompts. The logged revision is the parent HEAD before edits were committed, so neither is evidence of frozen-build performance. Each file retains all rows including withheld answers.

- [First inputs](live.json) and [raw attempts](attempts.jsonl), before actor reframing. The greeting reached Qwen. The Spanish loan was assigned to the wrong person. The portable generator answer took 71.515 s and suggested intervening after evacuation. It was withheld.
- [Second inputs](trial.json) and [raw attempts](trial.jsonl), before preserving references following a rejected attribution. The home-time question correctly requested the missing location. The initial loan answer was withheld, then the subsequent answer denied both parties had lent the item. The last answer made an unsupported general denial of memory.

These findings prompted changes to attribution, temporary evidence retention, hazard prompts and context filtering. Only separate graded runs can show whether the changes helped.
