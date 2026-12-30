# Whole-window timer examination

The actual MIA 0.9.6 desktop ran on Linux Xvfb in a two-vCPU environment. The tested head was `31f28d86669cf6519af813865fb67ac3d762e240`. Changes through d3fe0f8 affected delivery only. Each test used a new synthetic profile with the same delayed model hook used by the native smoke test. No private speech or stored conversations were involved. Both the avatar and speaking portrait were checked against the requested image objects at every active render. The observations cannot establish physical panel presentation, speaker playback, touch latency or artist acceptance.

The original smoke check saw left 9 → 11 and completed its sample at phase 1 instead of 0. It measured 21 intervals across 20 expected transitions, consistent with a missed observation. No callback trace was captured during that failure. Its cause remains unresolved. Preserve that result separately. These are additional checks with independent callback instrumentation.

| Run | Direction trials | Completed loops | Active renders | Edits | Worst frame interval |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Manual Tk event loop control](control.json) | 24 | 48 | 1,023 | 2,943 | 130.575 ms |
| [Tk mainloop keyboard baseline](baseline.json) | 4 | 8 | 168 | 480 | 207.962 ms |
| [Tk mainloop with concurrent workload](busy.json) | 24 | 48 | 1,008 | 2,875 | 389.015 ms |

The control used direct entry edits with event processing. The mainloop trials pressed the on-screen keyboard button and exercised ñ via the keyboard and the controller space and backspace handlers. These are software events. Each row starts walking in the next direction, holds the request for two wraps and then releases the response. Further renders during reply delivery were captured, after the final poll. Every callback sequence remained ordered. Both view selections matched on every frame. Every phase through the last sample of each trial matched the polls. All stops completed, no entry edits were lost and all 28 mainloop drafts survived the return to idle.

The longer mainloop run lasted 77.019 seconds. The [matched timestamps](overlap.json) confine the real concurrent hosted load to the two separate Whisper, Qwen and Dora sessions. Those sessions overlapped 294 English and 350 Spanish callbacks, including 80 and 101 between text completion and WAV readiness. The remaining callbacks were outside these times. The real inference process was separate from the synthetic window. No real speaker or microphone was attached.

The longest frame interval coincided with opening the keyboard for the first time in both mainloop runs, 207.962 ms baseline and 389.015 ms loaded. The events alone cannot separate keyboard setup, gesture indexing and host scheduling. Under concurrent activity later stalls also occurred, including 165.5 ms on the front walk. Across all 24 mainloop trials including the quiet tail, keyboard handler time was 0.270 ms median, 0.609 ms p95 and 86.140 ms maximum. The nominal 20 ms event check ran at 21.515 ms median, 27.638 ms p95 and 183.542 ms maximum. Smooth playback under sustained load remains unproven.

[Control capture](control.png) · [Keyboard and left walk during Spanish generation](desktop.png). The virtual display uses Linux fonts. Several controller legend glyphs failed to render correctly in that environment.

For reproduction, copy the Python text files with the final .txt removed to a scratch directory. Use a clean synthetic HOME, the checkout on PYTHONPATH and a private Xvfb display. Run desktop.py for the control and desktop_busy.py in separate directories with CYCLES=1 and CYCLES=6 for baseline and mixed runs. Start the separate speech examination with the mixed run and preserve both time sources. Run summarize.py with the generated frames.json paths. Run overlap.py from the parent of busy/ with the speech worker endtoend.json path. The acquisition scripts resolve the tested Git root from the loaded evaluation module in these portable copies. Each compressed frames JSON contains full callback and poll timestamps and edit timings.
