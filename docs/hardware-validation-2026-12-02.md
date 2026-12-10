# MIA v0.5 — First physical hardware validation

Date: 2026-12-02. Device: base ASUS ROG Xbox Ally, 16 GB RAM, Windows; Python 3.12.10 x64, Ollama, Qwen3 4B Instruct 2507 Q4_K_M, multilingual Whisper base, Windows local speech synthesis.

## Results and evidence

Operator-provided screen photographs and reports establish a successful local neural conversation, explicit memory save and retrieval, retrieval after application restart, English and Spanish conversation, microphone enumeration, microphone-array input (device index 5 on this installation), real speech transcription, transcription confirmation and audible speech output. After Wi-Fi was disabled, the operator cleared temporary session context with /newchat, then used /listen and verbally asked about MIA's origins. The response correctly identified the previously stored origin information. The operator confirms this interaction was offline. This is an operator-observed functional smoke test, not a controlled benchmark or independent network audit. Cold-start offline operation and broader accuracy remain to be tested.

## Reproducible startup for this installation

From a Command Prompt opened in the extracted project directory:

```cmd
"%USERPROFILE%\.mia\voice-venv\Scripts\python.exe" mia_cognition.py --intelligent
```

Then /mic 5 (device index may vary), /speak on, /listen. Use /quit to close safely. The default database is separate from the source folder at ~/.mia/mind.sqlite3. Do not publish private databases or backups.

## Observed limitations

- Windows Smart App Control blocked the downloaded CMD launcher; do not disable security protections.
- First-run voice readiness check failed even though the speech model and packages were installed. Starting the cognitive runtime with the existing voice virtual environment enabled microphone detection and local transcription.
- The initial model download prompt did not complete the language-model installation; a manual Ollama pull succeeded.
- Neural responses do not stream, leaving the console apparently idle during inference.
- Long, repetitive disclaimers and overly verbose replies.
- A natural-language request ending in "memorize this" was understood conversationally but did not save a memory. The supported "Remember that ..." syntax did save it.
- Voice preferences and microphone selection require manual re-entry.
- No evidence of independent model training or subjective consciousness.

## Next revision targets (not implemented by this record)

Improve startup diagnostics and reuse of installed voice environment, persist approved microphone and speech settings, provide visible inference progress, make concise natural conversation the default, expand explicit memory-intent recognition and test actual database writes, and introduce a touchscreen-friendly interface and opt-in turn-taking. Preserve the existing working installation and back up the default database before testing a new revision. Do not overwrite the working v0.5 folder. No need to reinstall Python, Ollama or existing cached models for normal source updates.

Source: operator hardware testing and screen photographs provided in conversation. Private screenshots and personal memory contents are deliberately excluded from this public project record.
