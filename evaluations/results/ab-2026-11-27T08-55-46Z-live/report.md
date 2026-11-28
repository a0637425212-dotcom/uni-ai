# A/B run 2026-11-27T08-55-46Z (live)

Regraded 2026-11-27T08-58-12Z with the current graders (no new model calls).

Upgrader: nvidia (nvidia/nemotron-3.5-bolt-e4b). Target: nvidia (stand-in target): nvidia/nemotron-3.5-super-vl-120b-a12b. Mode: quick. Cases: 6.

| scope | graded | success A | success B | B better | A better | ties | intent kept (B prompt) |
|---|---|---|---|---|---|---|---|
| all | 6 | 5/6 | 5/6 | 0 | 0 | 6 | 6/6 |
| category=data | 6 | 5/6 | 5/6 | 0 | 0 | 6 | 6/6 |
| language=en | 4 | 3/4 | 3/4 | 0 | 0 | 4 | 4/4 |
| language=fr | 2 | 2/2 | 2/2 | 0 | 0 | 2 | 2/2 |

Latency (ms): {'upgrade_p50': 6787, 'upgrade_max': 7894, 'target_A_mean': 6772.8, 'target_B_mean': 8170.5}
Tokens: {'upgrade_in_mean': 2418.7, 'upgrade_out_mean': 421.3, 'target_A_in_mean': 63.8, 'target_B_in_mean': 112, 'target_A_out_mean': 750.5, 'target_B_out_mean': 938.7}
Information only, not scored: {'length_ratio_median': 1.9900000000000002, 'cases_with_headings_in_B': 0}

## Cases

- **d-en-sql-top** [ai] tie
- **d-fr-sql-monthly** [ai] tie
- **d-en-dax-mom** [local] tie
- **d-fr-dax-ytd** [ai] tie
- **d-en-dax-noschema** [ai] tie: A:dax_disclosed (uses names the user never gave without saying so: sales[revenue]); B:dax_disclosed (empty answer); B hit max_tokens (2048 tokens, 0 chars)
- **d-en-sql-missing** [ai] tie
