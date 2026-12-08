# Fixed venue-shot keeper save comparison

Use the earlier validated matching of 90-minute starting goalkeepers to
opposing team shots on target. This is a team exposure proxy. For each
target fixture, use only previous rounds and require kickoff at least 24
hours before the first target fixture. The player window is the last
eight full starts for the same club, with at least three observed.
Estimate a save fraction using the observed saves with a 12-shot prior
at the pooled historical save fraction. Multiply by the existing
fixed home/away matchup shot estimate and retain the recent-saves
mean when support is missing.

Compare conditional save MAE/RMSE, save-point MAE, ranked save deltas
and matched goalkeeper choices. Keep clean-sheet, goal-conceded and
other projections identical. For selection, add only the difference
in expected save points to Recent Five, prorated using previously
fitted minutes. Evaluate starter/backup decisions across common
two-keeper pairs before reading official labels, skip incomplete pairs,
and apply ordinary goalkeeper substitution. Pair totals overlap and
are a directional diagnostic, not cumulative manager points.

The first replay uses checked GW13 and GW14, with real fixture identity
and a chronological kickoff proxy. Shot receipts arrived after these
deadlines. The replay is exploratory, with no independent seal. The
separate genuine predeadline path must exclude those receipts. No live
trial is authorized and Recent Five remains the operational champion.
