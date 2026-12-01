# Immediate points, minutes and event breakdown

This audit reuses the exploratory migration cohorts. It is evidence
about error structure, with no promotion or holdout tuning. Three
validation weeks and the previously observed evaluation periods were
processed. Each fit admits only previously settled labels on the archived
kickoff proxy. The appearance-conditioned model estimates the probability
of playing, then multiplies it by conditional points or a role-specific
event or minutes estimate.

| Season | Recent-five points MAE / RMSE | Direct pooled | Appearance-conditioned |
| --- | ---: | ---: | ---: |
| 2025/26 | 1.012 / 2.078 | 0.975 / 1.938 | 0.963 / 1.934 |
| 2026/27 | 1.160 / 2.153 | 1.129 / 2.037 | 1.127 / 2.032 |

Role-specific minutes conditioning moved 2025/26 aggregate MAE from
13.831 to 13.780 while raising RMSE from 25.021 to 25.058. For forwards,
MAE fell from 13.328 to 12.909 while RMSE rose from 22.729 to 22.920.
Goalkeeper minutes deteriorated on both measures. The CSV gives per-role
minutes, goals, assists, clean sheets, saves, defensive contributions and
bonus. No pooled result is assumed to apply across roles.

Aggregate points improved for both losses largely because low-scoring
rows dominate. On 2025/26 actual scores of 7+, conditional absolute
error was 2,921 across 430 rows versus 2,803 for recent-five. On 2026/27
it was 731 versus 688 across 115 rows. Weekly position leaders selected
by the conditional model averaged 3.83 actual points in the short
2026/27 sample versus 4.42 for recent-five. That makes aggregate
improvement insufficient grounds to change captain or squad policy.
The top-decile CSV measures forecast-selected calibration and oracle
overlap separately from the realized-score error bands.

Official prospective receipts expose penalty order for 66 players,
direct free kicks for 72 and corners/indirect free kicks for 92.
The GW13 capture contains 400 non-null news timestamps and 400 availability
estimates. The availability field is explicitly withheld for the
earlier GW14 capture because GW13 was still the official next event.
The timestamps preserve evidence in those snapshots only. They do not
give a historical injury timeline or direct matchup labels.

```sh
python -m fpl_engine.position_research artifacts/migration/legacy/FPL-Core-Insights-main/data artifacts/research/position-new
python -m fpl_engine.role_evidence experiments/prospective/2026-27-gw13-matched-prior3
```
