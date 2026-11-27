# Original asset prompts and inventory

Seven original raster images were generated for this project with the built-in image-generation tool and copied into the repository as optimized WebP assets. The emblem is an original local SVG. No game artwork or existing game characters were used.

## Assets

- `assets/branding/realm-hero.webp`: rainy medieval settlement, distant keep, forest, lantern; wide dark composition with negative space for the hero title.
- `assets/characters/aldric.webp`: mature cautious merchant in dark leather, candlelight, ledger shelves, scales and trading goods; portrait crop.
- `assets/characters/valen.webp`: disciplined knight in dark steel and muted burgundy, castle arch and banners; portrait crop.
- `assets/characters/lyra.webp`: reserved archivist-mage in green robes, ancient books and brass celestial instrument; portrait crop.
- `assets/environments/tavern.webp`: candlelit timber merchant hall, counter, ledgers, jars and rain-dark windows.
- `assets/environments/castle.webp`: stone great hall opening to a rain-cooled courtyard with muted banners.
- `assets/environments/library.webp`: observatory library with tall shelves, brass celestial instrument and restrained green-gold light.
- `assets/branding/emblem.svg`: original echo-line sigil with the project colors.

## Prompt summaries

The full generation direction for every image used an original medieval dark-fantasy setting, cinematic painterly realism, the charcoal/forest/gold palette, no text or logos, no recognizable copyrighted character or setting, and a composition suitable for a responsive interface with legible text overlays. Portrait prompts specified character identity and appearance; scene prompts specified environmental details and negative space for a conversation panel. The hero prompt specified a dark left-center area for the heading. Asset files are already present locally; these summaries are documentation, not a claim that prompts are reproducible byte-for-byte.

## Optimization and fallbacks

The seven PNG source outputs were converted to WebP at quality 87. If an image is missing, the character cards omit it and scene panels fall back to a CSS color treatment. The interface does not fetch images from remote hosts.
