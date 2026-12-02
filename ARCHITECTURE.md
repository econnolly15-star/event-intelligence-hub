# Technical Architecture — V1.0
Approved 2 December 2026. Baseline engine V0.6; target application V1.0.

## Components and repository
Keep existing root CSVs and index.html during migration. Existing names: Database_with_Keywords.csv, Search By Tool.csv, Search By Venue.csv, Provider Cat List.csv, Event Cat List.csv, Delivery Cat List.csv. Geography List filename/schema to confirm. research.py is the entry point; engine/ contains orchestrator, event_research, provider_research, venue_research, discovery, extraction, verification, classification, database_manager and reporting Python modules. config/ holds research_config.json and relevance_rules.json; assets/ holds styles.css and app.js; tests/ holds automated tests; docs/ holds specifications; research_state/ holds durable coverage, review, status, audit and summary data. .github/workflows/research.yml and proposed publish.yml coordinate research and publication. Python 3.12, requests, BeautifulSoup and python-dateutil are the pilot stack.

## Processing
Load and validate schemas and classification lists. Queue UK existing events, UK providers, UK venues, international events/providers/venues, then unknown geography. UK events discovered from international sources receive priority. Configurable batches of 50; persist cycle ID, source identity, completion status and retry state so interrupted runs resume. Use bounded requests, timeouts, caching, rate limits, safe HTTP(S) URL validation (including redirect targets), and respect access restrictions. Do not lowercase case-sensitive URL paths. Do not bypass authentication or anti-bot controls.

Event adapter revisits event URLs and finds changes, editions and relationships. Provider adapter verifies home/event/news URLs and researches event pages first, then newsroom/homepage/sitemap as appropriate. Venue adapter researches calendars and official event links. Shared extraction uses JSON-LD, metadata, headings, date elements, links and contextual text; cross-check structured and visible information. Shared verification assesses identity, relevance, dates, direct URL and duplicates separately. Store source URL, retrieval date, extracted evidence and decision reason. Accept verified dedicated event domains; avoid exact-heading-only and keyword-only rejection. Uncertainty enters review. Discover provider and venue candidates, verify identity and geography, and enqueue verified additions next cycle.

## Data safety
Research writes staging outputs only. Consolidate proposed changes against current master revision; validate schemas, IDs, classifications, dates, duplicate risk and no unexpected deletions. Preserve verified values when replacements are missing; conflicting values enter review. Store event cancellation/postponement separately keyed by Event ID initially. Generate all three updated CSVs and audit history; publish in one controlled commit after validation. Serialize writers and check base revision to prevent overwriting concurrent edits. Failed validation blocks publication. Roll back by reverting the relevant Git commit. No automatic deletion.

## Automation
Monthly cron `0 3 1 * *` (UTC), plus workflow_dispatch. Use a shared concurrency group with cancel-in-progress false; ensure durable checkpoints and continuation across jobs/runs. Schedule may be delayed; report incomplete cycles and resume. Research jobs read-only; publishing job receives narrowly scoped write permission. Verify actual Pages deployment mechanism; commits made by workflow tokens may need explicit Pages deployment rather than relying on another trigger. Do not enable production writes or schedule before acceptance. Retain essential state across runs; detailed logs may be artifacts. Avoid publishing sensitive or unnecessary raw evidence.

## Website
Static HTML/CSS/JS reads published CSVs and monthly summary. Apply FRD palette and typography through shared CSS. Safely render external strings as text, validate links and protect spreadsheet exports against formula injection. Public browsing only; authenticated GitHub handles manual research, review, settings and rollback. No embedded tokens.

## Roadmap
V0.7: read-only three-source pilot (20 events, 50 providers, 15 venues); shared extraction and initial three-outcome verification. V0.8: event monitoring. V0.9: source expansion. V0.10: staged updates and audit. V0.11: full monthly coverage and recovery. V0.12: website redesign. V0.13: acceptance. V1.0: production. Preserve V0.6 and existing site during migration.

## Open implementation checks
Confirm live repository schemas, Geography List, hosting terms and capacity, workplace authorisation, status sidecar and publishing mechanism. No full monthly run has been demonstrated. Proposed module names and state formats may evolve without changing approved requirements.
