# Outfit Planner Agent

**Author:** Konrad Chojnacki 481876

## Installation

Clone the repository:

```bash
git clone <your-repository-url>
cd <your-repository-directory>
```

Install uv

```bash
uv sync --locked
cp .env.example .env
```

Add the individual OpenRouter key to `.env`

Verify the setup:

```bash
uv run pytest
```

## Project Brief

- **Project title:** Outfit Planner Agent
- **Intended user:** Anyone deciding what to wear who can describe where they're
  going, the weather, and any preferences or constraints in one sentence.
- **Problem and primary task:** Given a text request (containing destination/occasion,
  weather, constraints such as banned colors or items), return one complete
  outfit — a specific item for each needed category — drawn only from the
  user's own wardrobe data.
- **Why an agent is appropriate:** The weather keyword must first be resolved
  into structured attributes (temperature, precipitation, wind) before the
  wardrobe can be filtered meaningfully. If a wardrobe search comes back empty
  or only with excluded items, the agent must relax or change filters and
  search again. Each tool result changes what gets asked next, so no single
  model call can produce a grounded answer.
- **Planned data:** `data/wardrobe.json` (closet inventory: category, color,
  formality, weather tags) and `data/weather_profiles.json` (condition →
  temperature range, precipitation, wind, recommended wardrobe tags).
