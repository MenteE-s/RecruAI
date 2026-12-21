# AI transparency and human oversight

What the product uses AI for, what it deliberately does not, and where a human
decides. Written for candidates, hiring teams and auditors; it is a statement
of the current system, not a claim of certification.

## 1. Where AI is used

| Surface | What the model does | What code decides |
|---|---|---|
| Interview analysis | Summarises a conversation and proposes a rubric JSON | Scores are parsed and bounded; the analysis is advisory |
| Practice reviewer (mock interviews) | Scores dimensions and proposes strengths/improvements | Every quote must appear verbatim in the transcript or the claim is dropped; scores are clamped; the pass mark is code |
| Guided project review | Per-criterion verdicts with evidence quotes | Verdicts without a verified quote are demoted to not met; the score is arithmetic over verdicts |
| Mentorship plans | Picks target skills and proposes learning steps | Steps are filtered against the real gap, every number is clamped, budget enforcement is code |
| Interviewer chat | Converses as the interviewer | Prompt is server-side; candidate text is delimited as untrusted data |
| Matching / recommendations | Embeddings for jobs, profiles and agents | Similarity, filters and ranking are code |
| CV score | **No model.** Deterministic text analysis | The whole score (sections, skills, evidence, contact, readability) |

The CV score is listed on purpose: a number a candidate may act on should not
be model-generated when it can be computed and explained.

## 2. Human oversight

- AI output is **advisory input to a human decision**. Hiring, rejection and
  offers are made by people through the pipeline; there is no automatic
  adverse decision on a candidate.
- Scores are shown with their evidence (component reasons, quoted transcript
  lines) so a reviewer can disagree with them.
- Automated checks that do refuse something (invalid stage move, unverifiable
  quote, budget stop) refuse *actions*, not people, and state why.
- A candidate who believes an automated output is wrong can contact support
  (`/contact`); the account and application records are available to staff for
  review, and nothing about an AI score is final.

## 3. Known limitations and bias

- LLM output can be wrong, incomplete or biased along the same lines as its
  training data. The product treats it as untrusted: quotes are verified,
  numbers are clamped, and structured output is validated before use.
- Rubric scores are comparable only within the same rubric and prompt
  version; the prompt registry records the version with every eval run.
- The system does not measure demographic fairness today - the product does not
  collect protected attributes, and a fairness claim without data would be
  hollow. What exists instead: stated rubrics, code-owned scores, evidence
  requirements, and human decisions.
- A review of adverse outcomes should sample rejected applications, compare
  reviewer notes with the AI suggestions, and record disagreements. That is an
  organisational process; the audit trail (stage history, decisions, prompts)
  is what this codebase provides for it.

## 4. Data, retention and transparency to candidates

- Video interviews show a recording notice and require consent before joining.
- Raw transcripts and recordings expire after one year (configurable); scores,
  feedback and hiring decisions are kept as the record of the decision.
- Deleting an account purges transcripts, recordings and derived rows.
- Only task-relevant fields are sent to providers: CV/profile text is
  PII-redacted (emails, phone numbers, URLs) and untrusted text is delimited
  with instructions to ignore embedded commands.
- Every prompt is versioned in `backend/utils/prompt_registry.py`.

## 5. EU AI Act note

Hiring is a high-risk use under the Act's Annex III. This document covers the
parts that live in the product: transparency (what is AI, what is not),
human oversight, data governance and retention, logging/audit trail, and
accuracy measures (deterministic scores, verified quotes, eval corpora). What
it cannot cover, and what an organisation deploying it still owns:
conformity assessment, registration, the quality-management system, and
post-market monitoring.
