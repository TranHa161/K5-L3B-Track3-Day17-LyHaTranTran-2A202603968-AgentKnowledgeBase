# Benchmark results

25 questions · generator = MODEL_STRONG (`openai/gpt-oss-120b`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 0.15 / 0.6 · fast 0.075 / 0.3

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 44% | 0% | 2.46 | 1.0 | 115 / 445 | 0.0003 | 0 |
| flat | 88% | 93% | 1.33 | 1.0 | 1063 / 232 | 0.0003 | 0 |
| agentic | 90% | 92% | 3.76 | 2.1 | 1783 / 489 | 0.0004 | 0 |
| wiki | 38% | 36% | 1.56 | 1.0 | 2074 / 258 | 0.0005 | 0 |
| graph | 82% | 84% | 1.67 | 1.0 | 2596 / 264 | 0.0005 | 0 |
| hybrid | 84% | 98% | 1.58 | 1.0 | 2744 / 264 | 0.0006 | 0 |

## Accuracy by question type

| type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|
| aggregation (n=2) | 0% | 75% | 50% | 0% | 75% | 75% |
| conflict (n=1) | 50% | 50% | 50% | 50% | 50% | 50% |
| cross_component (n=3) | 100% | 100% | 100% | 0% | 100% | 50% |
| multi_hop (n=4) | 62% | 88% | 88% | 75% | 62% | 100% |
| single_hop (n=13) | 38% | 88% | 96% | 38% | 85% | 88% |
| unanswerable (n=2) | 0% | 100% | 100% | 50% | 100% | 100% |

## One-off indexing cost

| index | LLM calls | tokens in / out | LLM time (s) | cost (USD) |
|---|---|---|---|---|
| wiki | 130 | 174157 / 126972 | 408.7 | 0.0645 |
| graph | 110 | 134631 / 208630 | 829.0 | 0.1454 |

## Per-question scores

| id | type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|---|
| q01 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q02 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q03 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 0.5 | 0.5 |
| q04 | single_hop | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q05 | single_hop | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q06 | multi_hop | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q07 | aggregation | 0.0 | 0.5 | 0.0 | 0.0 | 0.5 | 0.5 |
| q08 | single_hop | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q09 | cross_component | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 0.5 |
| q10 | cross_component | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q11 | conflict | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 |
| q12 | single_hop | 0.0 | 1.0 | 0.5 | 0.5 | 0.5 | 0.5 |
| q13 | single_hop | 0.0 | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 |
| q14 | cross_component | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 0.0 |
| q15 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q16 | single_hop | 0.0 | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 |
| q17 | multi_hop | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q18 | multi_hop | 0.0 | 0.5 | 0.5 | 1.0 | 0.5 | 1.0 |
| q19 | single_hop | 0.5 | 0.5 | 1.0 | 0.5 | 0.0 | 0.5 |
| q20 | single_hop | 1.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q21 | aggregation | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q22 | single_hop | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q23 | multi_hop | 0.5 | 1.0 | 1.0 | 0.0 | 0.0 | 1.0 |
| q24 | unanswerable | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q25 | unanswerable | 0.0 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.
