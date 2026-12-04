# Project Mia 0.8.0-dev

Development hardware candidate. The 0.8.0 stable decision requires current regression results and acceptance on the physical ROG Xbox Ally.

## Changes

- Local memory now records source profile, subject, relationship, testimony and timestamps for supported facts. Private databases stay in their existing locations. A separate shared store accepts explicit Owner authorization. Startup backs up the existing collection before indexing it.
- Creator statements, saved preferences, recent named references, contradictions and supported arithmetic use deterministic paths. Other conversations continue to use offline Qwen with bounded context.
- Whisper review preserves the first transcript and labels a second language pass. Suggested repairs preserve uncertain evidence, numbers and negations. The Performance timings menu reports the last local retrieval, generation and speech measurements.
- The updater verifies installed versions, validates candidate archives against the approved Git tree, retains a verified source rollback and reopens the desktop after restore. The Project Mia shortcut targets the windowed Python executable. Older updater versions retain their original verification behavior until the new app is installed.
- The private shower keeps both views in the bathroom during covered dressing. A failed frame clears the operation and retains the previous outfit. Existing artwork and exercise eligibility remain in use.

## Handheld performance and input improvements

- Automatic speech displays the finished reply when audio is ready and plays it without a separate replay request. Replay reuses the last successful in-memory neural waveform, including a Claude fallback, and does not save private audio to disk.
- Keep one installed neural synthesis engine loaded between turns. Retain asset verification, offline synthesis, Windows voice fallback, and existing mouth-cue behavior. Close the process when changing profiles or voice engines and when quitting.
- Qwen retains its 4B model and bounded memory context; ordinary conversational requests use a 256-token generation ceiling and detailed requests retain 512 tokens. The Performance timings command reports generation latency and engine reuse. No device-specific speedup is promised before measurement on the Ally.
- Natural English/Spanish clock requests use the local OS clock. Explicit and contextual memory requests use the persistent profile store. Regional English and Spanish slang, transcription review and correction remain supported.
- Floating bilingual touch keyboard supports swipe and XInput controller navigation, preserves avatar size on normal opening, and adapts to display changes. Automatic external-keyboard detection is default, with Always pop up and Off (manual only) overrides saved per profile.
- Candidate distribution: use the immutable GitHub source ZIP for the exact tested commit. This development archive is not a published stable update; the automatic updater only accepts an approved stable release. Existing Python, Ollama, speech and voice installations are preserved. Do not package private databases, transcripts, user recordings, third-party voice binaries or credentials.

## Avatar self-knowledge and reported transcription regression

- Desktop runtime supplies its configured illustrated avatar, status sprite, full-body presentation and supported animation capabilities as self-model facts. Direct English/Spanish avatar questions use a deterministic answer rather than waiting for Qwen. General model responses receive the same metadata. This is not a claim of physical embodiment or screen vision.
- The reported "ammunition" misrecognition in an avatar/loading/speaking context now suggests "animation" during transcript review even when recognition confidence is high. The raw transcript stays visible, genuine ammunition references remain unchanged, and nothing is saved or sent without confirmation.
- Hardware acceptance: dictate the original reported sentence, verify both original and corrected text, send the correction, confirm MIA acknowledges the illustrated avatar, then repeat in Spanish and after switching profiles. Also dictate an unrelated sentence containing ammunition and verify that it remains unchanged.

## Device and character self-awareness

- MIA's canonical fictional character is an attractive, muscular, athletic Latina woman of Venezuelan descent, permanently age 35, passionate about fitness. Character age is independent of the system clock and software version. Existing illustrated assets remain unchanged.
- The desktop passes the rendered status sprite's outfit, artwork source, animation clip and frame index at prompt submission to the runtime. This metadata lets MIA describe her own animation without a vision model or pixel analysis. Fitness animations are used when supported by the existing artwork.
- Local Windows firmware and Linux DMI data identify the host when available. The runtime reads processor, OS, architecture, CPU threads, battery, power and RAM. Device questions use local rules; date/time uses the OS clock.
- The city is explicitly reported and timestamped per profile, not a live GPS fix. The user can set or clear it through the menu or the /location command. No precise location or device identifiers are collected.
- The desktop menu supports explicitly selected small UTF-8 text files for one local read-only AI request, without persisting their contents as memories. No arbitrary filesystem access, commands, or writes.
- Future development: permission-based OS location if supported, document handling and local image/photo interpretation. No vision model, screenshot analysis or arbitrary PC control has been added in this update.
- Hardware acceptance: verify actual Xbox Ally and Steam Deck firmware naming, battery changes and OS readings, city update/clear and profile isolation, selected-file reading, and the real displayed sprite metadata. Confirm the canonical age and heritage after restart and across profiles.

