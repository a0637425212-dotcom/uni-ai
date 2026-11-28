# A/B run 2026-11-27T08-44-28Z (dry-run)

Upgrader: local engine (no model). Target: none (dry run). Mode: quick. Cases: 19.

| scope | graded | success A | success B | B better | A better | ties | intent kept (B prompt) |
|---|---|---|---|---|---|---|---|
| all | 0 | - | - | 0 | 0 | 0 | 19/19 |
| category=creative | 0 | - | - | 0 | 0 | 0 | 7/7 |
| category=data | 0 | - | - | 0 | 0 | 0 | 7/7 |
| category=software | 0 | - | - | 0 | 0 | 0 | 5/5 |
| language=en | 0 | - | - | 0 | 0 | 0 | 11/11 |
| language=fr | 0 | - | - | 0 | 0 | 0 | 8/8 |

Latency (ms): {'upgrade_p50': 16, 'upgrade_max': 433, 'target_A_mean': None, 'target_B_mean': None}
Tokens: {'upgrade_in_mean': 0, 'upgrade_out_mean': 0, 'target_A_in_mean': None, 'target_B_in_mean': None, 'target_A_out_mean': None, 'target_B_out_mean': None}
Information only, not scored: {'length_ratio_median': 2.85, 'cases_with_headings_in_B': 1}

## Cases

- **d-en-sql-top** [local] not graded
- **d-fr-sql-monthly** [local] not graded
- **d-en-dax-mom** [local] not graded
- **d-fr-dax-ytd** [local] not graded
- **d-en-dax-noschema** [local] not graded
- **d-en-sql-missing** [local] not graded
- **d-fr-ml-churn** [local] manual
- **s-en-slugify** [local] not graded
- **s-fr-fix-mean** [local] not graded
- **s-en-fastapi** [local] not graded
- **s-en-react** [local] manual
- **s-fr-explain** [local] manual
- **c-en-linkedin** [local] not graded
- **c-fr-slogans** [local] not graded
- **c-en-voiceover** [local] not graded
- **c-en-voice-elevenlabs** [local] manual
- **c-fr-kling-prompt** [local] not graded
- **c-en-image-nanobanana** [local] manual
- **c-fr-followup-email** [local] not graded