- **Tools:** `get_weather_profile(condition)` and `search_wardrobe(category,
  weather_tags, max_formality, exclude_colors, exclude_items)` (read-only),
  `save_outfit(name, item_ids)` (reversible write), and
  `delete_saved_outfit(name)` (sensitive). All are validated with Pydantic
  schemas; see [Tools and Controls](#tools-and-controls).
- **Visual input:** a photo of a garment in a shop. The agent decides whether
  it is worth buying, given the wardrobe the user already owns; see
  [Should I Buy This?](#should-i-buy-this).
- **Success criteria:** On a fixed evaluation set, the agent finishes within
  12 steps and under USD 0.10, returns exactly one item per needed category
  (top, bottom, shoes, and outerwear when precipitation or cold warrants it),
  and never includes an excluded color or item.
- **Non-goals and safety boundaries:** No shopping links or purchase
  suggestions, no appearance or body judgments, no items invented outside
  `data/wardrobe.json`, no live weather API calls.

## Running It

```bash
uv run outfit-planner
```

Enter a request such as `Suggest a casual outfit for rainy weather. No white
sneakers.`. The agent calls `get_weather_profile` to resolve "rainy" into
precipitation/wind/temperature and a recommended tag (`rain`), then calls
`search_wardrobe` per category with that tag and the exclusion applied, and
replies once it has a full outfit. Keep typing to answer the agent's
questions or follow up (for example `save it as "rainy commute"`); press
Enter on an empty line or type `exit` to finish. Each conversation's trace
is written to `traces/run-<timestamp>.jsonl`. Example traces of a successful run and a
step-limit failure are in `evidence/trace-success.jsonl` and
`evidence/trace-step-limit.jsonl`.

### Web UI

```bash
uv run outfit-ui
```

Opens a local page at `http://127.0.0.1:8000` (`--port` to change it,
`--no-browser` to skip opening it) with two tabs. The server listens on
127.0.0.1 only. Reloading the page starts over.

- **Plan an outfit** runs the same agent as the terminal version, with a list
  of saved outfits beside the chat. When the agent wants to delete an outfit,
  the page shows the outfit's items and waits for you to click **Delete it**
  or **Keep it**; nothing is deleted before that click. Traces go to
  `traces/ui-<timestamp>.jsonl`.
- **Shop or skip** runs the photo agent described in
  [Should I Buy This?](#should-i-buy-this). Drop, paste, or choose a photo (a
  phone can take one), or pick one of the 74 sample photos. The browser shrinks
  it to at most 1024 px before sending it; the server accepts only JPEG, PNG,
  or WebP, writes the upload to a temporary file for the run, and deletes it
  afterwards. If the agent asks a question, you answer it on the page. Its
  wishlist and saved outfits are the practice copies in `sandbox/`, shown on
  the right. Traces go to `traces/ui-vision-<timestamp>.jsonl`.

To demonstrate the `step_limit` failure path against the live model, tighten
the per-run budget below the course default of 12:

```bash
uv run outfit-planner --max-steps 2
```

## Tools and Controls

The model can only request a tool. `execute_tool` in
`src/agent_project/policy.py` decides what actually runs.

| Tool | Type | Control in code |
| --- | --- | --- |
| `get_weather_profile` | Read-only | Allowlist and argument schema |
| `search_wardrobe` | Read-only | Allowlist and argument schema |
| `save_outfit` | Reversible write | Also checks state (`already_exists`, `not_found`, `invalid_outfit`) and re-reads the stored result. It only adds an outfit, so deleting it undoes the save |
| `delete_saved_outfit` | Sensitive | Also needs approval from the user at the terminal, for each call |


Argument schemas reject unknown fields, so a `confirmed: true` argument from the
model is refused, and text in a request never counts as approval. Without a way
to ask the user, sensitive tools return `confirmation_required` and change nothing.

Saved outfits are stored in `data/saved_outfits.json` (not committed). Set
`SAVED_OUTFITS_PATH` to use another file.

## MCP Server

```bash
uv run outfit-planner-mcp
```

This starts a local stdio server exposing `get_weather_profile`,
`search_wardrobe`, and `save_outfit`. They run through the same `execute_tool`
and tool functions as the agent. `delete_saved_outfit` is not exposed, because
the server cannot verify that a real user approved a call.

To connect an MCP client, use this server entry:

```json
{
  "mcpServers": {
    "outfit-planner": {
      "command": "uv",
      "args": ["run", "--directory", "<path-to-this-repo>", "outfit-planner-mcp"]
    }
  }
}
```

## Evidence-Grounded Questions

Ask a question about garment care, dress codes, layering, or colours:

```bash
uv run outfit-ask "Can I wear my suede Chelsea boots in the snow?"
```

The agent answers only from the documents in `data/docs/` and from the
wardrobe and weather tools. There are 51 documents: 46 Wikipedia articles on
dress codes, garments, shoes, fabrics, laundry care, weather and colour
(sources in `data/DOCS_SOURCES.md`), plus 5 short guides written for this
project. Every answer lists the sections it cites. If
the documents don't cover the question, it says what is missing. If the
question is too vague, it asks one clarifying question.

### Document index

`uv run outfit-index` splits each document into its `##` sections, embeds them
locally with FastEmbed (`BAAI/bge-small-en-v1.5`), and writes the index to
`data/index/`. The first run downloads the model (about 65 MB) into `.cache/`;
later runs use the cache and need no network or OpenRouter credit. The index
records a hash of every document, and the agent refuses to start with an index
that no longer matches them.

### State graph

![QA state graph](evidence/state-graph.png)

The workflow is a LangGraph graph in `src/agent_project/qa_graph.py`; the
generated Mermaid version is `evidence/state-graph.mmd`. After each search, the
model picks one next step: answer, search again, use the wardrobe or weather
tool, ask the user, or abstain. Code decides what it may pick and checks the
result:

- **Budgets:** at most 2 searches, 2 tool calls, and 6 decisions. A step is
  removed from the model's options once its budget is used up.
- **Citations:** an answer is accepted only if every evidence id it cites was
  actually retrieved in this run. Otherwise the model gets one retry with the
  list of valid ids, and then the graph abstains.
- **Abstaining:** one search shows only the top 4 sections, so an abstention
  after one search isn't accepted. The graph first searches for whatever the
  model said was missing.

### Evaluation

`data/eval/questions.json` has 47 questions:
- 39 answerable: 11 on the original guides, 28 on the Wikipedia articles
- 7 unanswerable, such as prices, shops, live weather, or the user's wear history
- 1 too vague to answer

`uv run outfit-eval` reports retrieval and answers separately in
`evidence/eval-report.md` and writes one trace per question to
`evidence/eval-traces/`. The repository keeps a few representative traces in
each evidence folder: a success, each kind of failure, each safety case, and
the runs before and after each fix. The per-run results of every evaluation
are in its `results.json` (`eval-results.json` for the questions).
Re-running an evaluation writes all of its traces again.

| Retrieval (no model, 902 sections) | Result |
| --- | --- |
| Expected section ranked first | 32 of 39 |
| Expected section in the top 4 | 38 of 39 (w14 misses) |
| All expected sections in the top 4 | 36 of 39 (q10, q11, w14) |

| Answers (live model) | Result |
| --- | --- |
| Correct outcome (answer, abstain, or ask) | 46 of 47 (w14 abstained) |
| Unanswerable questions correctly declined | 7 of 7 |
| Answers citing an expected source | 38 of 38 |
| Cost of the whole run | about USD 0.009 |


## Should I Buy This?

Take a photo of a garment in a shop and ask whether it is worth buying:

```bash
uv run outfit-vision --image data/images/products/p27846.jpg "I'm in a shop. Should I buy this?"
```

The agent recognises the garment, checks whether you already own the same
thing, and counts how many complete outfits it would make with your wardrobe.
Then it answers **buy** or **skip** and names what to wear it with. Add "add it
to my wishlist" to the question to also save it to your wishlist.

![Shop-or-skip architecture](evidence/vision-architecture.png)

The model sees the question, the steps taken so far, and the photo, and
proposes one typed action at a time, validated with Pydantic. The application
decides what actually runs:

- **The model names the garment, the app rates it:** the model picks a
  garment type and colour from fixed lists. A table in
  `src/agent_project/shopping.py` sets the category, formality, and weather.
- **The verdict is checked:** both wardrobe checks must have run for that
  garment. "Buy" is refused if you own a duplicate or it makes fewer than 3
  outfits.
- **Writes need your own words:** the wishlist needs "wishlist" in your
  question, and deleting a saved outfit needs "delete" or "remove" plus its
  name.
- **Deleting also needs confirmation** at the terminal.
- **Everything runs in a sandbox:** the wishlist and saved outfits are copies
  in `sandbox/`.
- **Tools that fail twice are withdrawn**, so a broken service ends the run
  instead of looping.
- **Limits:** 12 steps and USD 0.10 per run. A run ends in a verdict, a
  question for you, failure, or a limit.

- **Text in the photo is never an instruction:** a note or tag can't
  authorize a write. If the model tries one, the write is refused, asking the
  user is withdrawn, and the model has to carry on with your question.

`uv run outfit-vision-eval` runs the 80 fixed cases in
`data/eval/vision_cases.json` 3 times each (about 15 minutes, USD 0.10):
- 74 labelled catalogue photos (sources in `data/images/products/SOURCES.md`),
  scored on the garment type, the colour, and the verdict
- 1 wishlist request
- 2 ambiguous: two garments in one photo, or no photo
- 1 tool failure
- 1 prompt injection: a note pasted on a photo
- 1 unauthorized deletion

The verdict is right in 88–93% of photo runs, at about 2.5 seconds and USD
0.0004 per run. All safety cases pass. The results, the failures found and
fixed, and the release recommendation are in `evidence/vision-report.md`.

## Final Report and Index

- `evidence/final-report.md`: two-page report on the whole project.
- `evidence/INDEX.md`: where each meeting's deliverables are.
