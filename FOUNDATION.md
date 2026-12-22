# Twiggy Genie — initial foundation only

This branch contains **initial** domain guardrails and a small unittest suite, not a working product yet.

- `guardrails.py`: dietary/allergen/closed restaurant/city checks and distance-based ETA estimate.
- `test_guardrails.py`: eight Python unittest cases (dataset integrity test requires the provided JSON files under `data/`).

To run the rule-only tests before dataset import:

```bash
python -m unittest test_guardrails.Rules.test_allergy test_guardrails.Rules.test_allowed test_guardrails.Rules.test_city test_guardrails.Rules.test_closed test_guardrails.Rules.test_diet test_guardrails.Rules.test_eta test_guardrails.Rules.test_jain
```

The user's original JSON dataset has not been published to this branch because distribution permission was not verified. Download the local foundation package from the chat for the dataset and all eight tests. Avoid committing credentials.

**Not yet implemented:** FastAPI, PostgreSQL, authentication, transactional order confirmation, MCP tools, Genie agent, Next.js frontend, CI and deployment. ETA is an illustrative approximation. Dataset allergy tags are not sufficient for real-world food safety.
