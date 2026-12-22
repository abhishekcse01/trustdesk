# ADR 0005: Review page as static HTML and plain JavaScript served by FastAPI

Date: 2026-12-19 · Status: accepted

## Context

Task 4E needs a browser page where a reviewer uploads a questionnaire, runs it, reads each draft
with its citations, sources, verifier scores and guard flags, approves, edits or rejects it, and
downloads the export. The FastAPI service (4D) already has every endpoint the page needs.

The roadmap listed two options: (a) one static HTML page with plain JavaScript, served by FastAPI;
(b) Streamlit. Streamlit needs pandas, which Smart App Control used to block (ADR 0003). Smart App
Control is now off (ADR 0002 update, 2026-12-19), but it may be turned back on.

Everything the page shows is untrusted: drafts come from a model that reads crawled web text
(prompt injection is possible), and question text comes from a customer's spreadsheet.

## Decision

Option (a). Three files in `src/trustdesk/api/static/`: `review.html`, `review.js`,
`review.css`. FastAPI serves the page at `/` and `/review` and the two assets at
`/static/review.js` and `/static/review.css`. No new packages and no build step.

Safety rules:

- All untrusted text goes onto the page with `textContent`, never `innerHTML` or similar, so
  HTML in a draft or a question is shown as characters and never runs.
- Only `http:` and `https:` URLs become links (checked with `new URL()`); anything else, such as
  `javascript:`, is shown as plain text. Links open with `rel="noopener noreferrer"`.
- The page and its files are sent with a Content-Security-Policy that allows scripts, styles and
  requests only from this server and no inline script (`script-src 'self'`), plus
  `X-Content-Type-Options: nosniff` and `frame-ancestors 'none'`. Even if a bug let HTML in,
  the browser would refuse to run inline script from it.
- The static route serves only the two named files from a fixed list, so no path from the URL
  reaches the file system.

## Consequences

- Nothing new to install; works whether Smart App Control is on or off; one process to run.
- Plain JavaScript is more code than Streamlit for the same page (~250 lines), and there is no
  component framework. Fine for one page; revisit if the UI grows (phase 5 roles, phase 6 gap
  report).
- Tests check the routes, the headers and that `review.js` uses no HTML-inserting APIs. They do
  not run the JavaScript. The page was checked by hand in a browser against fake dependencies
  (`scripts/review_demo.py`).
- `/run` still answers every question inside one request, so with the real model the page waits
  about 25 s per question. A background job with polling is a later improvement.
- There is no login yet: anyone who can reach the server can review. Keep it on 127.0.0.1 until
  roles (G5) land in phase 5.
