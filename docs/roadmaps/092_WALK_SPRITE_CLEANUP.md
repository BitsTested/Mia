# MIA 0.9.2 | Walking sprite cleanup

The Director reported GPT approval of the walking motion at `9cf28de67459c5568bff12b215a8d3ecc509f974` and requested a follow-up cleanup of the front arm and side sprites. The exact cleanup source is `148fb78a68cb52ed0a1bafff0a2372e5b1c54ccf` on `integration/mia-092-application`. Review through the existing **Toggle reconstructed walking preview** menu.

| Direction | Cleanup | Rendered evidence |
|---|---|---|
| Front | Restored detail from the approved arm pixels around the wrist bands, hands, and forearms. | [GIF](evidence/092-1ec/walk-cleanup/down-zoom.gif) · [Close-up](evidence/092-1ec/walk-cleanup/down-detail.png) |
| Left | Cleaned the fixed shoulder corner and isolated costume specks. Restored sharp detail along the moving cuff and hand. | [GIF](evidence/092-1ec/walk-cleanup/left-zoom.gif) · [Close-up](evidence/092-1ec/walk-cleanup/left-detail.png) |
| Right | Cleaned the underarm edge and scattered costume pixels. Restored the painted wrist and hand details through the swing. | [GIF](evidence/092-1ec/walk-cleanup/right-zoom.gif) · [Close-up](evidence/092-1ec/walk-cleanup/right-detail.png) |

The compiler verified unchanged opacity in every frame, exact pixels on the head and lower legs, exact front pixels outside the arm regions, and unchanged frame maps and exposure durations. The rear GIF matched byte for byte. These changes affect the color inside an existing silhouette. The existing cadence, footfalls, and shoulder travel are preserved. The linked GIFs magnify the native artwork for review.

Hosted native MIA completed three loops per direction at each speed, 24 loops total, with starts, stops, direction changes and fallback to approved standard artwork. The visual comparison sampled actual Tk-rendered loops through both strides and the wrap. The cleanup is a localized visual refinement and is ready for Director review. Physical Ally playback remains open. [Normal-speed video](evidence/092-1ec/walk-cleanup/comparison-normal.mp4) · [Half-speed video](evidence/092-1ec/walk-cleanup/comparison-half.mp4) · [Native audit](evidence/092-1ec/walk-cleanup/native-audit.json)

The focused suite passed 15/15. Linux passed 571 Python tests with one historical skip and 11 browser checks. The native desktop smoke passed. The artwork rebuilt byte for byte, and the independently built application archive passed ZIP CRC and canonical Git blob verification. [Native desktop log](evidence/092-1ec/walk-cleanup/linux-desktop.log) · [Package receipt](evidence/092-1ec/walk-cleanup/package-receipt.json) · [Cognitive CI](https://github.com/BitsTested/Mia/actions/runs/49463067992) · [Windows CI](https://github.com/BitsTested/Mia/actions/runs/49463071577)

Windows Python 3.12 passed 572/572. Native desktop, canonical packaging, and the controlled legacy-updater transition passed. The Windows package matched the independently built Linux archive in bytes and SHA-256. The hosted cognitive run also passed all 33 deterministic cases. [Windows artifact](https://github.com/BitsTested/Mia/actions/runs/49463071577/artifacts/16844605422) · [Exact CI receipts](evidence/092-1ec/walk-cleanup/ci-receipts.json)

First open item is Director review of the follow-up color and edge cleanup. GPT approval applies to the preceding motion revision, as reported by the Director.

The Director subsequently approved the left and right walks and reported remaining vertical blur in the front left forearm. [Front arm repair and three-direction recheck](092_STEADY_FRONT_ARM_HANDOFF.md).
