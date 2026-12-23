# Managed Ally GPU eligibility replay

The baseline is the automatic policy at 97591fb on mia/095-performance-recovery. The candidate is the working copy with the verified residency fix. No live inference, Windows device, GPU execution, speedups or speaker activity are measured by these policy replays. The extension of earlier physical evidence is limited to two redacted memory and power samples. The payloads here are synthetic and short.

Both historical pressure samples select four CPU threads and a 2,048-token context. The policy keeps the actual free RAM and remaining Windows commit as separate limits, and credits neither memory currently used by the CPU runner nor the firmware-visible difference to the GPU.

For the synthetic fresh-load scenarios there are 1,125 combinations of power, charge level, available RAM and commit. Both policies selected CPU 1,021 times, 16 GPU layers 100 times and 37 GPU layers four times. All matched the expected floors. The counts are a constructed boundary grid, with no implication about real-world selection rates.

After a synthetic verified 37-layer run, five formerly admitted 5 GiB scenarios now select CPU. Those scenarios used the wrong adapter, an expired lease or missing thread, batch or layer evidence. Three roomy scenarios with a changed context, batch or thread count still allow a new GPU request, but no longer enable concurrent synthesis on evidence for the previous runner. A reported unload deadline leaves a two-second dispatch margin. A missing optional expiry provides no assurance against server-side eviction.

Six focused tests failed in 14 subcases against the original acceleration module and all six passed after the change. The targeted runtime, policy, placement, acceleration and stream-speech set passed 138/138. A broader work-in-progress test run separately identified two conversation bugs and reported them to the dialogue engineer.

Run guardrails.py with the application root on PYTHONPATH to replay synthetic scenarios. An optional first argument accepts the original private diagnostic export and reads only the two existing turn resource samples. Do not redistribute the raw report.
