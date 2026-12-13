# Video script — qa-agent (60-90 s, screen recording)

Record the terminal. Run the three commands, read or
paraphrase each line. Keep full output visible.

## 0-10 s — Hook

"Your API has 60 endpoints. Who checks them every day?
This agent does — in three levels with gates."

## 10-30 s — L1 and L2

"L1 reads the OpenAPI contract: statuses, schemas, auth,
latency. Clean. L2 logs in, chains create-read-delete
journeys derived from the spec itself. Green."

## 30-55 s — L3

"L3 crawls the pages, screenshots each one, and a vision
judge audits against WCAG and Nielsen. Five cited notes:
footer contrast, logo without accessible name, small
checkbox. No blockers."

## 55-75 s — Close

"One command per level, exit code as CI gate, evidence
in JSON. The checklist lives in data, so updating the
standard never touches code."
