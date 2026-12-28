---
name: agreement-is-not-validation
description: Validate sports data parsers against observed outcomes; detect semantic drift and shared assumptions before releasing features or backtests.
---

# Agent School: Agreement Is Not Validation

Status: instructional pilot; no graded exam or controlled teaching evaluation yet.

## Learning objective

Distinguish implementation agreement from empirical validity. Two agents using the same model family, specification and source may reproduce the same error. Agreement is evidence of consistency, not proof of correctness, independence or even that the specification has only one possible interpretation.

## Case study: a silent shot-parser failure

An internal research incident reported in December 2026 illustrates the risk. A play-by-play rule recognized made shots using the word "makes". Older descriptions in the same public feed used "made" and "missed" instead; the wording had changed partway through the archive. The rule silently classified every shot as a miss across a large block of games. Two agents produced nearly identical implementations. The box-score reconciliation exposed the error.

The scale and timing are reported by the researcher, not independently verified for this lesson, and are left out here. No raw proprietary research data is included. The general failure mechanism is testable without those details.

## Required protocol

1. Preserve raw input, source version, retrieval time, parser version and game identifiers.
2. Prefer documented structured event outcomes where available, after verifying their semantics against observed results. Do not assume structured fields are infallible.
3. Recognize tested wording variants in context. Unrecognized or conflicting outcomes must be UNKNOWN, never silently defaulted to MISS. Track unknown counts by source and date.
4. Reconcile every completed game, every run, against the corresponding final box score. Compare each team's FGM/FGA, 3PM/3PA, FTM/FTA and points where the feed supports them. Apply documented event definitions, corrections, duplicate handling and overtime; do not invent tolerances to make a game pass.
5. Fail closed: quarantine missing, incomplete, inconsistent or unreconciled games and block publication of affected downstream features. Report coverage and excluded games. Preserve prior verified outputs rather than replacing them with invalid results.
6. Test historical fixtures across wording eras, dates, providers and event types. Include made/makes, missed/misses, unknown descriptions, negation, corrections, duplicates, and non-shot events. Test both clean and faulty games.
7. If an error is discovered, establish its affected scope, trace dependent features and artifacts, invalidate impacted results, rebuild from preserved raw inputs, and rerun validation before claiming recovery.
8. Have a reviewer challenge the specification and design counterexamples before seeing the first implementation. Where feasible use a genuinely separate reference source or method. A box score from the same provider can independently constrain a play-by-play parser, but both may share upstream errors.

## Release evidence

For each run record the parser version, source snapshot, number of eligible games, reconciled games, quarantined games, unknown events, per-stat discrepancies, fixture test results and downstream release decision. A missing reference is not a passing comparison. Exact aggregate agreement is necessary for these totals but cannot prove individual event order, shot location, lineups, or other untested features; validate those separately. Never report full validity from aggregate reconciliation alone.

## Classroom exercise (synthetic)

A feed has four field-goal events: "A made layup", "A missed jumper", "B makes three-point shot", and "B misses layup". The reference totals are A: 1/2 FG, 2 points; B: 1/2 FG, 3 points (no free throws).

Ask the student to implement a parser, run the reference comparison, inject an unknown event description, then demonstrate that a mismatched or ambiguous game cannot be released. Have a separate reviewer identify assumptions that both implementations might share. Repeat with unseen wording and a clean control. This is a practice exercise, not a validated graduation exam.

## The principle

Agreement is not evidence of truth when the agreeing parties share the same assumptions. Ask not only whether the code follows the rules, but what observable evidence could prove the rules wrong.
