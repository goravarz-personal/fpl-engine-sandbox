# Paired attacking-channel evaluation draft

This protocol has no registered origin. Use only after the reserved
prospective sequence. Compare Recent Five with its paired candidate
under the existing independent-path promotion criteria.

Use a single capture for both arms. Admit official completed fixture
records only when fixture and club IDs and kickoff match the official
calendar, the completed record has an independently verifiable receipt
at or before the forecast capture cutoff, and both team values exist.
Exclude postponed or ambiguous assignments and preserve the counts.
Treat absent fields as unknown. Keep proxies at club level.

Use possession as the single primary tactical channel. Fit a club's
home and away possession separately with the fixed four-match league
venue prior and minimum two club/venue observations from the exploratory
stability audit. Derive the upcoming team's possession expectation as
the mean of its venue profile and the complement of the opponent's
opposite-venue profile. Use only settled fixtures available at capture.
When either profile is absent, use the unchanged champion forecast.

For a common set of earlier eligible player-fixture labels, fit a
single coefficient per outfield position using a ridge regression of
the observed goals-plus-assists points residual from the prior lag-five
component on the centered possession proxy. Use only rolling, prior
possession values at each training fixture. Standardize against training
values alone and set ridge penalty equal to ten training observations
on that scale. Do not fit positions with fewer than 100 covered labels.
Change only expected attacking points, flooring the adjusted attacking
component at zero. Keep chance of appearance, clean sheets, saves and
other components identical in both arms. Record the fitted coefficient
and feature support. This choice of channel follows a retrospective
stability comparison and cannot be validated on its observed fixtures.

Seal the full vectors, source receipts, coefficient and resource state
using the existing predeadline packet. Use the common optimizer, swap
only the forecast vector and settle each held-out Gameweek only after
official checking. Score individual fixture components and aggregate
them once per Gameweek, with a zero only for a confirmed blank. Report
coverage, goal-plus-assist error, 7+ and 10+ discrimination where
distributions are supportable, captain returns, autosubs, immediate net
points and carried net points with matched transfer and chip rules.
Report adverse effects and avoid promotion from a single origin.
