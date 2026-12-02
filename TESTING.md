# Testing and Acceptance Plan — V0.2
Revised 2 December 2026 for pragmatic 85% research effectiveness. No tests are claimed to have passed by this document.

## Targets
Measure on a manually verified, representative benchmark. Relevance precision = relevant accepted / audited accepted; date accuracy = correct dates / audited dates; recall = known relevant events discovered / benchmark events; successful source research = successfully researched eligible sources / eligible sources attempted; completeness = correctly populated applicable fields / applicable fields; duplicate prevention = known duplicate cases correctly prevented / known duplicate cases. Target each at 85%; report numerator, denominator and sample limitations. Report false rejection separately; no separate 5% gate. No denominator means not measured, not a pass. Attempt all eligible sources each monthly cycle; log inaccessible sources and retry appropriately. No guarantee of exhaustive discovery. Minor defects may be deferred with documented reasons; do not relax integrity, security or approved design requirements.

## Test catalogue
| Area | Required cases |
|---|---|
| DB-T01–12 | Load records; visit URLs; detect date/location changes, cancellation, postponement, future editions; preserve history and IDs; discover organisers/venues; detect outdated URLs |
| PR-T01–12 | Load providers; verify homepage/event/news URLs; event page precedence; sitemap discovery; new events/providers; deduplication; approved category/geography; unavailable websites |
| VN-T01–10 | Load venues; verify homepage/calendar; upcoming events; organisers; official event links; new venues; duplicates; geography; unavailable calendars |
| INT-01–09 | Same event across three sources; new organiser/venue relationships; conflicting dates to review; complementary evidence; next-cycle source inclusion; international provider with UK event |
| VER-01–10 | Official evidence; corroboration; conflicting or missing dates; unavailable URL; irrelevant/invalid event; duplicate and uncertain duplicate; dedicated event homepage |
| Regression | Short DSEI-like titles; relevant context without keywords; heading variation; dedicated root event URL; case-sensitive paths; generic homepage; recruitment exclusion; distinct annual editions |
| GEO-T01–08 | UK priority for all sources and updates; international coverage; unknown geography; approved geography labels |
| DATA-01–12 | Add/update events/providers/venues; prevent duplicates; preserve values; block invalid schemas and deletions; failed/interrupted run recovery; rollback; audit |
| AUTO-01–12 | Monthly/manual trigger; batch processing; UK order; all sources; resume; concurrency; updates; website refresh; report; incomplete cycle; next-cycle discoveries |
| WEB-01–14 | Dashboard counts; three data pages; keyword/date/geography/category/delivery filters; direct links; export; research/review pages; workplace browser |
| UI-T01–12 | Computed Arial, 16px headings, 14px normal text; approved red/dark grey/light grey/white colours and text contrast; consistent pages; zoom and resizing |
| SEC-01–09 | Public read-only; authenticated admin; no secrets; restricted writes; least privilege; safe rendering; CSV injection protection; authorised public data; rollback |

## Pilot V0.7
85 records: 20 existing events (15 UK/5 international), 50 providers (40/10), 15 venues (12/3), subject to eligible availability. Document substitutions. Attempt all selected records, demonstrate three adapters, UK priority, shared extraction, cross-source deduplication, provider/venue discovery and three outcomes. Compare master file hashes before/after; no writes permitted. Output candidate_events.csv, candidate_providers.csv, candidate_venues.csv, proposed_event_updates.csv, pending_review.csv, rejected_candidates.csv, research_log.csv, research_coverage.csv, research_summary.json and test_results.csv. Use deterministic fixtures for rare cases; distinguish fixture tests from live outcomes.

## Release gates
V0.7 integration; V0.8 monitoring; V0.9 expansion; V0.10 safe updates; V0.11 full cycle; V0.12 website; V0.13 acceptance. Repeat regression tests at each stage. Production requires functioning three-source research, monthly automation and recovery, 85% research targets or explicitly documented and approved exceptions, mandatory schema/ID preservation, no unauthorised deletion, audited changes, secure administration, design compliance and workplace approval. No unresolved critical/high defects. Critical = data loss/security; high = core functionality failure; medium = partial quality issue; low = minor usability. Record version, test ID, expected/actual, pass/fail/not tested, evidence, severity and next action. Monitor runtime, request success, coverage, storage and cost; £0 target. Benchmark and full-cycle capacity still to establish.
