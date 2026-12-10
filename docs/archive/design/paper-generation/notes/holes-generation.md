# Holes filled: steps 1-4 generation (Fable helper A, 7 Dec 2026)
1 empty answer: seeded draw from answer shapes per type, balanced over 40; saved first.
1 effect answer = study counts + plain mean of absolute gains from printed numbers; significance flag (dagger / "not significant").
1 lint: every answerable question names an invented thing; one variant per dataset name.
2 seed: manifest topic_group (group 2 core IR = 43 papers); keep papers with a numbered results table.
2 structure/refs: pypdf text + one cached Haiku call per donor (headings, table shapes, refs); code checks headings verbatim; map to section roles; refs cited by 2+ seed papers; human skims. ~15 donors.
2 solver: paper-builder's; anchor file (~15 lines) real baseline + range per dataset x measure.
2 one world value per (system, dataset, measure); only planned conflicts differ; recheck after each fact.
2 not-reported: absent = pair never reported; near_miss = + 2 lookalikes differing in one thing; out_of_scope = name nowhere, code searches final text.
2 who did what: invented authors, year, kind, own method; reporting an earlier world method cites it; real refs via concept->key map.
3 papers per question: lookup 1, effect 3-4, best 2-3, trend 3-4, list 2-3, conflict 2, not-reported 0 (+2 near-miss). ~5 questions/paper, cap 6. Per paper ~8-10 evidence, 3 near-miss, 6 background facts.
3 conflict = 2 papers same setting, values apart, later cites earlier; contradictory = abstract overclaims vs own table; gold follows numbers.
4 one seed; Haiku calls cached by hash; tables by code as fixed blocks; ~5 calls/paper, ~100 calls, few dollars, ~20 min (estimate).
Example FlexRank: effect, 3 gain/1 no gain, mean +0.140; BM25 0.506; P3 0.672 (table-only, abstract overclaim), P7 0.689 (plain), P11 0.521 no gain (spread, top-10 only), P16 0.702 (paraphrased). Near-miss P9 MRR@10, P5 Robust04.
Open: plain mean vs pooled change; related work cites world papers without repeating numbers.
