# MIA 0.9.4 controlled Xbox Ally test

Use this kit on the base white ASUS ROG Xbox Ally with Ryzen Z2 A, 16 GB shared memory and Windows 11. The kit opens a separate test copy with synthetic profiles. The stock test copy checks a local release inventory. GitHub serves the latest published stable release through the regular installation.

## Open the test copy

1. Close the regular MIA window normally. Extract the whole ZIP to a short path on your Windows drive and open **Start-Controlled-Update.cmd**. The kit uses the same Windows x64 Python 3.12 already used by the installed app.
2. The 0.9.3 test window opens. Choose **Check updates** and confirm **Install MIA v0.9.4**. Watch the progress and wait for the 0.9.4 window to reopen. On the first run, the isolated test folder may need to download the verified Ollama runtime and speech dependencies. The kit looks for existing compatible Qwen weights and MIA verifies them before reuse.
3. Confirm that the first test profile still recalls **emerald** as its saved favorite color, and that **Release acceptance fixture** recalls **orange**. The first profile should keep its Spanish and Claude preferences. Reopen this same test session by double-clicking the launcher again.

## Measure on the Ally

1. Start on battery at your usual 15 W setting. Select the standard CPU control and **Inference performance → Mark diagnostic window**. Try a cold greeting, several new English and Spanish question-and-follow-up pairs, the microphone check and both synthetic profiles. Time the full reply. Also note when you first hear speech and when you first see text.
2. Warm up the microphone with one short recorded question. Check its text before confirming. Enable spoken replies in the test window. If it offers setup for your chosen voice, complete that in-app before timing it. Observe all four walking directions during longer replies and the avatar during playback. Try Stop, replay and one cancelled reply. Use **Save diagnostics report** at the end of the arm and label it **Battery CPU**.
3. Plug in and repeat the CPU comparison with matched questions. Then select an eligible Radeon Vulkan or hybrid trial in **Inference performance**. Export a separate report for each arm. Use the actual backend and offloaded layers in the report to identify GPU execution. If the app falls back to CPU, keep that report.
4. Later, test an offline reopen after setup completes. Use **Settings → Restore previous version** and verify that 0.9.3 restarts with both test profiles. The regular MIA installation still opens from its usual shortcut.

Return the diagnostic reports, any timeout, the full reply times, and a note about anything you heard or saw. Ordinary replies need to finish reliably in under 60 seconds with zero timeouts in the acceptance set. The preferred warm target is 5–15 seconds. Keep actual personal information out of this rehearsal and its reports.
