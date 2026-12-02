# Event Intelligence Hub — Functional Requirements
Version 0.2 | Approved baseline, 2 December 2026

## Purpose
Provide a self-maintaining, browser-based event intelligence system with no personal AI dependency, local software installation, Microsoft or Google service dependency. Target £0 additional operating cost. Use GitHub Pages, GitHub Actions, Python and CSV. Public hosting requires workplace authorisation and compliance with source and hosting terms.

## Research requirements
- DB-01–12: revisit existing event URLs; verify links, dates, locations and descriptions; detect cancellations, postponements and future editions; discover organisers and venues; preserve history; replace URLs only with verified alternatives; audit changes.
- PR-01–14: research all eligible providers; prioritise dedicated event pages over newsrooms; use homepages and sitemaps for discovery; verify homepage, event and newsroom URLs; discover and deduplicate providers; flag broken links; classify using approved provider and geography lists; add and update verified records.
- VN-01–12: research venue websites and calendars; discover events, organisers, official event URLs and new venues; verify homepage and calendar URLs; deduplicate and classify geography; add and update verified venues.
- All three sources are inputs and maintained outputs. Consolidate cross-source evidence; distinguish organisers from venues and recurring editions from updates. No manually assigned provider priorities.
- UK events take precedence in discovery, verification and updates regardless of organiser nationality. Research UK sources first, then international and unknown geography. Attempt all eligible sources each monthly cycle. Newly verified sources enter the following cycle.
- Monthly research, verification, database updates, reporting and website refresh; start first day at 03:00 UTC. Retain authenticated manual trigger.

## Data contract
Retain existing CSV schemas wherever practical. Master fields: Event ID; Title/Name; Delivered by/ Main Sponsor; Start Date; End Date; Event Description; Event Category; Delivery Type; Country; City; Event URL; Date Added; Suggested Keywords. IDs permanent and unique; preserve Date Added on updates. Maximum six keywords separated by semicolons. Use existing Provider Cat List, Event Cat List, Delivery Cat List and Geography List as authoritative classifications. Never invent missing values. Online events need no invented physical location.

## Relevance and verification
Initial themes: defence, security, aerospace, space, cyber, AI, quantum, engineering, advanced manufacturing, robotics/autonomy, maritime, geopolitics, emerging technology, science/innovation, intelligence, government/policy. These are research themes, not replacement categories. Assess title, description and context, not just keywords. Prefer official event, organiser and venue evidence; sponsor, association, news and directories provide supporting evidence. A dedicated event homepage can qualify. Minimum automatic addition: specific title, supported start date, event-specific URL, relevance evidence and duplicate check. Outcomes: verified, needs review, rejected. Retain uncertain findings and rejection reasons. Compare title, dates, URL, edition, organiser and location; never merge uncertain matches. Preserve history and prohibit automatic deletion. Stage and audit all changes; retain old values on incomplete evidence.

## Website
Dashboard, Database, Search By Tool, Search By Venue, Research, Review and configuration access via authenticated GitHub. Search, sort, filter by dates/geography/category/delivery, export CSV, direct event links, research statistics and review queue. Public site read-only; no credentials embedded. Arial throughout; headings 16px, normal text 14px. Red #E4002B with white text for headings/highlights/primary actions; dark grey #37424A with white text for sections/navigation/table headers; light grey #D2CCC4 for highlighted panels with dark grey text; white #FFFFFF main background with dark grey text. Consistent across pages.

## Reporting and acceptance
Record engine version, start/end, coverage by source, requests/failures, discoveries, updates, duplicates, review/rejection counts and reasons. Consolidated monthly report. Research effectiveness targets revised to 85% in TESTING.md; integrity, security and design safeguards remain mandatory. No guarantee of exhaustive internet discovery or universal website access.
