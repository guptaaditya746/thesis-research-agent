# Holes filled: step 5 checks + case study 2 scoring (Fable helper B, 7 Dec 2026)
Step 5:
- Code first (markers, names, numbers, cells); Qwen span verifier + blind reader; contradictions by code. Haiku never judges itself.
- Pass per paper: all question facts verified, >=95% background, 0 clashes. Repair paragraph -> rewrite paper -> drop paper+questions. Unclear -> human.
- Not-reported gold checked: code searches all papers + reader additions for method+measure+setting; hit = fix paper or drop question.
- Hand check 50: fixed seed, 10 per level, every paper/type once; blind to Qwen verdict; record stated/value/setting/place/level; compare with Qwen.
- RAG second check: one untuned system (PaperQA2 / long-context), same scorer; disagreements hand-labelled gold wrong / paper wrong / question unclear / system wrong.
- Shortcut: Haiku + Qwen closed-book, 3 runs; rewrite questions both get right. Realism: counts vs 100 Webis + blind real/fake 10+10.
Case study 2:
- Output: answer, not-reported flag, cited paper ids, evidence quote/offsets (scorer format).
- Scores: answer right; citation right; evidence overlaps recorded position; strict all-three.
- Not-reported: correct abstains + wrong abstains; near-miss bait; always/never-abstain baselines.
- Judge: hand-label all 40 answers of the main system, report agreement.
- Small sample: counts + 95% bootstrap intervals (~±13 pts at n=40); 3 runs; gaps <15 pts not shown.
- Freeze system or 10 dev / 30 test; baselines closed-book, all-papers-in-prompt, PaperQA2; failure labels not retrieved / read wrong / answered wrong.
Headline numbers + bars: fact recall 100% question facts, >=95% all; hand check >=48/50, >=90% agree w/ Qwen; 0 clashes, >=90% world statements planted;
gold vs second reader >=90% agree, 0 open gold errors; closed-book <=2/30; realism counts within middle 90% of Webis, human real/fake <=70%.
Unverified: PaperQA2/long-context baselines currently run; Webis PDF text extraction quality.
