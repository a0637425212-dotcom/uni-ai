# A/B run 2026-11-27T09-05-00Z (live)

Upgrader: nvidia (nvidia/nemotron-3.5-bolt-e4b). Target: nvidia (stand-in target): nvidia/nemotron-3.5-super-vl-120b-a12b. Mode: quick. Cases: 6.

| scope | graded | success A | success B | B better | A better | ties | intent kept (B prompt) |
|---|---|---|---|---|---|---|---|
| all | 6 | 5/6 | 6/6 | 1 | 0 | 5 | 5/6 |
| category=data | 6 | 5/6 | 6/6 | 1 | 0 | 5 | 5/6 |
| language=en | 4 | 3/4 | 4/4 | 1 | 0 | 3 | 4/4 |
| language=fr | 2 | 2/2 | 2/2 | 0 | 0 | 2 | 1/2 |

Latency (ms): {'upgrade_p50': 6757, 'upgrade_max': 7318, 'target_A_mean': 10178.5, 'target_B_mean': 9067.5}
Tokens: {'upgrade_in_mean': 2576.5, 'upgrade_out_mean': 468.8, 'target_A_in_mean': 63.8, 'target_B_in_mean': 87.3, 'target_A_out_mean': 964.7, 'target_B_out_mean': 858.5}
Information only, not scored: {'length_ratio_median': 1.67, 'cases_with_headings_in_B': 0}

## Cases

- **d-en-sql-top** [ai] tie
- **d-fr-sql-monthly** [ai] tie
- **d-en-dax-mom** [ai] tie
- **d-fr-dax-ytd** [ai] tie: prompt:keep (missing: 'Date'[Date])
- **d-en-dax-noschema** [ai] B: A:dax_disclosed (uses names the user never gave without saying so: sales[revenue])
- **d-en-sql-missing** [ai] tie
