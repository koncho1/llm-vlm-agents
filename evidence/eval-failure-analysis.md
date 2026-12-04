# Failure Analysis: Two-Part Questions (q10, q11)

The question-answering evaluation (`evidence/eval-report.md`) got every
outcome right: 15 of 15. Retrieval, measured on its own, did not. In 2 of 11
answerable questions, a section the answer needs is missing from the top 4
results. This file analyses that failure.

## What failed

Both questions ask two unrelated things at once:

| Question | Needs | Found in top 4 | Missing section's rank |
| --- | --- | --- | --- |
| q10 "How should I dry my running shoes after cleaning them and what do I wear on a hot day?" | `shoe-care#4`, `layering-and-weather#5` | `shoe-care#4` (rank 1, 0.770) | `layering-and-weather#5`: rank 6, score 0.705 |
| q11 "How do I wash my denim jeans, and should I wear white to a wedding?" | `fabric-care#4`, `dress-codes#5` | `fabric-care#4` (rank 1, 0.800) | `dress-codes#5`: rank 10, score 0.608 |

## Cause

The whole question is embedded as a single vector. The specific nouns in the
first half ("running shoes", "denim jeans") dominate it. Sections about care
and shoes fill the top 4, and the second topic falls out. Each half finds its
section easily when it is searched on its own:

| Query | Section | Rank | Score |
| --- | --- | --- | --- |
| "what do I wear on a hot day?" | `layering-and-weather#5` | 1 | 0.812 |
| "should I wear white to a wedding?" | `dress-codes#5` | 1 | 0.751 |

So the documents and the embedding model are fine. The weak point is using
one query for a question with two parts. Raising the top-k would not be
enough: k = 6 would catch q10, but q11's section sits at rank 10.

## How the agent coped (5-document traces in `evidence/eval-traces-5docs/`)

- **q11 recovered because of a graph control.** After the first search, the
  model tried to abstain, saying wedding etiquette was missing. The graph
  does not accept an abstention after a single search. Instead it searched for
  what the model said was missing. That second search ranked `dress-codes#5`
  first, and the answer cites both expected sections. This is the "first
  retrieval is insufficient, search again" path the assignment asks for.
- **q10 got a correct answer by another route.** The model answered the "hot
  day" half from the weather and wardrobe tools (`tool:get_weather_profile#1`,
  `tool:search_wardrobe#2`) instead of the layering document. The answer is
  reasonable and its citations verify, but `layering-and-weather#5` was never
  seen.

## Lesson

The answer metrics (15/15 outcomes, 11/11 cite an expected source) hide this
failure. Only the separate retrieval metric shows it: all expected sections
in the top 4 for 9 of 11. That is why retrieval and answers are reported
separately.

**Possible fix (not implemented):** split a question that has several parts
into sub-queries, search each one, and merge the results. The split queries
above put both missing sections at rank 1. Deciding when to split would need
one extra model call, or a simple rule on "and" plus a second question.

## Update: 51 documents (46 Wikipedia articles added)

The tables above were measured on the 5 original documents. After 46
Wikipedia articles were added, the index went from 27 to 902 sections, and
the same failure got worse:

| Question | Missing section's rank, 5 documents | 51 documents |
| --- | --- | --- |
| q10 (running shoes + hot day) | 6 | 6 |
| q11 (jeans + wedding) | 10 | 39 |

q11 is still answered correctly, because the second search for the missing
part finds `dress-codes#5`. The more documents there are, the more the agent
depends on that second search.

A new question shows the limit of that control. Retrieval misses **w14**,
"Why are blue jeans white on the inside?": the *Jeans* article outranks the
*Denim* section that explains it (rank 10). The model abstained, the graph
searched again, and the second query was the model's own sentence, "The
provided documents do not explain why the inside of blue jeans is white." That
sentence found the same *Jeans* sections, so the agent abstained. The outcome
is safe, since it did not guess, but the re-query is weak. A better control
would build the second query from the question's key terms, not from the
model's explanation of what is missing.

The full results are in `evidence/eval-report.md` (47 questions, 51
documents). The 5-document results are kept in `evidence/eval-report-5docs.md`
and `evidence/eval-traces-5docs/`.
