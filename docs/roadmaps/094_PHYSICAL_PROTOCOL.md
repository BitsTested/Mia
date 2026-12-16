# MIA 0.9.4 physical acceptance on the base Xbox Ally

Use this sequence after authorization of an exact candidate and controlled delivery. Keep the stock 0.9.3 installation available for rollback. The Director's completed 0.9.3 installation and failed conversation tests are recorded in the [recovery roadmap](094_RECOVERY_ROADMAP.md).

## Update and recovery

1. Start the installed app using its existing shortcut. Record the version, active profile, voice selection and a known synthetic saved item. Use a disposable examination profile for recordings and example questions.
2. Use **Check updates** and confirm the authorized package. Observe the update progress, the restart into the exact target version, and the local engine's ready status. Confirm that the existing model is reused and that the prior profile, synthetic saved item, preferences and shortcut still work.
3. Use **Settings → Restore previous version**. Verify that the previous window opens and the synthetic item remains. Preserve the diagnostic reports from before and after the update. The stock updater sees published stable metadata. A controlled Windows or Linux fixture serves its own release metadata and can verify the mechanism before public delivery.

## Control and acceleration

1. Begin in the normal 15 W handheld battery profile. Select **Inference performance → Recover with CPU only** if the app is in a trial mode. Use **Mark diagnostic window**, then **Save diagnostics report** at the end of each arm. Use separate reports for battery, plugged-in and docked conditions.
2. For each arm, record the requested and observed backend, available and OS-visible RAM, runner threads, context, batch, layer placement, runner generation and allocation. The CPU control uses four threads and the 8192 context. The local comparison has explicit 4-thread, 8-thread and CPU automatic-thread controls, plus smaller contexts and batches for synthetic testing. Its memory guard can block trials when headroom is low.
3. With verified ownership, supported runtime, Radeon Vulkan discovery and sufficient headroom, compare GPU-first and hybrid configurations from the same menu. Start docked or on external power with the matched CPU control. Only the adaptive Radeon trial admits battery hybrid execution. It requires at least 7 GiB of available RAM for a new battery allocation and 35% battery. At the recorded 0.9.3 headroom of about 1.88 GiB, use CPU. A GPU setting, discovery, or mixed allocation alone does not establish GPU execution.
4. Observe fallback at a natural resource or power transition. Record one reply after reverting to CPU. Avoid forcing memory exhaustion or changing system power settings. A failed turn must remain one failed turn, with the next submission available for a clean recovery.

## Conversation and walking

1. Run an ordinary greeting, an actual microphone check and synthetic identity plus saved-memory recall. Include timed cold startup and repeated warm exchanges. Use fresh English, Spanish and mixed-language questions, with an actual follow-up and one correction in each language. Keep deterministic operations separate from neural timings.
2. Read the written replies for completeness, contradiction, repetition, persona fidelity and correct use of earlier facts. Check that the transcript is reviewable before sending, including names, numbers and mixed-language input. Compare **Selective**, **Review only** and **Compare with 0.9.3 repair** using matched questions. Compare first visible text, transcription, repair, reply readiness and first audible playback. Record audible onset by observation if the diagnostic report has only a playback-ready timestamp.
3. Use the approved walking style and watch each direction through full loops and start/stop transitions. Observe walking during an ordinary reply and the active avatar during speech. Use the frame and Tk timing tables in the report to check missed deadlines or long holds. The diagnostic rows list visible walking intervals only for phases when walking occurred.
4. Use Stop during a spoken reply and **Cancel reply** during generation. Verify no stale audio or text on the next turn. Verify replay and all three speech rates. Observe intelligibility of both installed voice choices and record accent feedback separately from synthesis timing.

Record every failure and the exact operating arm. Minimum ordinary conversational acceptance is reliably under 60 seconds with zero timeouts in the agreed test suite. The preferred warm objective is under 15 seconds, with deterministic recall below one second. Physical Vulkan execution, battery draw and walking smoothness require actual device evidence.
