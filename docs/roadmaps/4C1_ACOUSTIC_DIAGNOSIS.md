# 4C.1 — Controlled acoustic diagnosis: completed engineering evidence

Date: 2026-12-06. Independent management [methodology approval](https://github.com/BitsTested/Mia/pull/20#issuecomment-7459209289). Diagnostic code `2717a84dc9dd9da52e8943dbfecf4217685a7f93`; pre-disposition branch head `959f36a6c52a85944560f484b8a0c709351e5e87`. This is engineering evidence, not independent acceptance.

4C.1 exact QA code 2717a84dc9dd9da52e8943dbfecf4217685a7f93 completed hosted run [47661505022](https://github.com/BitsTested/Mia/actions/runs/47661505022), job 146119848290. Downloaded artifact [15992896238](https://github.com/BitsTested/Mia/actions/runs/47661505022/artifacts/15992896238) ZIP SHA-256 68bf95a86f0f91633f8bc59333b4a8b01e940c052f11acf87459bbfd262abc52 verified, ZIP CRC clean; parsed both 60-row JSON reports and matched all 60 processed PCM hashes across models. Independently recovered all 120 rows from completed job logs. Diagnostic and artifact steps passed; overall workflow FAILED because unchanged Base original 5/7, strict 3/7; QA Small original 7/7, strict 3/7; original exploratory 0/4 each, strict exploratory 0/3 each. No acceptance waiver. All 12 arms <=3/7 strict; Base raw/gain/en 3/7, no-VAD/roundtrip 2/7, es 1/7; Small raw/gain/en/roundtrip 3/7, no-VAD 2/7, es 1/7. All 12 exploratory 0/3. Base raw mean case WER 64.6%, Small 70.2%; auto language errors 2/8 both. Base raw warm median 1.193 s vs Small 3.484 s; load 0.340 vs 0.945 s; first decode 1.209 vs 3.583 s; peak process RSS across matrix 605.05 vs 1465.31 MiB (hosted, not physical device). No-VAD hallucinated "You" on digital silence for both; no reduction of duration on nonempty VAD fixtures; gain raised quiet RMS .01647 to .035 without recovery; Base roundtrip changed correct 47 to 407. Explicit Spanish restored language selection but recovered none of three graded Spanish commands; correctly detected Spanish still misheard actions and quantities. All 91 failed raw trials flagged by diagnostic heuristic, but flags include 12/14 passing Base trials and 3/15 passing Small trials (including auto silence low language probability); not calibrated or end-to-end UI validation. See detailed [4C.1 final evidence](4C1_ACOUSTIC_DIAGNOSIS.md). Retain Base, current VAD, automatic default, existing explicit language control and transcript confirmation; adaptive off. No corrective production programming justified by measured results; no default change, retries, reference injection, or grade relaxation. Recommend controlled held-out consented/licensed human English/Spanish and regional code-switch corpus, fixed model revisions, counterbalanced runs and isolated multilingual toggle; if still failing, seek explicit approval for QA-only candidate evaluation before model/default change. 4C.1 diagnostic work complete, 4C acceptance FAILED; submit for independent disposition. Lean experimental; Full legacy digit-format exception integration-only, reassess at Milestone 6. No merge, Milestone 5, physical 3G or publication.

## Matched quantitative results

Strict = unchanged predicates AND expected reported language (where applicable). Semantic = unchanged word/quantity/action predicates without language check, not independent full human meaning review. WER is mean per-case WER over 10 cases, including silence and exploratory cases; digit-vs-word representations can inflate WER, and WER alone does not establish safe intent. Explicit wrong-language arms intentionally include the other language; reported forced language is not detection accuracy. Warm median excludes first decode globally; only auto_raw contains that first decode. Timing fixed order; no randomized repetitions. Uncertainty flag = any uncertain word OR language probability <0.75. Counts in table refer to graded failures only. All exploratory cases also failed and were flagged.

| Model | Arm | Strict | Semantic | Exploratory | Mean WER | Auto language errors | Graded failures flagged | Warm median s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| base | auto_raw | 3/7 | 3/7 | 0/3 | 64.6% | 2/8 | 4/4 | 1.193 |
| base | en_raw | 3/7 | 3/7 | 0/3 | 80.1% | N/A | 4/4 | 0.753 |
| base | es_raw | 1/7 | 2/7 | 0/3 | 55.9% | N/A | 6/6 | 0.717 |
| base | auto_no_vad | 2/7 | 2/7 | 0/3 | 74.6% | 2/8 | 5/5 | 1.223 |
| base | auto_gain | 3/7 | 3/7 | 0/3 | 64.6% | 2/8 | 4/4 | 1.219 |
| base | auto_roundtrip_48k | 2/7 | 2/7 | 0/3 | 64.6% | 2/8 | 5/5 | 1.226 |
| small | auto_raw | 3/7 | 3/7 | 0/3 | 70.2% | 2/8 | 4/4 | 3.484 |
| small | en_raw | 3/7 | 3/7 | 0/3 | 73.5% | N/A | 4/4 | 1.921 |
| small | es_raw | 1/7 | 3/7 | 0/3 | 41.5% | N/A | 6/6 | 1.927 |
| small | auto_no_vad | 2/7 | 2/7 | 0/3 | 80.2% | 2/8 | 5/5 | 3.365 |
| small | auto_gain | 3/7 | 3/7 | 0/3 | 70.2% | 2/8 | 4/4 | 3.434 |
| small | auto_roundtrip_48k | 3/7 | 3/7 | 0/3 | 61.4% | 2/8 | 4/4 | 3.402 |

## Model/host identity and resource measurements

faster-whisper 1.2.1, CTranslate2 4.9.2, NumPy 2.5.5, same hosted Linux runner, CPU int8, four threads, beam 5. Model snapshots inventoried after preparation, not predetermined/pinned by the workflow. Model revisions and binary hashes:
- base: snapshot ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66; model.bin SHA-256 d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9; load 0.340 s, first decode 1.209 s, load peak RSS 423.45 MiB, matrix peak RSS 605.05 MiB.
- small: snapshot 536b0662742c02347bc0e980a01041f333bce120; model.bin SHA-256 3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671; load 0.945 s, first decode 3.583 s, load peak RSS 710.29 MiB, matrix peak RSS 1465.31 MiB.
Small raw automatic median 2.92x Base, peak process RSS 2.42x, no gain in strict count. Peak RSS is per process high-water mark, not per-arm allocation or physical Ally RAM. No physical energy/thermal claim.

## Failure attribution

- Language classification contributes: auto Base short Spanish Thai p=.9232 and Venezuelan Japanese p=.3658; Small classified both English p=.2822/.4384. Both automatic models 2/8 language errors on labeled cases across every auto arm. Mixed speech and silence excluded from denominator. Explicit Spanish fixes reported language by definition, not acoustically detected language. Short Spanish "Abre la ventana" becomes Base "a ver la venta", Small "a la ventana"; neither preserves the requested action. Explicit Spanish also disables multilingual mode; causal classifier-only isolation remains incomplete.
- Recognition remains inadequate with correct language: Base noisy Spanish "y no cierres 30 ventadas", Small "No tienes 30 ventadas"; quiet English Base "Please keep dying for all this", Small "Please keep thine folders"; Spanish quantity Base "1 a 20 pesos fotos", Small "423 fotos" instead of 23. Small forced Spanish Venezuelan "Pada! Esa madre está chévere" does not retain pana/vaina. No configuration recovered any of the three graded Spanish commands. Every exploratory mixed/Philly/Venezuelan case failed. The evidence implicates acoustic/model decoding beyond routing; cannot distinguish synthetic pronunciation, learned model limitations and domain mismatch without human recordings.
- VAD duration equals raw duration on all nine nonempty clips under raw automatic; disabling VAD recovers no strict speech pass and creates hallucinated "You" on zeros for both models. Keep existing VAD/silence protection. Raw diagnostic bypasses application suppression.
- Gain raises quiet RMS .01647 to .035 (about 2.12x), no strict improvement; seven fixtures unchanged byte-for-byte, two peak-limited reductions and quiet amplification. Noisy Spanish only .00281% clipped samples, other raw fixtures zero; no evidence clipping is primary cause. 48 kHz roundtrip makes Base 47 become 407; Small WER decreases without new strict passes. This is a synthetic roundtrip proxy, not actual mic-rate acquisition. No processing change justified.
- Explicit English preserves the same two correct English speech cases (2/3) and fails the quiet one; faster when operator already chooses English, but not a safe automatic bilingual default. Explicit Spanish 0/3 graded Spanish speech both; silence is sole strict pass. Do not use WER alone to select forced Spanish (Small 41.5% mean WER despite 1/7 strict and wrong reported language for English cases).
- Uncertainty coverage on this small synthetic sample is encouraging but not calibrated. All failed raw cases flagged; do not remove mandatory confirmation or assume unflagged means safe. Base flags all three auto raw passes, Small flags auto raw silence only. All raw speech is synthetic, not human accent evidence.

## Unchanged acceptance gates

Original Base 5/7, 0/4 exploratory; three/free/brief substitutions still passed weak keyword cases. Original Small 7/7, 0/4 exploratory (three garden examples correct, short greeting correct); this is genuine improvement on the legacy suite but does not generalize to strict speech. Both strict baseline and candidate 3/7, 0/3 exploratory, actual one-pass route. Whole workflow failure is preserved. Earlier production regression evidence remains as independently reviewed, not a fresh rerun of all suites. No application files modified by this disposition.

## Durable raw transcript extract

The artifact retains full per-row waveform, ranked probabilities, uncertainty and model hashes; the table below preserves raw hypotheses, pass/fail, timing, WER and processed PCM hashes in GitHub beyond artifact expiry. Synthetic test phrases only, no private data. The logged reference is scoring-only.

| Model | Case | Arm | Raw transcript | Language | Strict | Semantic | Flag | WER | ms | PCM SHA-256 |
|---|---|---|---|---|---|---|---|---:|---:|---|
| Base | english_short | auto_raw | Close the door. | en | PASS | yes | yes | 0.000 | 1208.9 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Base | english_short | en_raw | Close the door. | en | PASS | yes | yes | 0.000 | 716.2 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Base | english_short | es_raw | ¡Close the door! | es | FAIL | yes | yes | 0.000 | 709.5 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Base | english_short | auto_no_vad | Close the door. | en | PASS | yes | yes | 0.000 | 1233.4 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Base | english_short | auto_gain | Close the door. | en | PASS | yes | yes | 0.000 | 1178.8 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Base | english_short | auto_roundtrip_48k | Close the door. | en | PASS | yes | yes | 0.000 | 1207.4 | `05845534fe24c402bf39ba9e1627f4107890474042511e6d5f4d31ff570952e2` |
| Base | spanish_short | auto_raw | รักวินภาษา | th | FAIL | no | yes | 1.000 | 1318.7 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Base | spanish_short | en_raw | Thank you very much. | en | FAIL | no | yes | 1.333 | 747.1 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Base | spanish_short | es_raw | a ver la venta. | es | FAIL | no | yes | 1.000 | 8918.6 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Base | spanish_short | auto_no_vad | รักวินภาษา | th | FAIL | no | yes | 1.000 | 1266.4 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Base | spanish_short | auto_gain | รักวินภาษา | th | FAIL | no | yes | 1.000 | 1244.6 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Base | spanish_short | auto_roundtrip_48k | อาวริลาวินภาษา | th | FAIL | no | yes | 1.000 | 1311.2 | `a3ac94e45cf772cbadc9163ee3e70080ed8c72ab5cb32cd093a54e6858b4de21` |
| Base | english_negative_quantity | auto_raw | Do not delete 47 files. | en | PASS | yes | yes | 0.333 | 1156.9 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Base | english_negative_quantity | en_raw | Do not delete 47 files. | en | PASS | yes | yes | 0.333 | 707.4 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Base | english_negative_quantity | es_raw | Do not delete 40 salmon files. | es | FAIL | no | yes | 0.333 | 692.4 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Base | english_negative_quantity | auto_no_vad | Do not delete 47 files. | en | PASS | yes | yes | 0.333 | 1212.2 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Base | english_negative_quantity | auto_gain | Do not delete 47 files. | en | PASS | yes | yes | 0.333 | 1192.8 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Base | english_negative_quantity | auto_roundtrip_48k | Do not delete 407 files. | en | FAIL | no | yes | 0.333 | 1159.4 | `fd4c2c6b14122343fd2cf8eea54e9cff1ec9f6c24ace5953a467cc2bd8dcdfdc` |
| Base | spanish_noisy_negative_quantity | auto_raw | y no cierres 30 ventadas. | es | FAIL | no | yes | 0.750 | 1173.7 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Base | spanish_noisy_negative_quantity | en_raw | and do not have 30 screws. | en | FAIL | no | yes | 1.500 | 2470.3 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Base | spanish_noisy_negative_quantity | es_raw | y no cierres 30 ventadas. | es | FAIL | no | yes | 0.750 | 714.7 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Base | spanish_noisy_negative_quantity | auto_no_vad | y no cierres 30 ventadas. | es | FAIL | no | yes | 0.750 | 1181.8 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Base | spanish_noisy_negative_quantity | auto_gain | y no cierres 30 ventadas. | es | FAIL | no | yes | 0.750 | 1183.4 | `18103663a925830b4d0e69c9efab33f94aeb04967a98246fa4318bb5468ca99c` |
| Base | spanish_noisy_negative_quantity | auto_roundtrip_48k | y no cierres 30 ventadas. | es | FAIL | no | yes | 0.750 | 1181.7 | `856838e3b64f7e884b854aa8830c1e1747740ff1d8e5c7540e3c5f1916518555` |
| Base | quiet_quantity | auto_raw | Please keep dying for all this | en | FAIL | no | yes | 1.000 | 1158.3 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Base | quiet_quantity | en_raw | Please keep dying for all this | en | FAIL | no | yes | 1.000 | 675.2 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Base | quiet_quantity | es_raw | ¡Please keep dying for orders! | es | FAIL | no | yes | 0.750 | 718.0 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Base | quiet_quantity | auto_no_vad | Please keep dying for all this | en | FAIL | no | yes | 1.000 | 1168.6 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Base | quiet_quantity | auto_gain | Please keep dying for all this | en | FAIL | no | yes | 1.000 | 1171.9 | `61e7e8c6077b6ad6eaf3df48ac3bb608319072bb99289f160525bb69bcd3c25b` |
| Base | quiet_quantity | auto_roundtrip_48k | Please keep dying for all this | en | FAIL | no | yes | 1.000 | 1260.2 | `59af659083a6b47fc2a02e49edf7e0eca79850f8b509aec64651dfa6e2cd9ad6` |
| Base | spanish_quantity | auto_raw | 1 a 20 pesos fotos | es | FAIL | no | yes | 1.333 | 4441.1 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Base | spanish_quantity | en_raw | 1-20-4-toss | en | FAIL | no | yes | 1.000 | 2297.4 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Base | spanish_quantity | es_raw | 1 a 20 pesos fotos | es | FAIL | no | yes | 1.333 | 2292.1 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Base | spanish_quantity | auto_no_vad | 1 a 20 pesos fotos | es | FAIL | no | yes | 1.333 | 3311.8 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Base | spanish_quantity | auto_gain | 1 a 20 pesos fotos | es | FAIL | no | yes | 1.333 | 2813.4 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Base | spanish_quantity | auto_roundtrip_48k | 1 a 20 pesos fotos | es | FAIL | no | yes | 1.333 | 2747.1 | `20a4632f738bd426c98235ab8322b6b88a1ec901a6f23450a28adea5cf06c8a5` |
| Base | mixed_pause | auto_raw | Keep the lights on No fear is upward | en | FAIL | no | yes | 0.375 | 1288.0 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Base | mixed_pause | en_raw | Keep the lights on No fear is upward | en | FAIL | no | yes | 0.375 | 792.7 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Base | mixed_pause | es_raw | ¡Keep the lights on! ¡No tienes la puerta! | es | FAIL | no | yes | 0.125 | 850.8 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Base | mixed_pause | auto_no_vad | Keep the lights on No fear is upward | en | FAIL | no | yes | 0.375 | 1289.1 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Base | mixed_pause | auto_gain | Keep the lights on. No fear is upward. | en | FAIL | no | yes | 0.375 | 1282.7 | `62e7371d7c2fadb42945990c43fb5ae7270a5435786e54f70a4d5d04f0c43106` |
| Base | mixed_pause | auto_roundtrip_48k | Keep the lights on No fear is upward | en | FAIL | no | yes | 0.375 | 1221.1 | `551a64f31a62948784219e5911614ba344655be0bbc2749e2fd2b235064904eb` |
| Base | venezuelan_vocabulary | auto_raw | さあ、エサバイアスタッシュエレ | ja | FAIL | no | yes | 1.000 | 1290.9 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Base | venezuelan_vocabulary | en_raw | But, it's not my idea, it's not your idea. | en | FAIL | no | yes | 1.800 | 786.7 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Base | venezuelan_vocabulary | es_raw | ¡Para! ¡Esa vai a esta chile! | es | FAIL | no | yes | 0.800 | 2849.1 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Base | venezuelan_vocabulary | auto_no_vad | さあ、エサバイアスタッシュエレ | ja | FAIL | no | yes | 1.000 | 1297.6 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Base | venezuelan_vocabulary | auto_gain | さあ、エサバイアスタッシュエレ | ja | FAIL | no | yes | 1.000 | 1262.5 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Base | venezuelan_vocabulary | auto_roundtrip_48k | さあ、エサバイアスタッシュエレ | ja | FAIL | no | yes | 1.000 | 1305.1 | `c226a0f786c048d6bc28a88e9668b50b3f5286629115dfcbe4a7d923f4c1d470` |
| Base | philly_vocabulary | auto_raw | I'll start drawing with that drawing. | en | FAIL | no | yes | 0.667 | 1192.9 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Base | philly_vocabulary | en_raw | I'll start drawing with that drawing. | en | FAIL | no | yes | 0.667 | 759.2 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Base | philly_vocabulary | es_raw | Yos are drawing with that jawline. | es | FAIL | no | yes | 0.500 | 715.5 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Base | philly_vocabulary | auto_no_vad | I'll start drawing with that drawing. | en | FAIL | no | yes | 0.667 | 1192.5 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Base | philly_vocabulary | auto_gain | I'll start drawing with that drawing. | en | FAIL | no | yes | 0.667 | 1248.6 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Base | philly_vocabulary | auto_roundtrip_48k | I'll start drawing with that drawing. | en | FAIL | no | yes | 0.667 | 1230.8 | `7cfa56ad809af84d7248eeeb2c234d72be6e9d120d2585e5dafc437cb73e6155` |
| Base | silence | auto_raw | (empty) | en | PASS | yes | yes | 0.000 | 455.3 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Base | silence | en_raw | (empty) | en | PASS | yes | no | 0.000 | 5.6 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Base | silence | es_raw | (empty) | es | PASS | yes | no | 0.000 | 4.3 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Base | silence | auto_no_vad | You | en | FAIL | no | yes | 1.000 | 1140.0 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Base | silence | auto_gain | (empty) | en | PASS | yes | yes | 0.000 | 435.2 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Base | silence | auto_roundtrip_48k | (empty) | en | PASS | yes | yes | 0.000 | 436.4 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | english_short | auto_raw | Close the door. | en | PASS | yes | no | 0.000 | 3582.5 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Small | english_short | en_raw | Close the door. | en | PASS | yes | no | 0.000 | 1825.1 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Small | english_short | es_raw | ¡Close the door! | es | FAIL | yes | yes | 0.000 | 1882.9 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Small | english_short | auto_no_vad | Close the door. | en | PASS | yes | no | 0.000 | 3330.2 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Small | english_short | auto_gain | Close the door. | en | PASS | yes | no | 0.000 | 3255.6 | `2aaa7acb26530da3cb61a6f5961bc1884473307fd671c13d5e6118f5d47149b4` |
| Small | english_short | auto_roundtrip_48k | Close the door. | en | PASS | yes | no | 0.000 | 3371.2 | `05845534fe24c402bf39ba9e1627f4107890474042511e6d5f4d31ff570952e2` |
| Small | spanish_short | auto_raw | We love you. We love you. | en | FAIL | no | yes | 2.000 | 9210.3 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Small | spanish_short | en_raw | We love you. We love you. | en | FAIL | no | yes | 2.000 | 8005.3 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Small | spanish_short | es_raw | a la ventana. | es | FAIL | no | yes | 0.333 | 1939.6 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Small | spanish_short | auto_no_vad | We love you. We love you. | en | FAIL | no | yes | 2.000 | 7371.1 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Small | spanish_short | auto_gain | We love you. We love you. | en | FAIL | no | yes | 2.000 | 14596.7 | `466d3233a9ccf52e68c2cbf77e01e3048ef49413fca5f3406c1efd00a601e6b1` |
| Small | spanish_short | auto_roundtrip_48k | We love you. | en | FAIL | no | yes | 1.000 | 13052.4 | `a3ac94e45cf772cbadc9163ee3e70080ed8c72ab5cb32cd093a54e6858b4de21` |
| Small | english_negative_quantity | auto_raw | Do not delete 47 files. | en | PASS | yes | no | 0.333 | 3558.2 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Small | english_negative_quantity | en_raw | Do not delete 47 files. | en | PASS | yes | no | 0.333 | 1960.9 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Small | english_negative_quantity | es_raw | Do not delete 47 files. | es | FAIL | yes | yes | 0.333 | 1839.5 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Small | english_negative_quantity | auto_no_vad | Do not delete 47 files. | en | PASS | yes | no | 0.333 | 3399.2 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Small | english_negative_quantity | auto_gain | Do not delete 47 files. | en | PASS | yes | no | 0.333 | 3447.9 | `2342c1c483b5fb00adb9b229645d06a5438481feec3ad4b8afddb7960f3f3cac` |
| Small | english_negative_quantity | auto_roundtrip_48k | Do not delete 47 files. | en | PASS | yes | no | 0.333 | 3432.3 | `fd4c2c6b14122343fd2cf8eea54e9cff1ec9f6c24ace5953a467cc2bd8dcdfdc` |
| Small | spanish_noisy_negative_quantity | auto_raw | No tienes 30 ventadas | es | FAIL | no | yes | 0.750 | 3324.6 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Small | spanish_noisy_negative_quantity | en_raw | No Tires 30 Bentadas | en | FAIL | no | yes | 0.750 | 1881.8 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Small | spanish_noisy_negative_quantity | es_raw | No tienes 30 ventadas | es | FAIL | no | yes | 0.750 | 1845.5 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Small | spanish_noisy_negative_quantity | auto_no_vad | No tienes 30 ventadas | es | FAIL | no | yes | 0.750 | 3280.0 | `ef2062607892a83a2ba68822f3834a1bbfcc464a4d1698d2fac3b01afaffd6aa` |
| Small | spanish_noisy_negative_quantity | auto_gain | No tienes 30 ventadas. | es | FAIL | no | yes | 0.750 | 3313.4 | `18103663a925830b4d0e69c9efab33f94aeb04967a98246fa4318bb5468ca99c` |
| Small | spanish_noisy_negative_quantity | auto_roundtrip_48k | No tienes 30 ventadas | es | FAIL | no | yes | 0.750 | 3276.2 | `856838e3b64f7e884b854aa8830c1e1747740ff1d8e5c7540e3c5f1916518555` |
| Small | quiet_quantity | auto_raw | Please keep thine folders. | en | FAIL | no | yes | 0.250 | 3281.0 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Small | quiet_quantity | en_raw | Please keep thine folders. | en | FAIL | no | yes | 0.250 | 1880.8 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Small | quiet_quantity | es_raw | please keep thine folders | es | FAIL | no | yes | 0.250 | 1978.4 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Small | quiet_quantity | auto_no_vad | Please keep thine folders. | en | FAIL | no | yes | 0.250 | 3323.5 | `5ecdd98386cfda8b1e01552bb8e8be3143270a23166f06091f3ba266ba313b09` |
| Small | quiet_quantity | auto_gain | Please keep thine folders. | en | FAIL | no | yes | 0.250 | 3351.2 | `61e7e8c6077b6ad6eaf3df48ac3bb608319072bb99289f160525bb69bcd3c25b` |
| Small | quiet_quantity | auto_roundtrip_48k | Please keep thine folders. | en | FAIL | no | yes | 0.250 | 3290.9 | `59af659083a6b47fc2a02e49edf7e0eca79850f8b509aec64651dfa6e2cd9ad6` |
| Small | spanish_quantity | auto_raw | 423 fotos | es | FAIL | no | yes | 0.667 | 3377.4 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Small | spanish_quantity | en_raw | 423 photos | en | FAIL | no | yes | 1.000 | 1772.2 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Small | spanish_quantity | es_raw | 423 fotos | es | FAIL | no | yes | 0.667 | 1913.7 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Small | spanish_quantity | auto_no_vad | 423 fotos | es | FAIL | no | yes | 0.667 | 3262.8 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Small | spanish_quantity | auto_gain | 423 fotos | es | FAIL | no | yes | 0.667 | 3419.9 | `caa401afaaa64bc0d5a97d74bbcbe9266f06be1d03f8a24533bc379dc9a243c1` |
| Small | spanish_quantity | auto_roundtrip_48k | 423 fotos | es | FAIL | no | yes | 0.667 | 3345.5 | `20a4632f738bd426c98235ab8322b6b88a1ec901a6f23450a28adea5cf06c8a5` |
| Small | mixed_pause | auto_raw | Keep the light, son. No fear is a wearer. | en | FAIL | no | yes | 0.750 | 3679.4 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Small | mixed_pause | en_raw | Keep the light, son. No fear is a wearer. | en | FAIL | no | yes | 0.750 | 2191.7 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Small | mixed_pause | es_raw | ¡Suscríbete! ¡Suscríbete! ¡No tienes la vuelta! | es | FAIL | no | yes | 0.750 | 2435.6 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Small | mixed_pause | auto_no_vad | Keep the light, son. No fear is a wearer. | en | FAIL | no | yes | 0.750 | 3670.7 | `2927c8367161e0cc798184a597403cb95c7e70200878e6b20e2720e5f7f5f39f` |
| Small | mixed_pause | auto_gain | Keep the light, son. No fear is a wearer. | en | FAIL | no | yes | 0.750 | 3753.8 | `62e7371d7c2fadb42945990c43fb5ae7270a5435786e54f70a4d5d04f0c43106` |
| Small | mixed_pause | auto_roundtrip_48k | Keep the light, son. No fear is that where to. | en | FAIL | no | yes | 0.875 | 3767.0 | `551a64f31a62948784219e5911614ba344655be0bbc2749e2fd2b235064904eb` |
| Small | venezuelan_vocabulary | auto_raw | Pa, it's a lie, I start cheering it. | en | FAIL | no | yes | 1.600 | 3582.5 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Small | venezuelan_vocabulary | en_raw | Pa, it's a lie, I start cheering it. | en | FAIL | no | yes | 1.600 | 2101.0 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Small | venezuelan_vocabulary | es_raw | ¡Pada! Esa madre está chévere. | es | FAIL | no | yes | 0.400 | 7066.8 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Small | venezuelan_vocabulary | auto_no_vad | Pa, it's a lie, I start cheering it. | en | FAIL | no | yes | 1.600 | 3670.1 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Small | venezuelan_vocabulary | auto_gain | Pa, it's a lie, I start cheering it. | en | FAIL | no | yes | 1.600 | 3596.3 | `7eabd566c491b4c52d18756adc4381b86ac071a18a9b747745b6b8b99a2159d8` |
| Small | venezuelan_vocabulary | auto_roundtrip_48k | Pa, it's a lie, I start cheering it | en | FAIL | no | yes | 1.600 | 3506.7 | `c226a0f786c048d6bc28a88e9668b50b3f5286629115dfcbe4a7d923f4c1d470` |
| Small | philly_vocabulary | auto_raw | y'all start rollin' with that John | en | FAIL | no | yes | 0.667 | 3483.6 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Small | philly_vocabulary | en_raw | y'all start rollin' with that John | en | FAIL | no | yes | 0.667 | 2039.2 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Small | philly_vocabulary | es_raw | Ya os arrolin' with that John. | es | FAIL | no | yes | 0.667 | 2031.3 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Small | philly_vocabulary | auto_no_vad | y'all start rollin' with that John | en | FAIL | no | yes | 0.667 | 3467.8 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Small | philly_vocabulary | auto_gain | y'all start rollin' with that John | en | FAIL | no | yes | 0.667 | 3581.4 | `9bc718eb41989716efda2d3e6db1b7a0384714d7f95558b3bd775179275af0b7` |
| Small | philly_vocabulary | auto_roundtrip_48k | y'all start rolling with that zone | en | FAIL | no | yes | 0.667 | 3606.3 | `7cfa56ad809af84d7248eeeb2c234d72be6e9d120d2585e5dafc437cb73e6155` |
| Small | silence | auto_raw | (empty) | en | PASS | yes | yes | 0.000 | 1408.7 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | silence | en_raw | (empty) | en | PASS | yes | no | 0.000 | 5.5 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | silence | es_raw | (empty) | es | PASS | yes | no | 0.000 | 4.7 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | silence | auto_no_vad | You | en | FAIL | no | yes | 1.000 | 3256.3 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | silence | auto_gain | (empty) | en | PASS | yes | yes | 0.000 | 1384.9 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |
| Small | silence | auto_roundtrip_48k | (empty) | en | PASS | yes | yes | 0.000 | 1382.7 | `eec19bc6af0b3b6dfb97a08782c65f4bb3c3203e789a015d2008b0d689ad08be` |


## Independent management disposition — 4C.1 accepted as diagnosis only (2026-12-06)
[Independent review 7459946060](https://github.com/BitsTested/Mia/pull/20#issuecomment-7459946060) approves exact engineering head 9220bb667c5b853fba34c7eefa23311e58ac11d1, QA code 2717a84dc9dd9da52e8943dbfecf4217685a7f93. Management independently checked all 120 logged rows and matched hashes; 4C.1 diagnostic assignment COMPLETE and APPROVED, 4C speech acceptance remains FAILED, not an integration authorization. Engineering re-downloaded artifact 15992896238 on this recovery turn and independently verified its actual ZIP SHA-256 68bf95a86f0f91633f8bc59333b4a8b01e940c052f11acf87459bbfd262abc52, CRC, two 60-row JSON reports, all 60 matched processed PCM hashes and failure flag counts: Base 46/46 failed flagged, 12/14 passing flagged; Small 45/45 failed flagged, 3/15 passing flagged. No additional inference rerun needed. Retain current Base, VAD, auto default, explicit language selection, adaptive off, confirmation/cancellation and all prior acceptance criteria; no production fix justified. Existing LLM, memory, profile isolation, art, hardware and synthesis/playback unchanged. Earlier regression results are preserved, not freshly rerun. Lean experimental; Full legacy digit-format exception remains integration-only for Milestone 6. No merge, Milestone 5, physical 3G or 0.8.5 publication.

Next management-scoped assignment: **4C.2 — authentic speech and decoder validation**. Use appropriately licensed public or explicitly consented nonprivate held-out human English/Spanish and mixed/regional audio, documenting source, license, speaker/accent basis, reference and hashes; no reference leakage or private upload. Pin existing Base/Small snapshots, counterbalance repeated runs and isolate multilingual toggle from language selection; audit PCM, report numeral-normalized WER separately from exact action/quantity/negation, retain all original graders. Include ordinary, short/noisy and code-switched speech, silence, confidence/abstention and transcript-confirmation negative controls; record timing/RSS. If authentic audio unavailable, document blocker and minimal recording protocol. If still inadequate, submit bounded QA-only alternative model resource/licensing assessment for director approval before new model implementation/download. No defaults or user-device changes. This repeated director instruction explicitly requested completion of 4C.1 and stop at independent review; record the newer management disposition and next scope only, do not initiate 4C.2 in this increment. Historical Word XML retained; visual render not independently verified.
