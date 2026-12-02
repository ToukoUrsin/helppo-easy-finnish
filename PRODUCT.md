# Helppo: product context

Assumptions: inferred from the hackathon brief only. Nobody was interviewed; no user is available to ask.

## What it is
An Easy Finnish (selkosuomi) instruction dataset about Finnish public services, built with Adaption's Adaptive Data from the official Suomi.fi Service Catalogue (CC0), plus a small web demo that shows it.

Each row pairs:
- a citizen's question,
- the official service text,
- a grounded Easy Finnish answer.

## Who looks at it
- **Hackathon judges** (Adaption Labs, Hackyard). They spend a few minutes, mostly on laptops and some on phones, and most read no Finnish. They must see within 5 seconds what the dataset does: a dense official text becomes a short, correct answer a struggling reader can act on. They must also see the measured proof against baselines, and how to get the data.
- **Secondary readers:**
  - people who build Finnish assistants for second-language learners, older people and people with intellectual disabilities, dyslexia or aphasia (11–14% of the population, Selkokeskus 2019);
  - public-sector content teams.

## Surfaces
1. **Example viewer.** One real service at a time: the question, the official text against the Easy Finnish answer, an English gloss, and which reference facts the answer keeps.
2. **Ask.** Pick a real service, ask your own question, and get a live grounded answer (Adaption-hosted model). Cached answers appear when the cap is hit.
3. **Results.** The numbers from numbers.json: Adaptive Data against the official text and against naive prompting.
4. **Data.** Download links and the dataset card.

## Mode
Operate (viewer, ask) and Read (results, data).

## Constraints
- Light UI.
- Product first; one thing per screen; works at 390px.
- Every number comes from numbers.json.
- Synthetic parts are labelled: the questions and reference facts are model-generated. The official texts are real.
- No human review happened; say so.
- Public text names only Touko Ursin as the builder.

## Visual authority
The brief pins a reference demo, built with Inter Tight and IBM Plex Mono, warm ink #f4f1ea against near-black, one amber accent #f5b841, and mono uppercase source captions. It also asks for a light UI. Translation: the same type, restraint and single accent, set on a warm paper ground with near-black ink.

## Success
A judge who reads no Finnish understands the before/after in one glance and believes the number because its source and method sit next to it.
