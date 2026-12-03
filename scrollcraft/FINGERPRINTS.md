# Fingerprints

Every site you build with **scroll-craft** gets one row here, appended after it
ships. The registry exists so your next build can prove it is a different page
rather than a re-skin of one you already made.

This file is **yours**. It starts empty on purpose: the gate is about not
repeating *yourself*, so it has nothing to say until you have built something.

The rules and the gate live in the skill's
`references/uniqueness.md`. Short version:

**A new build must differ from EVERY row below on at least 4 of the 6
dimensions.** Four against each row individually, not four on average across the
table. If a planned build fails, change the plan. Never edit a row to make room
for it.

The six dimensions are: **grammar**, **nav treatment**, **hero device**,
**act-sequence shape**, **close pattern**, **signature move**.

Dimension 6 is free, because a signature move is unique by definition. So the
gate really asks for three more out of the remaining five, and a build that
changes only grammar and world will fail it.

---

## The registry

| Build | Grammar | Nav treatment | Hero device | Act-sequence shape | Close pattern | Signature move | World | Port |
|---|---|---|---|---|---|---|---|---|

*(empty: your first build has nothing to clear, so build whatever the interview
points at. From the second onwards, this table is the constraint.)*

---

## What is taken

Add a bullet here whenever a build claims something a later build should avoid
reusing: a grammar, a nav treatment, a close pattern, a signature move, an
act-count-and-length band. The shared columns are what the next build inherits
as a constraint, so writing them down is the whole point.

Nothing is taken yet.

---

## Appending a row

After shipping, add one line to the table and one bullet to **What is taken** if
the build claimed something new. Fill every column. Say what the build shares
with existing rows.

Rows are append-only. A build that has been superseded stays in the table,
because the space it occupies is still occupied.

---

## Worked example

The skill's author kept a registry of twelve builds across eight page grammars.
If you want to see what a filled-in table looks like, and which shapes tend to
collide, read `EXAMPLES.md` in the scroll-craft repository. Treat it as
illustration only: those rows are somebody else's builds and they do **not**
constrain yours.

| Build | Grammar | Nav treatment | Hero device | Act-sequence shape | Close pattern | Signature move | World | Port |
|---|---|---|---|---|---|---|---|---|
| yedisu (school prospectus, 2026-11-30) | Chaptered editorial | Margin folio (chapter numeral + title, inked per ground) + contents drawer + one "Ön kayıt" pill | Title page on paper, no photo; an empty student passport object lies across the composition, logo watermark parallax | Title + 5 chapters, hard-cut grounds paper/white/navy/paper/red/paper/navy; flow+in, parallax media column, reveal wipe, count, bespoke stamping; ~12.3vh desktop | Colophon on navy: CTA as a running line + form; the full passport lands in the colophon with a "Sıradaki: siz" slot | A passport that travels from title page to the margin and is stamped by each of the 12 real mobility programmes as its ledger row is read, then lands in the colophon | Photographic (school's own photos), editorial type, no generation | Static HTML |

Note, yedisu rev 2 (same build, 2026-11-30): owner asked for a bigger, more visible passport, faster filling, and a shorter, simpler page. Chapter openers folded into compact chapter heads, Sonrası chapter and news cut, passport now parks large in a sticky column beside a compact ledger in IV and fills within about one screen. ~6.7vh desktop.
