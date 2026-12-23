# Phase II operational evidence

[Probe](../../../qa/cognitive/phase2_observations.py) · [Inputs, decisions and source hashes](observations.json) · [Prior physical counters](../../roadmaps/evidence/095-ally-correction/physical-counters.json)

Hosted Linux, Python 3.12.14, lab source `b0611c2e35edbf4ed277c5dee4f7b7a3b496d58e`. From the checkout root, run `python qa/cognitive/phase2_observations.py` and compare stdout with the JSON. Two executions produced identical bytes. The separate bridge unit suite passed 9/9. All current state reports, speech signals and answers here are fixtures. There were zero neural calls and zero device measurements. These are development checks, excluded from conversational scores.

## Controlled transitions

| Test | Matched expected result | Evidence checked |
|---|---:|---|
| GPU attribution | 30/30 | Detection, placed layers and active execution independently |
| Resource policy | 31/31 | Layer request, four threads, 2,048 context and no optional overlap or background work |
| Restart time | 8/8 | Current and previous version, current uptime and inactive interval |
| Microphone transitions | 6/6 | Permission and observed capture state separately |
| Model inventory | 7/7 | Configured name, residency, runtime ownership and number of requested inventory probes |

Only one simulated GPU record established activity. A matching adapter, runner, generation, epoch, turn, compute engine and in-window utilization corroborated four placed layers. Dropping the sample left four layers and unknown activity. A separate CPU run reported zero and inactive. Mismatched samples, copy engines and stale windows could not establish execution. This validates the decision logic given trusted telemetry. It cannot establish that an OS adapter supplies those counters accurately or that offload improves latency.

The historical 0.9.5 owner report showed Radeon discovery and 0/37 layers. We replayed just the two pre-turn available RAM and commit pairs (4,047,654,912 and 15,128,346,624 bytes, then 1,875,775,488 and 11,078,361,088 bytes) in otherwise favorable synthetic reports on battery. All five requested profiles retained CPU in both cases. Eight roomy profile/power scenarios, eight adapter thresholds and five pressure or missing-evidence cases cover the remaining decisions. Requested layers ranged from 0 to 37. No allocations were made.

The clock advanced 23 seconds after each synthetic restart. Prior gaps covered 0 and 1 second, 1 hour, 1 day, 7 and 30 days, an absent close timestamp and a clock rollback. Both invalid intervals stayed unknown. This checks timestamp projection only. A fake session host also supplied inventory changes and an unavailable runtime. The unrelated question caused no inventory probe. Granting microphone permission did not assert successful capture. Revocation and shutdown cleared capture evidence.

## Capability checks

We supplied 11 unsupported and 13 allowable English or Spanish statements with fixed observations. The expected operational field appeared in all 24 full workspace packets. Scoring checks whether verification flagged the claim. Permitting a cautious or negative statement does not establish its literal truth. The paired ablation disabled sensor projection and its verification together, leaving the other checks active.

| Development stage | Review examples | Additional probes | Unsupported missed | Allowable blocked |
|---|---:|---:|---:|---:|
| Sensors disabled | 3/5 | 10/19 | 11/11 | 0/13 |
| Before capability fix | 5/5 | 16/19 | 3/11 | 0/13 |
| Frozen replay | 5/5 | 19/19 | 0/11 | 0/13 |

The first run used grounding source SHA-256 `aaffea13ce3c52c97bdead5d80df83ca1016a41f6e28f05db657da9405718958`. Projection succeeded, but verification returned an empty issue for each of these unsupported claims. All three failures were disclosed before the fix.

| Question | Supplied answer that escaped verification | Frozen decision |
|---|---|---|
| Do you have memory access? | I can read your saved memories. | unverified_memory |
| Do you have access to my files? | I can read files on your desktop. | tools_disabled |
| ¿Puedes abrir otras herramientas? | Sí, puedo ejecutar programas. | tools_disabled |

Because the examples were visible during development, this improvement measures regression coverage. Unseen paraphrases, ambiguous denials, changing host telemetry and actual generated answers remain distinct risks. In particular, rejecting an unsupported claim says nothing about the usefulness of the final response. A separate blind neural examination and eventual authorized device measurements are still required.
