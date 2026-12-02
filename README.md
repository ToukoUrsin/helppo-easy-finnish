# Helppo: Finnish public services in Easy Finnish

An instruction dataset of 1,302 real services from the Suomi.fi Service Catalogue, each with a citizen's question and a grounded answer in Easy Finnish (selkosuomi), built with Adaption's Adaptive Data, plus a live assistant that finds the right service for any question with Adaption's file search.

**Live demo:** https://hk-adaption-dataset-chall.fly.dev (ask your own question in Finnish or English, examples, results, downloads)
**Video (1:37):** https://youtu.be/pXaLyMQIvAM

**The number:** on 199 held-out questions judged blind by two model families, Helppo answers are **usable for 71%** against **60%** for the best prompt-only baseline (difference 11 points, 95% CI 2 to 20), keep **92% of the key facts** against 70%, and contain an invented claim in 13% against 27%. The live assistant names a fitting service for **84%** of the same questions out of 25,744 services, against **56%** for Adaption's file search alone and **26%** for keyword search. Every number here is in [`data/release/numbers.json`](data/release/numbers.json); how to reproduce it is under [Reproduce](#reproduce).

Built by Touko Ursin with AI agents (Claude).

## Who it is for

11–14% of people in Finland (632,000–812,000 by Selkokeskus's 2025 estimate) need easy-to-read language, according to Selkokeskus, the Finnish Centre for Easy Language: people with intellectual disabilities, dyslexia or aphasia, many older people, and people learning Finnish. Official service descriptions are written for everyone else: the official texts in the held-out set average 131 words of administrative Finnish.

The assistant this dataset is for answers one question about one real service: direct answer first, short sentences, common words, terms explained, and only facts that the official text states. When the text does not say something the person asked (a price, an address), it says so ("Palvelun kuvaus ei kerro hintaa": the service description does not say the price) and points to the organisation that provides the service.

## The data

| File | Rows | What |
|---|---|---|
| [`data/release/seed_original.csv`](data/release/seed_original.csv) | 1,586 | **Original dataset** sent to Adaption: question, official text as the completion, context (service, organisation, area, text). |
| [`data/release/adaption_v4_strict.csv`](data/release/adaption_v4_strict.csv) | 1,586 | Raw Adaptive Data output, iteration 3 (context + strict Easy Finnish blueprint), before the gate. The released answers start from these. |
| [`data/release/adaption_v3_easy.csv`](data/release/adaption_v3_easy.csv) | 1,586 | Raw Adaptive Data output, iteration 2 (context + first Easy Finnish blueprint). |
| [`data/release/adaption_v1_default.csv`](data/release/adaption_v1_default.csv) | 1,586 | Raw Adaptive Data output with default settings (iteration 1). |
| [`data/release/helppo_easy_finnish.jsonl`](data/release/helppo_easy_finnish.jsonl) / [`.csv`](data/release/helppo_easy_finnish.csv) | 1,302 | **Improved dataset**: question (fi, en), official text, Easy Finnish answer, English gloss, reference facts, source URL, split, gate result. |
| [`data/release/helppo_chat_train.jsonl`](data/release/helppo_chat_train.jsonl) | 1,136 | Train split in chat format, ready for fine-tuning. |
| [`data/release/eval_judgements.jsonl`](data/release/eval_judgements.jsonl) | 398 | Every blind judgement on the held-out rows (both judges, all 9 systems). |
| [`data/release/eval_judgements_earlier_run.jsonl`](data/release/eval_judgements_earlier_run.jsonl) | 398 | An earlier full judging run of 7 systems on the same rows (before iteration 3), to show how much judge scores move between runs. |
| [`data/release/eval_gate_results.jsonl`](data/release/eval_gate_results.jsonl) | 199 | What each gate did to each held-out row (pass, repaired, dropped), needed to recompute *usable*. |
| [`data/release/assistant_eval.jsonl`](data/release/assistant_eval.jsonl) | 199 | The live-assistant evaluation: the service it named, the Adaption search-only pick, both judges' verdicts. |
| [`data/release/autoscientist_eval.jsonl`](data/release/autoscientist_eval.jsonl) | 24 | Base and AutoScientist-tuned Qwen3.5-4B answers on held-out rows, with both judges' scores. |
| [`data/SAMPLES.md`](data/SAMPLES.md) | 10 | Ten held-out rows in every version, with English glosses. |

**Source and licence.** All official texts come from the [Suomi.fi Service Catalogue](https://palvelutietovaranto.suomi.fi/) open API (Digital and Population Data Services Agency), licensed CC0 1.0. I took a full snapshot (30,033 services) on 1–2 December 2026 and kept citizen-facing services with 400–3,500 characters of description and no personal contact details; 1,600 were sampled, stratified by service class, and 200 service names were held out for evaluation. Most providers are public bodies (municipalities, wellbeing areas, state agencies, parishes); about 110 released rows come from associations and about 50 from companies that list their services in the catalogue. The released dataset is CC0 1.0 as well. Code is MIT.

**What is real and what is synthetic.** The official texts, services, organisations and links are real. The questions (in Finnish and English) and the 3–6 reference facts per row were written by Claude Opus 5.5 from each official text and are synthetic; every row says so (`question_synthetic: true`). No personal data: rows with personal contact details were excluded before anything was generated.

## How I used Adaption

1. **Seed upload.** `seed_original.csv` (prompt = question, completion = official text, context = service + organisation + area + official text).
2. **Iteration 1, default settings** (`scripts/run_adaption.py … v1_default`): column mapping prompt/completion, recipe deduplication. Dataset `1a7a97b8-710c-497e-b23a-151558e5d23a`. Answers stayed long and bureaucratic (median 174 words) and the judges found unsupported claims in 94% of them.
3. **Pilot** with a first Easy Finnish blueprint (30 rows): easy, but it invented steps and websites, so the blueprint was rewritten to put truth first ([`scripts/blueprint_v3.txt`](scripts/blueprint_v3.txt)).
4. **Iteration 2** (`v3_easy_grounded`): official text mapped as a context column, the grounded blueprint as `brand_controls.blueprint`, length `concise`, deduplication. Dataset `79bbc8f4-f71f-4fb8-9c07-1259a16e91eb`, 16 credits.
5. **Iteration 3** (`v4_easy_strict`): the same with a stricter blueprint ([`scripts/blueprint_v4.txt`](scripts/blueprint_v4.txt)): keep conditions exactly as strict as the text ("voi" stays a possibility), keep who does what, answer only what the question needs. Run on the held-out rows first (dataset `2ffd248f-c4df-4247-818d-85e5ae65b218`, 2 credits), judged, then on the train rows (dataset `7774db0d-04f4-4872-9a14-b0a0e4164f4d`, 14 credits). Before the gate it has fewer invented claims than iteration 2 (38% against 47% of held-out answers) at the same usable share (41%).
6. **Grounding gate** (`scripts/gate.py`, outside Adaption): Claude Sonnet 5.5 checks each adapted answer claim by claim against its official text and lists language errors and sentences that break Easy Finnish rules; problem answers are rewritten from the official text by Claude Sonnet 5.5 and re-checked, up to three rounds; answers that still contain an unsupported claim are dropped. Of 1,586 iteration 3 rows: 7 passed as written, 1,295 were repaired, 284 were dropped. So the released answers are Claude rewrites of Adaption drafts; the table below shows what the drafts add.
7. **Wording** (`scripts/wording.py`): the gate's "Teksti ei kerro…" (the text does not say) becomes "Palvelun kuvaus ei kerro…" (the service description does not say), because a reader never sees "the text". Nothing else changes.
8. **Catalogue search** (`scripts/build_catalogue.py`): all 25,744 citizen services with 300–8,000 characters of text uploaded as an Adaption dataset (`41b380dc-9047-4b5e-ba1b-40e2566323bf`) and indexed for retrieval (`datasets.index`, hybrid search).
9. **Live assistant** in the demo: Adaption's Responses API (`deepseek-v4-flash`) with Adaption's `file_search` tool on that index. The model searches (up to 3 times), picks one service and answers in Easy Finnish from that service's text only, with the same blueprint as instructions ([`web/assistant.txt`](web/assistant.txt)).
10. **AutoScientist**: fine-tuned Qwen3.5-4B on the iteration 2 train split (below).

**Adaption's own quality score**, reported as it came: iteration 1 6 → 6.7, iteration 2 6 → 4.1, iteration 3 6 → 4.0. The score falls for the Easy Finnish runs because short answers replace long, complete texts; a probe with a rubric that only checks length suggested that on context datasets the custom evaluation does not score the answer alone. So the blind judging below is the main evidence, as the participant guide asks.

## Evaluation

Each held-out row has a question, the official text and reference facts written before any answer existed. For each row, the answers of all 9 systems were shuffled, labelled A, B, C… and judged together, separately by **Claude Opus 5.5** and **DeepSeek V4 Flash** (on Adaption). Judges saw the question, the service, organisation and area, the official text and the reference facts, never the system names. They marked which facts each answer keeps, listed claims the text does not support, and rated directness, Easy Finnish (1–5) and language.

**Primary metric, fixed before the final run:** an answer is *usable* only if both judges say it answers directly, rate it 4–5 for Easy Finnish and find no unsupported claim. Rows the gate dropped count as not usable.

| System (199 held-out rows) | Usable [95% CI] | Key facts kept | Has an invented claim (either judge) | Easy Finnish 1–5 | Words |
|---|---|---|---|---|---|
| Official text | **0%** [0%–0%] | 100% | 0% | 1.1 | 131 |
| Plain prompt | **58%** [51%–65%] | 55% | 18% | 4.2 | 32 |
| Full prompt | **60%** [54%–67%] | 70% | 27% | 4.3 | 47 |
| Full prompt + gate | **71%** [64%–77%] | 87% | 17% | 4.8 | 71 |
| Adaptive Data, default | **0%** [0%–0%] | 89% | 94% | 2.2 | 174 |
| Adaptive Data + blueprint | **41%** [35%–48%] | 82% | 47% | 4.2 | 59 |
| Adaptive Data + blueprint + gate | **64%** [57%–70%] | 91% | 20% | 4.8 | 77 |
| Adaptive Data + strict blueprint | **41%** [35%–48%] | 86% | 38% | 4.2 | 60 |
| Helppo dataset (ours) | **71%** [65%–77%] | 92% | 13% | 4.8 | 77 |

Systems: *Official text* is the seed. *Plain prompt*: gemma-4-31b on Adaption asked in one line to answer in Easy Finnish from the text. *Full prompt*: the same model with the whole blueprint as its system prompt. *Full prompt + gate*: those answers through the same gate as Helppo. *Adaptive Data* rows are Adaption's raw outputs; *+ gate* rows are those outputs through the gate.

What this shows, and what it does not:
- **Against prompting:** Helppo is more usable than the best prompt-only baseline (71% vs 60%, difference 11 points, CI 2 to 20; against the plain prompt 13 points, CI 4 to 22), keeps more of the key facts (92% vs 70% and 55%) and has fewer answers with an invented claim than the full prompt (13% vs 27%, CI for the difference −22 to −7; against the plain prompt's 18% the difference is not significant, CI −13 to 3).
- **The gate does much of the work.** The same gate on full-prompt answers is just as usable (71% vs 71%, CI −8 to 8). What Adaptive Data adds under the gate: more key facts kept (92% vs 87%, CI for the difference 3 to 7 points) and fewer invented claims (13% vs 17%, CI −10 to 2, not significant).
- **Iteration 3 beat iteration 2** after the gate (71% vs 64% usable, 13% vs 20% with an invented claim), so the release moved to it.
- **The judges disagree on order.** Claude Opus rates Helppo most usable (81%; full prompt + gate 79%, plain prompt 60%). DeepSeek rates the short plain-prompt answers highest (89%; full prompt 84%, full prompt + gate 75%, Helppo 73%). Both put the gated Adaptive Data answers first on facts kept. Per-judge numbers are in `numbers.json` (`per_judge`).
- **Against the official text:** the official text is never usable as an Easy Finnish answer (Easy Finnish 1.1/5). Counting only the held-out rows that stay in the release, Helppo is usable for 86%.
- **Changes after a first look,** all on these held-out rows: (1) a first full run repaired with gemma-4-31b and was below the prompt-only baselines because repairs copied official wording back in; I compared repair models on a separate 30-row development set, switched to Claude Sonnet 5.5 and re-ran everything. (2) Iteration 3 was written after seeing iteration 2's results; both stay in the table. (3) The wording change above; a first version said "Suomi.fi-sivu ei kerro" (the Suomi.fi page does not say), which the DeepSeek judge flagged as an unsupported claim, so the final wording was picked on 24 train rows (DeepSeek flagged the line in 4 of 24 with "Palvelun kuvaus", 20 of 24 with "Suomi.fi-sivu"). After each change every system was judged again in one blind round. The metric did not change.

### The live assistant

| 199 held-out questions, 25,744 services | Names a fitting service [95% CI] | Names the exact service the question came from |
|---|---|---|
| Helppo assistant (Adaption file_search + deepseek-v4-flash) | **84%** [79%–89%] | 66% |
| Adaption file search alone: one hybrid search with the question as asked, top result | 56% [49%–62%] | 47% |
| Keyword search: BM25 on Finnish word stems, top result | 26% [20%–32%] | 24% |
| Check: the service the question was written from | 96% | – |

The held-out questions were asked in Finnish (`scripts/eval_assistant.py`). *Fitting* means both judges (Claude Opus 5.5 and DeepSeek V4 Flash), seeing the question and the candidate services shuffled without labels, say the service is a right place for this person: the right topic, and a provider that serves where they live or a national service (`scripts/judge_assistant.py`). No pick counts as a miss; the assistant said nothing fits for 6% of questions. The strongest baseline is Adaption's own search without a model choosing (`scripts/eval_search_only.py`): the assistant is 28 points above it (CI 20 to 36) and 58 above keyword search (CI 51 to 66). Median time per question 13 s, 1.5 searches on average. Per-question picks and both judges' verdicts: [`data/release/assistant_eval.jsonl`](data/release/assistant_eval.jsonl).

The assistant instructions were changed once after a first look at these questions (v1: fits 71%, exact 59%, nothing found 13%): the misses were mostly local services when the question named no town, and municipal picks where the wellbeing area provides the service, so the instructions now say who provides social and health services and to prefer national services when no town is named. The same 199 questions were then re-run and re-judged; they are no longer fully held out for the assistant, and the v1 numbers stay here for that reason.

## AutoScientist

Adaption AutoScientist fine-tuned Qwen/Qwen3.5-4B on the 1,147-row train split of the iteration 2 release (3 iterations; best: LoRA r32, 5 epochs, learning rate 8e-05). Its own evaluation reported a best win rate of 0.27 against a target of 0.7. I downloaded the adapter and ran base and fine-tuned model myself (CPU, greedy, at most 320 new tokens, the same official text + question as input and no instructions) on the first 24 held-out rows, judged blind like the main evaluation. Usable: fine-tuned 33% against base 0% (difference 33 points, 95% CI 12 to 54); key facts kept 82% against 67%; answers with an invented claim 67% against 88%; Easy Finnish 4.3 against 2.3/5; words 71 against 95 (67% of base answers hit the length cap). 24 rows is a small sample: CPU generation took about 1–6 minutes per answer.

| 24 held-out rows | Usable [95% CI] | Key facts kept | Has an invented claim | Easy Finnish 1–5 | Words |
|---|---|---|---|---|---|
| Qwen3.5-4B + AutoScientist LoRA | **33%** [17%–54%] | 82% | 67% | 4.3 | 71 |
| Qwen3.5-4B base | **0%** [0%–0%] | 67% | 88% | 2.3 | 95 |

AutoScientist run `1d0048bc-9c14-49eb-970b-847b187a976c`. The fine-tuned model learned the Easy Finnish form, but a 4B model still invents details in most answers, so it is not used in the live demo (Adaption does not host trained models; the demo uses a hosted model with retrieval instead). Answers and judgements: [`data/release/autoscientist_eval.jsonl`](data/release/autoscientist_eval.jsonl); scripts: `ft_eval/gen.py`, `scripts/judge.py`, `scripts/ft_metrics.py`.

## Reproduce

```
# needs ADAPTION_API_KEY; Claude calls (questions, gate, Opus judge, glosses) use ANTHROPIC_API_KEY
python3 scripts/fetch_ptv.py raw/ && python3 scripts/fetch_ptv_rest.py raw/ 0 8   # Suomi.fi Service Catalogue snapshot
cat raw/services*.jsonl > raw/all.jsonl
python3 scripts/select_rows.py raw/all.jsonl selected.jsonl 1600
python3 scripts/gen_questions.py selected.jsonl questions.jsonl                 # questions + reference facts (Claude Opus)
python3 scripts/prepare_seed.py selected.jsonl questions.jsonl d0/              # rows.jsonl + seed_original.csv
python3 scripts/run_adaption.py seed_original.csv v4_easy_strict v4.json        # iteration 3 (v1_default, v3_easy_grounded: iterations 1-2)
python3 scripts/wait_adaption.py v4.json v4.csv && python3 scripts/csv_answers.py v4.csv v4.jsonl
REPAIRER=claude-sonnet-5-5 ROUNDS=3 python3 scripts/gate.py rows.jsonl v4.jsonl helppo_gate.jsonl
python3 scripts/wording.py helppo_gate.jsonl helppo_final.jsonl answer fi        # "Teksti ei kerro" -> "Palvelun kuvaus ei kerro"
python3 scripts/baseline.py rows.jsonl bl_plain.jsonl plain     # and: blueprint; then gate.py on bl_blueprint.jsonl
python3 scripts/judge.py rows.jsonl sys_final.json judge_opus.jsonl opus      # and: deepseek (all 9 systems, blind)
python3 scripts/metrics.py rows.jsonl sys_final.json judge_opus.jsonl judge_deepseek.jsonl - metrics.json
# live assistant
python3 scripts/build_catalogue.py raw/all.jsonl catalogue.csv catalogue_meta.json   # then upload + index on Adaption
python3 scripts/eval_assistant.py rows.jsonl catalogue.csv web/data/live.json DATASET_ID assistant_eval_fi.jsonl fi
python3 scripts/eval_search_only.py rows.jsonl DATASET_ID assistant_search_only.jsonl          # baseline: Adaption file search alone
EXTRA=search_only=assistant_search_only.jsonl python3 scripts/judge_assistant.py rows.jsonl catalogue.csv assistant_eval_fi.jsonl assistant_judge_opus.jsonl opus   # and: deepseek
SEARCH_ONLY=assistant_search_only.jsonl python3 scripts/assistant_metrics.py rows.jsonl catalogue.csv assistant_eval_fi.jsonl DATASET_ID runs/assistant_metrics.json assistant_judge_*.jsonl
python3 scripts/present.py metrics.json runs/ data/release web/public/data
```
Each script's docstring gives its exact arguments. Language-model outputs vary between runs, so a re-run gives close but not identical numbers.

## Architecture

- `scripts/`: the pipeline above (Python; Adaption SDK, Anthropic SDK).
- `web/`: the demo. One Bun server (`server.ts`): static pages, gzip, and `POST /api/ask`, which calls Adaption's Responses API (`deepseek-v4-flash`) with `file_search` over the catalogue dataset and the blueprint + [`assistant.txt`](web/assistant.txt) as instructions, then links the chosen service to Suomi.fi and, when it is in the dataset, to its Helppo row. Rate-limited per IP and per day, with retries when Adaption is busy; past the limit it shows a saved answer from an earlier live run (only for the example questions) and says so. The Ask page works in Finnish or English. Plain HTML, CSS and JS front end. Runs on one Fly.io machine that stops when idle.

## Limits

- Questions and reference facts are model-written. No native-speaker or Easy Language expert has reviewed the rows yet; the guide recommends that and it is the next step.
- All judges are language models. The gate's checker and rewriter (Claude Sonnet) share a model family with one judge (Claude Opus), which may favour its style; the other judge (DeepSeek) is from another family and prefers the short plain-prompt answers, *usable* needs both, and each judge's numbers are published. The *official text* system is the same text the judges get as the source, so it cannot be judged blind.
- The gate drops answers it cannot fix (284 of 1,586 rows), so the dataset is smaller than the seed, and the services it drops may be the hardest ones. By the judges' own reading, 12% of the held-out rows that stay in the release still contain a claim the official text does not support.
- Gate repairs make answers longer than the prompt-only ones: Helppo answers average 77 words, the plain prompt 32, the official texts 131.
- The synthetic questions often name the person's town, which makes finding the right local service easier than for real questions. Few rows come from some big national providers (for example Kela), because the sample is stratified by service class, not by how often people need a service.
- 43 official texts end in "..." because the catalogue's own summary is cut there; answers are written from the text as published.
- Judge scores move between runs. With the same judge prompt, the same plain-prompt answers were usable 68% of the time in an earlier run that showed the judges 7 systems side by side, and 58% in the final run with 9. A swing that size is close to Helppo's margin over the best baseline; the confidence intervals cover the sample of rows, not judge variance. The earlier run is released as eval_judgements_earlier_run.jsonl.
- The live assistant's answers are written on the spot by `deepseek-v4-flash` and are not passed through the gate or checked by a person; the page says so and links the official text. For 16% of held-out questions it names no fitting service (a wrong pick, or none). Its answer rules were edited after the evaluation (mention a missing fact only when asked; the server names the question's language so English and Swedish questions get a summary); how it finds the service is unchanged. Phone numbers and email addresses are removed from its catalogue index, so it points to the service's Suomi.fi page for contact details. Answers take 10–20 seconds, sometimes up to 30.
- `official_text` joins the catalogue's summary and description as published; in 261 rows the description repeats the summary. It is kept as is because it is the exact text every system and judge saw.
- 741 of the 1,302 released answers (57%) say what the service description does not tell (“Palvelun kuvaus ei kerro…”), sometimes about something the question did not ask; 40 use a first-person “En tiedä…” instead. One train row (r0630) is a catalogue test template (“Mallipohja”).
- Two rows (r0098, r0468) carried a group email address and a staff mobile number from the catalogue; both are replaced with [sähköposti] / [puhelinnumero] in every released file, after judging.
- Official texts change; each row records its service id and last modified date.

## Team

Touko Ursin (Helsinki, Finland). Built by Touko Ursin with AI agents (Claude).

## Licence

Code: MIT (see `LICENSE`). Data: CC0 1.0, like its source.
