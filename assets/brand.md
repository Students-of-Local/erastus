# Erastus brand

Erastus looks like a well-kept municipal treasury ledger: warm rag paper, deep ledger green ink, and one burnished brass accent. Quiet, exact, and legible on screen, in dark mode, and in black-and-white print.

## Mark

The Erastus mark is an architectural **E** built from two bookkeeping conventions: a vertical ledger column spine on the left and a reconciled accounting double-rule at the bottom. Every shape is flat vector geometry on a 512x512 integer grid with no gradients, blur, drop shadows, or embedded text.

| File | Use |
| --- | --- |
| `assets/mark.svg` | Primary mark on light paper or white backgrounds |
| `assets/mark-dark.svg` | Mark on deep green or dark backgrounds |
| `assets/mark-mono.svg` | Single-ink `currentColor` mark for print and monochrome contexts |
| `assets/mark-512.png` | 512x512 square icon on deep ledger green (`#163A2E`) |
| `assets/logo.svg` | Horizontal lockup (mark and wordmark) for light backgrounds |
| `assets/logo-dark.svg` | Horizontal lockup for dark backgrounds |
| `assets/logo.png` | 1280x400 horizontal lockup rendered on warm rag paper (`#F6F3EC`) |
| `assets/social.png` | 1280x640 GitHub social preview card |

## Palette

Every text and mark pairing below was verified against WCAG 2.1 contrast thresholds (AA is 4.5:1 for normal text; AAA is 7.0:1).

| Token | Light | Dark | Role | Verified contrast |
| --- | --- | --- | --- | --- |
| `--paper` | `#F6F3EC` | `#0F211B` | Page background | canvas |
| `--paper-raised` | `#FFFDF8` | `#163A2E` | Raised surfaces, cards, social field | canvas |
| `--paper-sunken` | `#EAE3D5` | `#0A1712` | Wells, table headers, inline code | canvas |
| `--ledger-green` | `#163A2E` | `#F5F0E4` | Primary brand color, headings, mark ink | 11.29:1 on `#F6F3EC` (AAA); 11.00:1 `#F5F0E4` on `#163A2E` (AAA) |
| `--ink` | `#15231E` | `#F5F0E4` | Body text | 14.68:1 on `#F6F3EC` (AAA); 14.73:1 on `#0F211B` (AAA) |
| `--muted` | `#465C54` | `#A8BDB4` | Secondary labels and captions | 6.49:1 on `#F6F3EC` (AA); 8.46:1 on `#0F211B` (AAA); 6.32:1 on `#163A2E` (AA) |
| `--brass` | `#855D14` | `#DFB256` | Restrained accent, reconciled total rule | 5.30:1 on `#F6F3EC` (AA); 6.34:1 on `#163A2E` (AA); 8.49:1 on `#0F211B` (AAA) |
| `--rule` | `#DDD6C7` | `#284F41` | Hairlines and table dividers | decorative |

Never use color alone to signal a warning, refusal, or total. Pair color with explicit labels and symbols.

## Typography

| Role | Primary face | Fallback stack |
| --- | --- | --- |
| Wordmark and display headings | **Noto Serif** 600 | `'Noto Serif', Georgia, 'Liberation Serif', 'DejaVu Serif', serif` |
| Interface and body text | **Noto Sans** 400 to 600 | `'Noto Sans', 'Liberation Sans', 'Helvetica Neue', Arial, sans-serif` |
| Numbers and tables | Tabular numerals (`font-variant-numeric: tabular-nums`) | Same body face or system monospace for code |

- Set display headings in Noto Serif 600 with slightly tight tracking (`-0.01em` to `-0.02em`).
- Keep `logo.svg` wordmarks in real `<text>` with the declared serif fallback stack so they render cleanly across browsers and `rsvg-convert`.
- No gradients, grain, glassmorphism, or drop shadows.

## Clear space and sizing

- Keep clear space around the mark equal to at least the width of the vertical ledger spine (`68` units on the `512` grid, or roughly `13%` of mark height) on all four sides.
- Minimum mark size: `16px` digital, `6mm` print. At `16px`, the spine, entry bars, and double-rule remain separate and legible.
- Minimum horizontal lockup width: `120px`.

## Voice

Direct, warm, adult. Plain American English, short sentences, concrete verbs, exact figures, and zero em or en dashes. Cite official sources, state what the engine does not cover, and never promise a tax, aid, or financial outcome.

## Do and do not

**Do:**
- Pair deep ledger green (`#163A2E`) with warm rag paper (`#F6F3EC`) or cream (`#F5F0E4`).
- Use `mark-mono.svg` in black on white or white on black for print and single-ink contexts.
- Keep the brass accent restrained to the reconciled double-rule and primary markers.

**Do not:**
- Recolor the mark in Aquinas rust or copy another Students of Local sibling mark.
- Add coins, dollar signs, saint portraits, clipart, gradients, glows, or drop shadows.
- Impersonate or claim affiliation with any commercial bookkeeping firm.
- Claim trademark registration.
