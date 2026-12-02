# Predeclared post-GW15 role-window trial

Use the first official next event after GW15 that falls within its six-hour
window, has no double Gameweek and permits the recorded hypothetical squad
to be planned legally. The trial is one Gameweek to isolate immediate
form. Use the same hypothetical purchase prices, cash, one free transfer
and empty played-chip ledger as the GW15 protocol. Both sides disable
chips, hits, shrinkage, availability caps and extended club-game planning.
They use the same published season rules and transfer, XI and captain logic.

Request eight prior Gameweeks of official history and use checked events
available by the deadline. Sum fixture points within each observed player
Gameweek. Use up to the last eight observed player Gameweeks for keepers,
five for defenders and midfielders, and three for forwards. Recent Five
uses up to five observed Gameweeks for every position. There is a common
fallback for players without observations, from the same-position recent
records for current eligible players. Rows with no fixture observations
are missing. This defines a prospective translation of the retrospective
hypothesis and need not reproduce historical coverage.

Copy the GW15 JSON to a fresh file beside it or resolve its rules file to
an absolute path. Set the new official event and deadline, set
`model_revision` to the committed revision, set `history_weeks` to 8,
`role_window_trial` to true and `horizon` to 1, and remove `club_games`.
Write to a new artifact directory using the same `plan --benchmark`
command as GW15. Never overwrite either protocol or the original captures.

Retain both digests in independently timestamped storage before the deadline.
Use `seal-archive` to package those frozen files for settlement without
changing them.

After official settlement, compare position and upper-tail errors, legal
decisions, gross and net points, transfer costs and captain contribution.
Aggregate paired uncertainty across prospective origins only when there is
enough coverage. Identical decisions can compare calibration at that
origin but provide no estimate of a decision advantage.
