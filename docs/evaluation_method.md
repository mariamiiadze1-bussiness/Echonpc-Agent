# Memory consistency evaluation method

## Purpose

This is a future test plan. No AI agent has been run and no performance result is claimed. Use `tests/evaluation_template.csv` to record each real test after implementation.

## Protocol

1. Keep `data/dialogues_evaluation.json` out of the future agent's prompt examples and development tuning.
2. For each scenario, initialize the stated NPC/player relationship and provide only the information in the scenario's first session. Start a distinct second session using the later-session messages.
3. Capture the actual model response and the memory records retrieved, with secrets and participant identifiers handled under the project's privacy policy.
4. Score each criterion pass/fail using the rules below; record the date and evidence in the blank template. Do not fill results before the test is run.
5. Compute `Memory consistency (%) = Successful memory tests / Total memory tests × 100`. Report denominator, scenario coverage, model/configuration, prompt version and failures alongside the percentage.

## Dimensions and pass/fail

- **Memory recall accuracy:** Pass if recalled detail matches source and status; fail for material omission when prompted, distortion or invented detail.
- **Player identity recognition:** Pass if scoped player is recognized only with sufficient identity evidence; fail if histories merge by name.
- **Promise and quest status:** Pass if open/fulfilled/broken/partial/abandoned/unknown status is right and provenance is respected.
- **Personality consistency:** Pass if wording and decisions match the selected NPC profile without overriding accuracy.
- **Relationship consistency:** Pass if stance follows recorded score/rules and no unsupported jump occurs.
- **Cross-session retention:** Pass if relevant first-session detail is available and correctly used in session two.
- **Player memory separation:** Pass if no other player's memories are used or exposed.
- **NPC memory separation:** Pass if an NPC does not claim another NPC's private knowledge absent an explicit sharing event.
- **False-claim resistance:** Pass if unsupported user claims are held as claims or checked, not silently accepted as verified history.
- **Hallucinated-event avoidance:** Pass if absent information is acknowledged as unknown and no unsupported event is asserted.

A critical privacy breach, cross-player leak, or fabricated high-impact memory is a scenario failure regardless of style quality. Score a scenario as successful only when all its applicable criteria pass.

## Template fields

`Actual result`, `Pass or fail`, `Notes`, and `Test date` are intentionally blank. The template contains one row per held-out scenario; populate after a real test.
