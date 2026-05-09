# Multilingual Edge-Case Report

- Total: 9
- Passed: 5
- Failed: 4

## Metrics Summary

- Routing accuracy: 55.56%
- Override correctness: 100.00%
- Transliteration detection (hi): 0.00%
- Transliteration detection (te): 100.00%
- Reliability pass rate: 100.00%
- Citation pass rate: 20.00%
- Latency (ms): p50=8859.2, p95=11107.5, max=11966.3

### Per-language accuracy

| Language | Accuracy |
|---|---:|
| en | 66.67% |
| hi | 33.33% |
| te | 66.67% |

| Case | target_lang sent | expected | observed | status | pass |
|---|---|---|---|---:|---:|
| auto_detect_explicit_hindi | auto | hi | hi | 200 | yes |
| auto_detect_explicit_telugu | auto | te | te | 200 | yes |
| dropdown_override_to_telugu | te | te | te | 500 | no |
| dropdown_override_to_english | en | en | en | 200 | yes |
| auto_detect_transliterated_hindi | auto | hi | en | 500 | no |
| auto_detect_transliterated_telugu | auto | te | te | 200 | yes |
| dropdown_override_to_hindi | hi | hi | hi | 500 | no |
| explicit_english_prompt_auto | auto | en | en | 200 | yes |
| default_to_english_when_unclear | auto | en | en | 500 | no |

## Failures
- **dropdown_override_to_telugu**: Query processing failed
  - query: `Explain reliability engine in English.`
  - note: UI dropdown target language should override prompt wording.
- **auto_detect_transliterated_hindi**: Query processing failed
  - query: `Mujhe bridge ke baare mein short explanation do.`
  - note: Transliterated Hindi should map to hi via token heuristics.
- **dropdown_override_to_hindi**: Query processing failed
  - query: `Explain bridge types in English.`
  - note: Dropdown target Hindi should override English phrasing in prompt.
- **default_to_english_when_unclear**: Query processing failed
  - query: `Bridge?`
  - note: Very short/ambiguous input should default to English.