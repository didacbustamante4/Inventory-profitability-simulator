# Group 04 presentation

Interactive web deck for the Inventory & Profitability Simulator.

## Run locally

Use Node.js 22. From the `presentation` directory, run `npm ci` and `npm run dev -- --port 5186`, then open http://127.0.0.1:5186/.

Run `npm run build` to build the deck or `npm run preview -- --port 5186` to preview the build.

Use Right Arrow or Space to advance, Left Arrow to go back, Home or End to jump to the first or last slide, F for fullscreen, and P for ambient motion.

## Edit

- `src/deckContent.ts` contains the presentation copy, project excerpts and results.
- `src/layout.ts` controls scene placement.
- To capture slides, run `npx playwright install chromium` and then `node scripts/capture.mjs` while the deck is running on port 5186. Captures are written to `screenshots/revision/`.