## Cognitive fast paths and correction feedback

- Recognize the reported request for faster self-explanation and confirmed transcript corrections as explicit persistent feedback. Deduplicate the preference. Do not claim autonomous weight training, verified memory or unlimited automatic correction storage.
- Name and combined name/function questions use the canonical system identity without a neural request. Memory-confirmation questions inspect the actual latest saved database entry rather than trusting earlier assistant text.
- Avoid full state inspection to collect skill rows and skip redundant writes of unchanged conversational language. Compact JSON serialization reduces prompt overhead without deleting context records. Explicit brief-response requests have a 96-token generation ceiling; ordinary and detailed ceilings remain 256/512.
- Performance timings identify actual neural answer call counts per turn, distinguish local runtime responses from neural attempts, and suppress stale model timings on zero-call turns. Hardware targets remain the base Xbox Ally Z2 A and Steam Deck. No measured hardware speedup is asserted.
- Validate the new fast paths with inference disabled, actual persistence across restart, bilingual identity and memory questions, no unwanted memory creation, and the existing desktop and live Qwen gates.

## Cognitive and voice integration candidate

- Ordinary neural requests present the operator's utterance before the local reference data. Explicit translations and rewrites with an inline source use a smaller language prompt. Those requests skip unrelated memory retrieval and send the translated reply to the requested speech language. Follow-up questions and selected-file requests still receive their relevant context.
- Explicit chat-only definitions remain in working memory and support direct recall and redefinition in English and Spanish. Arithmetic can honor standalone number-only directions, and canonical character questions work independently of the desktop renderer.
- The model evaluator grades exact reply formats and preservation of prohibitions. It reports time to first text, prompt processing, decoding and model loading. The handheld workflow compares the prior layouts and the current layout on separate four-core CPU proxies.
- **Speaking voice → Preview installed voices** compares the available local voices without switching profiles or changing the saved voice. English Claude conversation uses the existing Dora route. The matched offline [voice auditions](voice-identity-evaluation.md) evaluate separate pronunciation previews before any default can change.
- **Install local AI engine from ZIP** stages a verified Windows x64 Ollama package from a local disk or USB drive, then checks readiness in MIA. The menu needs the official vendor ZIP and a local model cache. See the [offline engine package](managed-runtime-packaging.md) for the exact archive and scope.

## Canonical project origin and handheld acceleration

- Maintainer-defined project origin: December 2, 2026, 03:30 local time (time zone unspecified), in a hospital parking lot, created by the project owner in collaboration with ChatGPT in BitsTested/Mia. This is software project history, not the operator's birthday, and not the fictional avatar's permanently fixed age of 35. Her Venezuelan descent remains unchanged.
- Origin and birthday questions use the canonical history and compare its date to the live OS clock. Profile-specific creator testimony is separate and cannot replace canonical history. Neither the model training cutoff nor an old conversation timestamp defines today's date.
- Experimental launch environment: MIA_PERFORMANCE=1 requests temporary above-normal Windows priority during active desktop work, restored afterward. If MIA starts its own Ollama server, it also requests above-normal server priority on Windows and limits parallel inference and loaded models to one. Existing servers and unrelated processes are never reprioritized or terminated. No realtime priority, overclock, TDP change, or administrator privileges are required.
- MIA_GPU_LAYERS=0 requests CPU-only inference; a positive integer requests GPU layer offload. Omit for automatic placement. MIA_CPU_THREADS=4 is a candidate for four-core handhelds, not a measured optimum. MIA_VULKAN=1 requests Vulkan only on a newly started MIA-owned server in performance mode. The installed backend and drivers must support it; this is not automatic acceleration.
- The handheld benchmark accepts --gpu-layers and retains existing quality gates. Compare CPU-only, partial GPU and automatic placement on the same model, power mode and prompt profile. Check actual processor allocation using ollama ps. A GPU request is not proof of GPU usage; do not promote an unmeasured configuration.
- Physical Ally acceptance: test above-normal scheduling during active work, idle restoration, speech and controller responsiveness, heat/battery behavior, actual GPU allocation and end-to-end latency. Steam Deck uses the same offload benchmark; Windows priority APIs are not used there.

