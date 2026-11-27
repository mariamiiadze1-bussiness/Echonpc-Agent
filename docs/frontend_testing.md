# Frontend testing record

This file records checks completed for the Phase 2 prototype. Repeat them after future edits.

## Automated and startup checks

- Python syntax compilation passed for `app.py`, `data_access.py`, and all modules under `components/`, `views/`, and `services/` using the project virtual environment.
- Streamlit 1.67.0 started locally at `http://127.0.0.1:8501`.
- Streamlit `AppTest` loaded the app with zero app exceptions. The bare-mode run emitted Streamlit's expected missing `ScriptRunContext` warning; printing some Unicode labels also hit the Windows console's legacy encoding, without affecting the app.
- `scripts/validate_dataset.py` passed: 60 unique scenarios with the expected 45/15 reference/evaluation split, category coverage, profiles, CSV, and blank evaluation template. This is structural dataset validation, not an AI performance test.

## Manual browser checks

The local app was opened in the in-app browser at a narrow mobile width of approximately 319 px. Home, the compact navigation, character selection, the interaction room, the journal, and About were reviewed. The interaction-room columns stacked vertically; switching characters updated the corresponding content. The journal remained empty by default; enabling the fictional-example switch showed labeled development examples, and category filtering narrowed the list. The player-entry flow showed validation for a missing alias and accepted a temporary test alias with consent. A sample dialogue appeared with the development-mode disclosure; it was not sent to an AI. Clearing the conversation removed the temporary dialogue. AppTest also checked route navigation, journal category/search filtering, and reset behavior.

Desktop and tablet widths, keyboard-only navigation, and screen-reader behavior have not been manually reviewed.

## Interactive world-map redesign checks (2026-11-26)

- Python syntax compilation passed for `app.py`, `data_access.py`, and modules under `components/`, `views/`, and `services/`.
- The dataset validator passed with the expected 60 unique scenarios and 45/15 reference/evaluation split.
- Streamlit started locally and was opened in Chrome at a desktop viewport of approximately 1190 × 810 px.
- Manually checked the opening screen, Enter the Realm route, visible five-waypoint map, selecting the castle and traveling to Sir Valen, the Memory Archive route, and returning from the map to the opening screen.
- Switched from Sir Valen to Lyra and back; Sir Valen's temporary test message remained in his session conversation. The message was labeled development-only and was not sent to an AI or saved as memory.
- The compact interaction layout kept the character controls and message composer visible; memory/relationship details were collapsed by default.
- Mobile layout, keyboard-only use, and screen-reader behavior have not been rechecked for this redesign. Desktop visual inspection found and removed the redundant selected-destination label that overlapped the map travel button.

## Limitations

No test measures model quality or persistent memory because neither service is integrated. The journal examples come only from the fictional development/reference dataset and do not represent player history or survey results.
