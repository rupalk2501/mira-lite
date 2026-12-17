# Model comparison (2026-12-17)

20 English sentences, 4 each into Finnish, Swedish, German, French and Spanish, sent once to each model. Quality is scored 1 to 5 by `gpt-6.2-sol` as judge. Cost per 1,000 translations is calculated from the average token counts and the price table in `scripts/compare_models.py`. Cost of the judge calls in this run: about $0.027.

| Model | Avg quality (1-5) | Median latency (ms) | Slowest (ms) | Avg tokens in / out | Est. cost per 1,000 translations (USD) | Failed calls |
|---|---|---|---|---|---|---|
| gpt-6-luna | 4.85 | 1384 | 2634 | 67 / 69 | 0.041 | 0 of 20 |
| gpt-6.1-terra | 4.85 | 2810 | 4348 | 67 / 33 | 0.232 | 0 of 20 |
| gpt-6.2-sol | 4.85 | 1558 | 2121 | 67 / 24 | 0.377 | 0 of 20 |

## Limits of this test

- Twenty sentences is a small sample, so small differences in the average score mean little.
- A model is scoring other models' work. If the judge is also one of the models under test, it may favour its own style. Spot-check the CSV by hand.
- Latency is one request per sentence from one laptop, not a load test.
- Models that fail every call appear with `n/a`.