## Local engine recovery after reboot

- Every desktop launch checks local service reachability and required model inventory, regardless of previous launch state. The menu includes Retry local AI engine for a fresh check and an actionable diagnostic. An installed model is not proof that generation has succeeded; the first successful neural response updates the runtime indicator.
- Automated QA includes three real child-process start/stop cycles against a synthetic HTTP model inventory, slow-start recovery, malformed inventory rejection, missing model, an existing server, and refused connection versus timeout. The synthetic engine is not Ollama, and physical reboot and actual local inference remain acceptance gates.

- The desktop can recover an unavailable local Ollama connection on demand when a model request is refused, before inference begins. Retry at most once after successful readiness; never replay a timed-out generation or duplicate memory writes.
- Desktop copies of this build coordinate through a per-user lock, including when launched from different installed folders. Quit the open desktop before launching another copy that uses the same profiles and inference port. The OS releases the lock when the owning application exits.
- Startup attempts to launch Ollama after a refused connection. A timed-out readiness check or an unexpected service response on the Ollama port leaves the service alone. **Retry local AI engine** reports those conditions alongside missing executable and model diagnostics.
- Allow a longer bounded startup window, preserve a still-starting owned server, and handle concurrent Windows login startup without launching duplicate owned processes or terminating an external server. Missing model files still require explicit installation; no automatic downloads.
- Hardware acceptance: fully reboot with Ollama stopped, launch MIA, verify local conversation and existing memory offline; repeat with Ollama already running and with delayed service startup. Confirm recovery after an unexpected engine exit, and confirm no duplicate generation on timeout.

## Additional performance acceptance on the Ally

