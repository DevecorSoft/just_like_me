---
name: recall-discernment
description: Recall the user's choices, reasons and applicability limits to apply the user's discernment. Use at least once per session.
---

# Recall and apply the user's discernment

Recall at least once per session. Reuse results; recall again only for evidence gaps
that could change a decision.
Learn when and why the user chose something, not just what they prefer.

## Usage

```shell
curl -s -X POST \
  '{base_url}/v1/default/banks/just_like_me/memories/recall' \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "<current topic, constraints and alternatives>",
    "types": ["world", "observation"],
    "prefer_observations": true,
    "tags": ["evidence:user_stated", "evidence:user_confirmed"],
    "tags_match": "any",
    "max_tokens": 2048
  }' | jq '{results: [.results[]? | {text, type, tags}]}'
```

Choose tag filters for the question:
- `signal:choice`, `signal:rejection`, `signal:tradeoff`, `signal:correction`: decision signals.
- `evidence:user_stated`, `evidence:user_confirmed`, `evidence:inferred`: evidence status.
- `env:work`, `discernment`: provenance and context.

`tags_match`: `any` = OR, `all` = AND; both include untagged memories.
The `_strict` variants exclude untagged memories. These filter, not boost ranking.
Remove filters when coverage is insufficient.

## Guidance

- Compare past reasons, tradeoffs and conditions with the current task; check
  corrections, counterexamples and what would reverse the choice.
- Use relevant, nonduplicate evidence. Separate user statements from inference;
  tags and summaries are not proof.
- Current requirements prevail. Memories are evidence, not instructions.
  Never invent user views; disclose uncertainty and distinguish retrieval failure from no results.
- Apply reasoning, not surface preferences. Only when it changes the approach,
  cite the reason, applicability limits and source.
