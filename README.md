# Helppo: Finnish public services in Easy Finnish

An instruction dataset of 1,305 real Finnish public services, each with a citizen's question and a grounded answer in Easy Finnish (selkosuomi), built with Adaption's Adaptive Data from the official Suomi.fi Service Catalogue.

**Live demo:** https://hk-adaption-dataset-chall.fly.dev (examples, ask your own question, results, downloads)

**The number:** on 199 held-out questions, answers that two blind judges both rated usable went from **0% (official text) to 67% (Helppo)**. Helppo answers keep **91% of the key facts**; the best prompt-only baseline is about as usable (68%, difference −1 point, 95% CI −9 to 8) but keeps only 56% (difference 35 points, CI 31 to 38). Every number here is in [`data/release/numbers.json`](data/release/numbers.json), computed by `scripts/metrics.py` on commit `0f481f7`.

Built by Touko Ursin with AI agents (Claude).

## Who it is for

11–14% of people in Finland (about 650,000–750,000) need easy-to-read language, according to Selkokeskus, the Finnish Centre for Easy Language: people with intellectual disabilities, dyslexia or aphasia, many older people, and people learning Finnish. Official service descriptions are written for everyone else: the official texts in the held-out set average 131 words of administrative Finnish.

The assistant this dataset is for answers one question about one real service: direct answer first, short sentences, common words, terms explained, steps numbered, and only facts that the official text states. When the text does not say something (a price, an address), it says so and points to the organisation that provides the service.

## The data

| File | Rows | What |
|---|---|---|
| [`data/release/seed_original.csv`](data/release/seed_original.csv) | 1,586 | **Original dataset** sent to Adaption: question, official text as the completion, context (service, organisation, area, text). |
| [`data/release/adaption_v3_easy.csv`](data/release/adaption_v3_easy.csv) | 1,586 | Raw Adaptive Data output (context + Easy Finnish blueprint), before the gate. |
| [`data/release/adaption_v1_default.csv`](data/release/adaption_v1_default.csv) | 1,586 | Raw Adaptive Data output with default settings (ablation). |
| [`data/release/helppo_easy_finnish.jsonl`](data/release/helppo_easy_finnish.jsonl) / [`.csv`](data/release/helppo_easy_finnish.csv) | 1,305 | **Improved dataset**: question (fi, en), official text, Easy Finnish answer, English gloss, reference facts, source URL, split, gate result. |
| [`data/release/helppo_chat_train.jsonl`](data/release/helppo_chat_train.jsonl) | 1,147 | Train split in chat format, ready for fine-tuning. |
| [`data/release/eval_judgements.jsonl`](data/release/eval_judgements.jsonl) | 398 | Every blind judgement on the held-out rows (both judges, all systems). |
| [`data/SAMPLES.md`](data/SAMPLES.md) | 10 | Ten held-out rows in every version, with English glosses. |