The unchanged synthetic Whisper gate passed 5 of 7 required cases with multilingual Base and 7 of 7 with multilingual Small on a Linux CPU proxy. Small recognized all keywords in the noisy and short Spanish clips. Both models missed all four exploratory mixed-language and regional cases. Median required-case decoding was 2.26 seconds with Base and 5.27 seconds with Small. Their local model caches used about 142 and 464 MiB. Desktop recognition retains Base pending handheld latency and bilingual acceptance. [GitHub Actions speech failure log](https://github.com/BitsTested/Mia/actions/runs/47238489168/job/144723660407)

For developer comparison, prepare the optional evaluation model with `python mia_voice.py --prepare --model small`, then run `python evaluate_voice.py --model small` offline. The evaluator uses the same audio generation, recognition options and expectations for both models.

Open **Speaking voice → Preview installed voices → Claude · English greeting** to hear the owner-approved greeting with the installed Claude model. MIA synthesizes the fixed greeting locally, skips empty phoneme groups, and adds short silent gaps to remove the audible burst found in the original preview. The other preview options cover Dora in Spanish and experimental English, Claude in Mexican Spanish, and the installed Windows voice in either language. Each preview leaves the profile's selected voice, conversation and replay audio intact. Prepare a missing neural voice through its normal explicit setup before previewing it.

Claude's Piper model uses an `es-419` phonemizer and a single Mexican Spanish voice. Selecting Claude for English conversation uses Dora with American English phonemization, with the installed Windows voice available as fallback. Dora's Spanish vector uses the Kokoro `es` phonemizer. Venezuelan pronunciation remains pending audition and validation.

Use the same fixed short English and Spanish questions for a cold response and at least three consecutive warm turns. Enable Auto speak and compare time from Send to first audible word, model load/prompt/decode timings, neural synthesis and playback. Replay once and verify cache hit and audible output. Test both Dora languages, Claude Spanish, and Windows voice. Record the power mode, available RAM, model and voice settings. Do not treat CI timings as measurements of the handheld. Check detail-request truncation, profile isolation, manual keyboard override, physical Xbox controls, Bluetooth/USB keyboard hotplug, docking and undocking with unsent text. A failed or pending gate remains a blocker to stable publication.

Read the [memory architecture and migration procedure](memory-architecture.md) before the first run on private data.

## Reviewed runtime animations

The development update includes the reconciled gym walks and jog and the six reviewed exercise loops. Bicycle pedaling puts the frame between MIA’s legs, with contact shadows and forward wheel and pedal motion. After selecting a profile, open **☰ → Preview gym animations** to see the exercise loops in the app. Automatic exercise playback remains gated pending the Ally review. [Artwork approval and evidence](https://github.com/BitsTested/Mia/pull/3) · [Exercise gallery](https://github.com/BitsTested/Mia/blob/a1dd2232f5490102ac715830bf4e397e4a91ca39/docs/runtime-exercise-review.md)

The packaged `gym-runtime.png` and `gym-exercises.png` match the reviewed atlases byte for byte. Their SHA-256 values are `2b2a315224191ee0c37edba699abed95f6a1232b7a6003347466bdadf8aa8342` and `05c727218e73a33ac6f245dd13093ec05b9be9fc34eb912973b42a0c5973494b`, respectively. The anatomy and wardrobe reference project has a separate review. [Reviewed runtime assets](https://github.com/BitsTested/Mia/tree/a1dd2232f5490102ac715830bf4e397e4a91ca39/assets/sprites/character)

## Hardware acceptance on the base Ally

1. Use the immutable candidate source link from the QA handoff. Close the installed app and back up the existing private profile collection before opening the candidate. Extract the candidate into its own folder for hardware QA. Keep the existing Python 3.12 installation, Ollama and cached speech and neural voice models.
2. Launch Project Mia and verify its displayed version and Gen 3-style icon. Try the existing shortcut first for the installed version. Use the candidate’s **Create desktop shortcut** command only when ready to refresh the link to the candidate. Confirm the existing profiles and their preferences appear. Compare the new migration snapshots to the expected profile count.
3. Turn Wi-Fi off, close MIA through **Save and quit**, and reopen the candidate at 1280 × 720. Verify the chat, touchscreen keyboard and profile selector. Ask a typed English question and a Spanish question with the local Ollama model running, then inspect **Performance timings**.
4. Use a temporary QA profile. Save a synthetic user preference and a different MIA preference. Ask about each in English and Spanish after a new chat and restart. Rename the profile and verify its preferences stay attached to the same profile. Switch profiles and confirm private QA facts are unavailable there.
5. Select Dora. Test the English and Spanish audition entries, a long spoken reply, and **Speak aloud**. Confirm sound from the speakers for the whole reply and a visible full-body avatar. Repeat for Claude in Spanish and for Windows voice. Log the voice selected, observed sound, interruptions, mouth timing, and latency in **Performance timings**.
6. Record quiet and normal speech with the Ally microphone. Check for the audible cue, the countdown, **Done**, and the 20-second limit. Try English, Spanish, an interrupted sentence and a mixed sentence with a name, quantity and negation. Review the raw transcript before Send. Check that negative or uncertain speech does not silently become an affirmative instruction.
7. Ask for a shower at 1280 × 720, then at the Windows scaling setting you normally use. Confirm entry, covered changes in the bathroom, the private shower, drying, fresh clothing and a return to chat. Cancel a second run and verify the previous completed outfit survives a restart.
8. Reconnect only for an approved update exercise. Check for updates, decline once, then approve a separately published test release if one exists. Confirm the same shortcut reopens the app and checks the exact version, profiles and caches. Use **Restore previous version** to verify the source rollback and relaunch. Until an approved release exists, the published update portion remains a hardware gate.

## Distribution and contribution

The public repository remains available for forks and pull requests. For owner-authored code, consider Apache-2.0 for a permissive license with an explicit patent grant. Apply a license only after the owner has agreed and confirmed contributor rights. Track the scope and origin of the character artwork separately. Review the Kokoro wrapper and model terms, Piper runtime GPL obligations, and the Claude voice model and dataset terms before distributing any combined package. Voice files and personal data are outside the candidate source archive.

Git tree verification covers archive content and executable modes against GitHub’s approved commit. GitHub HTTPS and repository permissions provide the trust root. Signed or independently verifiable publisher metadata is a separate release-hardening option.
