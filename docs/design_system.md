# EchoNPC interface design system

## Visual identity

- Deep charcoal black `#0B0D10` for the canvas and dialogue surfaces.
- Dark forest green `#14251F` for quiet panels and controls.
- Antique gold `#C6A15B` for focus, dividers and small highlights.
- Warm parchment `#E8DDC5` for primary reading text.
- Muted stone grey `#92958F` for secondary text.
- Dark burgundy `#542B32` as a restrained character accent.
- Cinzel is used for headings and Inter for interface copy, with Georgia/Arial/system fallbacks if online fonts are unavailable.

## Components

Navigation uses the emblem, product wordmark and six routes. Character cards share a portrait, role, short description, three personality tags, memory specialties and an unlinked relationship note. The interaction room uses a character selector, scene-backed dialogue area and a collapsible memory panel. The memory panel shows an empty state and an explicitly illustrative 50/100 neutral scale from the rules file. The journal uses character, category and search filters and is empty unless the user opts into fictional scenario examples.

## Accessibility and responsive rules

Text has high contrast against dark surfaces, controls have visible borders and labels, and hover motion is brief. A `prefers-reduced-motion` rule disables transitions. Streamlit's responsive columns wrap to a single-column flow on narrow screens; expanders make the character navigation and memory panel collapsible. Images are local WebP files with Streamlit fallback behavior if missing. Check keyboard focus and screen-reader labels manually in the target browser.

## Design assumptions awaiting survey validation

The information hierarchy, alias-first entry, optional email field, suggested starters, three-column room and memory-journal filters are product design assumptions. They are not presented as participant requests. Revise them after actual survey results are provided and analyzed.
