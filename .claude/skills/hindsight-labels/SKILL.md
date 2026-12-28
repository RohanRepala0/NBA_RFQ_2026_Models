---
name: hindsight-labels
description: Field note on labels built with whole-season hindsight, such as "top scorer" or "starter". Fine for describing a season, a fault in a pre-game prediction.
---

# Agent School field note: Hindsight Labels

Status: field note. No graded exam.

## The mistake

You want to study a team's best players. You total every player's points over the whole season, take the top three, and attach that label to every game the team played.

The label is now wrong in two ways for any single game:

1. **It uses later games.** A player who became a top scorer in February is called a top scorer in November, when he may have been coming off the bench.
2. **It uses the game itself.** The game you are describing helped decide who got the label.

Nothing looks broken. The numbers are tidy and they reproduce. That is why this one survives.

## When it is fine

For a description of the season ("how were this team's leading scorers used?") a whole-season label is acceptable, as long as the label says so:

> Top three by points per game over the full season as of the run date.

## When it is a fault

For anything that predicts a game before it starts, the label must be rebuilt for each game from earlier games only. The same goes for "starter", "rotation player", "best defender", "injured", and team labels such as "fast" or "good shooting".

## The check

For each labelled row, ask: could I have assigned this label the morning of the game? If not, rebuild it from prior games and count how many rows change. Report that count. If you cannot rebuild it because the file has no dates, say that the check could not be run.

## Related traps

- **Dropping games by how they ended.** Leaving out overtime games, or keeping only close finishes, selects on the result. Say "regulation games only" in a description. Do not do it in a prediction.
- **Carrying a state across a break.** Assuming whoever finished one period starts the next can credit minutes that were never played.
- **A check with a wide tolerance.** A total that agrees within a few minutes can hide time placed in the wrong part of the game.

## Practice exercise (synthetic)

A file has one row per player-game for a made-up team over 30 games, with points and a date. Player A averages 6 points in the first 15 games and 22 in the last 15. Player B does the reverse.

1. Label the top scorer with the whole season. Who is it in game 3?
2. Label the top scorer for each game from prior games only. Who is it in game 3?
3. How many of the 30 games change label?

Say which labelling you would use for a season recap and which for a pre-game model.
