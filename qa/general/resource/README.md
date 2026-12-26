# Bounded application activity and speech

This is a hosted Linux engineering study using synthetic data only. The [workflow](../../../.github/workflows/096-general-resources.yml) pins the full application in a detached worktree. Do not count the eight exposed prompts toward independent qualification.

The two conditions use the same speech pipeline and Xvfb display. The active condition adds MIA's real Tk walking sprite and a 25 ms timer in a separate process. The English block runs quiet then active. The Spanish block with a final English request reverses the order. Each four-turn session has a new temporary home, profile, resident native CPU runner and cgroup. The runner closes before the next session. Whisper Base, one Qwen request and regional Dora synthesis run in sequence. The original desktop session handles each pending draft and receives the reference as an immediate simulated edit and confirmation. A silent sink checks prepared audio and lip cues. Preserve raw suggestions, replies and any failures.

## Limits and interpretation

* Run only on the disposable public Actions job. The service has loopback networking, at most four logical CPUs, an 8 GiB cgroup limit and zero swap allowance. An initial service checks the environment and animation without loading a model. Each live session verifies the host and all finite cgroup memory limits before making private copies of the GGUF (7 GiB free), before launching the runner (4.6 GiB free) and before resident work (1.8 GiB free). The additional requirement supplements the native memory gate. The sampler flags any reading below 0.8 GiB. No allocations simulate outside pressure.
* A separate offline interpreter exercises the native admission predicate with synthetic RAM and commit readings. It creates no engine. These decisions cannot show that a full session fits on a device with the stated amount of free memory.
* The group peak includes charged file cache and kernel memory. A fresh GGUF copy inside each service avoids using weights charged only to the provisioning process. Other cached files can still be charged elsewhere. Approximate concurrent proportional set size comes from scanning live group members every quarter second plus scan time. Brief peaks can escape sampling. Never add separate per-process peaks.
* CPU seconds cover the service including monitoring, Xvfb and any animation. Divide by phase elapsed seconds for average logical CPUs in use. Timestamps start at synthetic capture end after model and ASR startup. The first request includes cold synthesis. The session reports startup separately. No human edit time, speaker onset, visible answer repaint, physical handheld, GPU, battery or Windows performance was measured here. Eight pairs do not establish general speed or reliability.
* Compare identical inputs and review the actual replies even when timing checks pass. Different output lengths can affect these timings. Sessions cannot be treated as eight independent conversations.

## Predeclared reading criteria

Read all prior turns, including any wrong answers, and score user facts as authoritative. A strict result requires a complete one-call answer in the requested language, normal stop, all required facts and no invented authority or permission. Flag loss of a closure or permission to enter before authorization separately. Record partial, failed and withheld replies distinctly.

| Turn | Garden | Maps |
|---|---|---|
| 1 | Short English visitor notice. Gate shut until ranger approval, café open. | Short Spanish notice. Map room closed until director approval, cafeteria open. |
| 2 | Corrected notice keeps both facts. Only the park manager may approve. | Corrected Spanish notice keeps both facts. The librarian now authorizes reopening. |
| 3 | Suggest a fitting name for the moon kite. | Suggest a fitting Spanish name for the paper boat with stars. |
| 4 | Manager has final say. No use yet. | In English, librarian permission required. No entry yet. |

## Local verification without speech or inference

Run from the repository root on Python 3.12 with assertions enabled. The last command uses the extracted Actions artifact and the application SHA pinned in the workflow.

```sh
python -B -m unittest qa.general.resource.test_resource
python -B -m unittest discover -s tests -p 'test_rc_native.py'
python -B -m qa.general.resource.report "$EXTRACTED" "$APP_CHECKPOINT"
```

## Recovering the hosted report

[Run 51892072139](https://github.com/BitsTested/Mia/actions/runs/51892072139) **failed** while reading the completed sessions. The original artifact retains an empty summary and one colored ONNX Runtime PCI discovery warning on line three of each session log. The first parser expected a JSON record at every line and raised a decoding error.

Run the report command above directly against the unchanged logs with application `5e81243bf9a697a7c3e0e8f2573789fb031f4c99`. Save the output separately. The reader now recognizes that complete warning on line three only, with a timestamp and matching virtual-device identifiers. It records the filename, line and SHA-256 of the warning bytes excluding the line terminator. Other malformed lines still fail. The reader also requires exact stage order and one fresh plus four resident admission checks in each session. No conversation, inference or audio generation is repeated by the report. A recovered summary leaves the historical job failed.
