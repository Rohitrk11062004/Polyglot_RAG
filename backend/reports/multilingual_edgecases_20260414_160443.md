# Multilingual Edge-Case Report

- Total: 9
- Passed: 9
- Failed: 0

## Metrics Summary

- Routing accuracy: 100.00%
- Override correctness: 100.00%
- Transliteration detection (hi): 100.00%
- Transliteration detection (te): 100.00%
- Reliability pass rate: n/a (lang-only mode)
- Citation pass rate: n/a (lang-only mode)
- Latency (ms): p50=0.0, p95=0.0, max=0.0

### Per-language accuracy

| Language | Accuracy |
|---|---:|
| en | 100.00% |
| hi | 100.00% |
| te | 100.00% |

| Case | target_lang sent | expected | observed | status | pass |
|---|---|---|---|---:|---:|
| auto_detect_explicit_hindi | auto | hi | hi | 200 | yes |
| auto_detect_explicit_telugu | auto | te | te | 200 | yes |
| dropdown_override_to_telugu | te | te | te | 200 | yes |
| dropdown_override_to_english | en | en | en | 200 | yes |
| auto_detect_transliterated_hindi | auto | hi | hi | 200 | yes |
| auto_detect_transliterated_telugu | auto | te | te | 200 | yes |
| dropdown_override_to_hindi | hi | hi | hi | 200 | yes |
| explicit_english_prompt_auto | auto | en | en | 200 | yes |
| default_to_english_when_unclear | auto | en | en | 200 | yes |

## Failures
- None