**Source and licence.** All official texts come from the [Suomi.fi Service Catalogue](https://palvelutietovaranto.suomi.fi/) open API (Digital and Population Data Services Agency), licensed CC0 1.0. I took a full snapshot (30,033 services) on 1–2 December 2026 and kept citizen-facing services with 400–3,500 characters of description and no personal contact details; 1,600 were sampled, stratified by service class, and 200 service names were held out for evaluation. The released dataset is CC0 1.0 as well. Code is MIT.

**What is real and what is synthetic.** The official texts, services, organisations and links are real. The questions (in Finnish and English) and the 3–6 reference facts per row were written by Claude Opus 5.5 from each official text and are synthetic; every row says so (`question_synthetic: true`). No personal data: rows with personal contact details were excluded before anything was generated.

## How I used Adaption

1. **Seed upload.** `seed_original.csv` (prompt = question, completion = official text, context = service + organisation + area + official text).
2. **Adaptive Data, default** (`scripts/run_adaption.py … v1_default`): column mapping prompt/completion, recipe deduplication. Dataset `1a7a97b8-710c-497e-b23a-151558e5d23a`. Answers stayed long and bureaucratic (median 174 words) and judges found unsupported claims in 93% of them.
3. **Pilot with a first Easy Finnish blueprint** (30 rows): the blueprint as brand control made answers easy but invented steps and websites. So the blueprint was rewritten to put truth first ([`scripts/blueprint_v3.txt`](scripts/blueprint_v3.txt)).
4. **Adaptive Data, Easy Finnish** (`v3_easy_grounded`): official text mapped as a context column, the grounded blueprint as `brand_controls.blueprint`, length `concise`, deduplication. Dataset `79bbc8f4-f71f-4fb8-9c07-1259a16e91eb`. Each run was quoted at 16 credits.
5. **Grounding gate** (`scripts/gate.py`, outside Adaption): Claude Sonnet 5.5 checks each adapted answer claim by claim against its official text and lists language errors and sentences that break Easy Finnish rules; problem answers are rewritten from the official text by Claude Sonnet 5.5 and re-checked, up to three rounds; answers that still contain an unsupported claim are dropped. Of 1,586 rows: 14 passed as written, 1,291 were repaired, 281 were dropped.
6. **Live assistant** in the demo: `gemma-4-31b-it` through Adaption's Responses API, with the blueprint as instructions and two dataset rows of the same service class as examples.

**Adaption's own quality score**, reported as it came: default run 6 → 6.7, Easy Finnish run 6 → 4.1. The score falls for the Easy Finnish run because short answers replace long, complete texts; a probe with a rubric that only checks length suggested that on context datasets the custom evaluation does not score the answer alone. So the blind judging below is the main evidence, as the participant guide asks.

## Evaluation

Each held-out row has a question, the official text and reference facts written before any answer existed. For each row, the answers of all 7 systems were shuffled, labelled A, B, C… and judged together, separately by **Claude Opus 5.5** and **DeepSeek V4 Flash** (on Adaption). Judges saw the question, the service, organisation and area, the official text and the reference facts, never the system names. They marked which facts each answer keeps, listed claims the text does not support, and rated directness, Easy Finnish (1–5) and language.

**Primary metric, fixed before the final run:** an answer is *usable* only if both judges say it answers directly, rate it 4–5 for Easy Finnish and find no unsupported claim. Rows the gate dropped count as not usable.

| System (199 held-out rows) | Usable [95% CI] | Key facts kept | Has an invented claim (either judge) | Easy Finnish 1–5 | Words |
|---|---|---|---|---|---|
| Official text | **0%** [0%–0%] | 100% | 0% | 1.1 | 131 |
| Plain prompt | **68%** [61%–74%] | 56% | 11% | 4.3 | 32 |
| Full prompt | **64%** [58%–71%] | 71% | 27% | 4.3 | 47 |
| Adaptive Data, default | **0%** [0%–0%] | 88% | 93% | 2.3 | 174 |
| Adaptive Data + blueprint | **49%** [42%–56%] | 83% | 42% | 4.3 | 59 |
| Full prompt + gate | **73%** [67%–79%] | 87% | 15% | 4.8 | 71 |
| Helppo dataset (ours) | **67%** [60%–73%] | 91% | 18% | 4.8 | 76 |

Systems: *Official text* is the seed. *Plain prompt*: gemma-4-31b on Adaption asked in one line to answer in Easy Finnish from the text. *Full prompt*: the same model with the whole blueprint as its system prompt. *Full prompt + gate*: those answers through the same gate as Helppo. *Adaptive Data* rows are Adaption's raw outputs.

What this shows, and what it does not:
- **Before → after:** the official text is never usable as an Easy Finnish answer (Easy Finnish 1.1/5); Helppo is usable for 67% of held-out questions and, counting only rows that stay in the released dataset, 84%.
- **Against prompting:** the plain prompt is about as usable but drops 44% of the key facts; Helppo keeps 91%.
- **The gate does most of the work.** The same gate on full-prompt answers reached 73% usable (Helppo minus that: −6 points, CI −13 to 1). Adaptive Data's own Easy Finnish output had invented claims in 42% of answers before the gate.
- **One change after a first look.** A first full run used a gate that repaired with gemma-4-31b; judged by Opus alone it was usable for 73% of rows, because repairs copied official wording back in. I saw that on the held-out rows, compared repair models on a separate 30-row development set, switched to Claude Sonnet 5.5, re-ran the whole dataset and the gated baseline with the same new gate, and judged everything again. The metric did not change.
- **Judges disagree in level, not in order of the main systems:** per-judge numbers are in `numbers.json` (`per_judge`).

## AutoScientist

Running: Qwen/Qwen3.5-4B, instruction tuning, 3 iterations, on the 1,147-row train split. Results go here when the run finishes.

## Reproduce

```
# needs ADAPTION_API_KEY; Claude calls (questions, gate, Opus judge, glosses) use ANTHROPIC_API_KEY
python3 scripts/fetch_ptv.py raw/ && python3 scripts/fetch_ptv_rest.py raw/ 0 8   # Suomi.fi Service Catalogue snapshot
cat raw/services*.jsonl > raw/all.jsonl
python3 scripts/select_rows.py raw/all.jsonl selected.jsonl 1600
python3 scripts/gen_questions.py selected.jsonl questions.jsonl                 # questions + reference facts (Claude Opus)
python3 scripts/prepare_seed.py selected.jsonl questions.jsonl d0/              # rows.jsonl + seed_original.csv
python3 scripts/run_adaption.py seed_original.csv v3_easy_grounded v3.json
python3 scripts/wait_adaption.py v3.json v3.csv && python3 scripts/csv_answers.py v3.csv v3.jsonl
REPAIRER=claude-sonnet-5-5 ROUNDS=3 python3 scripts/gate.py rows.jsonl v3.jsonl helppo_gate.jsonl
python3 scripts/baseline.py rows.jsonl bl_plain.jsonl plain     # and: blueprint
python3 scripts/judge.py rows.jsonl sys_final.json judge_opus.jsonl opus      # and: deepseek
python3 scripts/metrics.py rows.jsonl sys_final.json judge_opus.jsonl judge_deepseek.jsonl helppo_gate.jsonl metrics.json
python3 scripts/present.py metrics.json runs/ data/release web/public/data
```
Each script's docstring gives its exact arguments. Language-model outputs vary between runs, so a re-run gives close but not identical numbers.

## Architecture

- `scripts/`: the pipeline above (Python; Adaption SDK, Anthropic SDK).
- `web/`: the demo. One Bun server (`server.ts`): static pages, gzip, and `POST /api/ask`, which calls Adaption's Responses API (`gemma-4-31b-it`) with the blueprint, two example rows and the chosen service's official text. Rate-limited per IP and per day; past the limit or on a timeout it returns the dataset's saved answer and says so. Plain HTML, CSS and JS front end. Runs on one Fly.io machine that stops when idle.

## Limits

- Questions and reference facts are model-written. No native-speaker or Easy Language expert has reviewed the rows yet; the guide recommends that and it is the next step.
- All judges are language models. The gate's checker and rewriter (Claude Sonnet) share a model family with one judge (Claude Opus), which may favour its style; the other judge is from another family, *usable* needs both, and each judge's numbers are published.
- The gate drops answers it cannot fix (281 of 1,586 rows), so the dataset is smaller than the seed, and the services it drops may be the hardest ones.
- The live Ask answers are generated on the spot and are not passed through the gate; the page says to check important details with the organisation.
- Official texts change; each row records its service id and last modified date.

## Team

Touko Ursin (Helsinki, Finland). Built by Touko Ursin with AI agents (Claude).

## Licence

Code: MIT (see `LICENSE`). Data: CC0 1.0, like its source.
