# The TBC² agent

The agent lives in the API, because it reads the same patient data and saves the same
pending Actions: [`services/api/app/agent/graph.py`](../services/api/app/agent/graph.py).

It is a LangGraph graph of five steps: gather → triage → draft → guard → save. It only
drafts. Every suggestion is saved as `pending`, and only a person can approve or reject it
(`POST /actions/{id}/approve|reject`). Run it from the ASHA portal ("Ask TBC² for New
Suggestions") or with `POST /actions/draft?district=Chamarajanagar`.

Its checks (the "evals") are the tests in
[`services/api/tests/test_agent.py`](../services/api/tests/test_agent.py): every draft is
pending with a reason, no patient gets a second draft while one is waiting, the agent never
approves anything, and the guard drops duplicates and messages that diagnose or stop treatment.

Today the step and its wording come from fixed rules, so the agent needs no outside
service or API key. A language model could later rewrite only the message text (for
example into Kannada); the guard step would still check every word.
