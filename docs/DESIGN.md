# Say It Back: design direction v2 (9 Dec)

Garv's verdict on v1 (the cream "paper chart" look): **too much text, and the colours and fonts feel old.** He chose the direction **"modern voice product"**. v1 is replaced. Source: Garv's answers plus ui-ux-pro-max (`--design-system`, variance 6, motion 6, density 4). I took its Swiss-minimal style and Figtree font, and rejected its red primary, because red reads as alarm in a health app.

## The one idea: a voice stage
The session is a **dark stage with a living orb in the centre**: the orb is the helper. It breathes when idle, ripples with the patient's mic level while they speak, and pulses while the helper talks. Only the **current** exchange is on screen, as one big question and one line of what the patient said. History lives in a side drawer. The understanding map is a row of **ladder pills** across the top that fill in as points finish. The rest of the app is bright, clean and spacious, so the session feels like stepping into a room.

## Rules for "less text"
- At most one sentence of body copy per section, and headlines of 2 to 6 words.
- Show, don't explain: numbers as big tiles, levels as glyphs and pills, quotes as single highlighted lines.
- Anything longer (method, limits, full transcript, every reply) sits behind a disclosure ("Show details").
- No paragraph on any screen longer than 2 lines at 1440 px.

## Tokens
| Role | Value | Notes |
|---|---|---|
| `--bg` | `#FFFFFF` | app background |
| `--surface` | `#F4F6FA` | cards, sections |
| `--ink` | `#0F172A` | text (17:1) |
| `--ink-soft` | `#475569` | secondary text (7.5:1) |
| `--line` | `#E2E8F0` | borders |
| `--stage` | `#0B1220` | session background (dark) |
| `--stage-ink` | `#F8FAFC` | text on the stage |
| `--stage-soft` | `#94A3B8` | secondary text on the stage (7:1 on stage) |
| `--pulse` | `#FF6A3D` | the orb and accent marks only (large and non-text) |
| `--primary` | `#D9431A` | buttons and links; white text 4.6:1 |
| `--focus` | `#2563EB` | 3px focus ring |
| Ladder: unprompted | `#059669` + filled circle | |
| Ladder: after cue | `#D97706` + three-quarter circle | |
| Ladder: after re-teach | `#2563EB` + half circle | |
| Ladder: not yet | `#E11D48` + ring with a dot | |

There are no gradients, no purple, no glassmorphism and no glow halos. The orb is flat: a solid `--pulse` disc with 2 to 3 thin concentric rings that scale with audio level. Shadows are only a soft `0 1px 2px` and `0 8px 24px rgba(15,23,42,.08)` on cards.

## Type
- **Figtree** 600/700/800 for headings, numbers and buttons. Display sizes: 56–72px on the landing, 40px for the session question, 64px numbers on the eval tiles.
- **Noto Sans** 400/500 for body text, 17px, line height 1.5. Use **Noto Sans Devanagari** as the fallback for Hindi.
- Tracking −0.02em on display sizes. Labels are 13px, 600 weight, uppercase, +0.06em.

## Screens (what each one shows; keep the copy this short)
1. **Landing**:
   - Headline "Yes, I understand" is not proof.
   - One line under it: "A voice check that shows the nurse what didn't land."
   - The hero is a live miniature of the stage: the orb pulsing, the ladder pills filling, and a single highlighted quote ("I still think a normal painkiller is fine.") with a red "Not yet" pill.
   - Primary button "Watch a session" and secondary "Try it".
   - Three feature tiles, each an icon + 3–4 words + one short line: Repeat ≠ use · A ladder, not pass/fail · Shows its own errors.
   - A strip of 3 big numbers from the eval (97.8% agreement · 30/30 parrots caught · 0/57 dangerous passes) linking to Evaluation.
2. **Pick a plan**: 6 plan tiles in a 3×2 grid. Each tile has a condition icon, a title, and "5 points · 4 critical". "Paste your own" is a dashed tile.
3. **Review**: a compact list of points as chips (type, critical) with the source line collapsed under each. Start button: "Start session".
4. **Session (the stage)**:
   - Top: ladder pills for each point. The current pill is outlined.
   - Centre: the orb, with the current helper line in 32–40px under it. A tiny "from your plan" chip expands to show the source line.
   - Bottom: the patient's last words in one line (highlighted), a big round push-to-talk button (72px, ring animation), and a Type toggle that opens a single input line.
   - Right: a drawer icon for the full transcript.
   - Emergency: a full-width red banner, `role="alert"`, and the session ends.
5. **Report**:
   - Header with plan name and a ladder summary as a horizontal stacked bar plus counts.
   - Then one card per point: glyph + level pill, title, the patient's quote highlighted, and the next step in one line. "How it went" and the source line are collapsed.
   - Print button.
6. **Replay**: the stage, auto-playing the sample, with a play/pause/step/speed control bar at the bottom.
7. **Evaluation**:
   - 4 big number tiles: Agreement, Kappa, Parrots caught, Dangerous passes. Each tile compares ours to the baseline with a mini bar.
   - One honest sentence: "No system passed a dangerous answer. We win on vague and parroted ones."
   - The by-kind table as a heat grid.
   - Everything else (confusion matrix, language split, rule change, method, limits, browse replies) in disclosures.

## Motion (6/10)
- The orb breathes (scale 1 to 1.04, 3s loop) when idle, rings follow the mic level at 60fps while listening, and it pulses while speaking.
- Ladder pills fill with a 300ms ease-out and a small 1.0 → 1.08 → 1.0 pop.
- Screen enter: 250ms fade + 8px rise, with lists staggered 40ms.
- `prefers-reduced-motion`: no breathing or pops; the rings show a static level bar.

## Accessibility musts (unchanged)
- Contrast of at least 4.5:1 for text.
- Visible focus ring.
- Everything works by keyboard (Space = push to talk).
- `aria-live` for new helper lines and pill changes.
- Glyphs plus labels, never colour alone.
- Text is always available alongside audio, and Type mode is always one click away.
- "SYNTHETIC DATA" stays visible on the plan, session and report screens. The footer keeps "Not a medical device. A prompt for a nurse conversation, not a sign-off." in small text.

## Avoid
Cream/paper backgrounds, serif fonts, walls of text, chat bubbles with avatars, gradients, purple, glow, emoji icons, "AI sparkle" icons, generic card grids with identical icons.
