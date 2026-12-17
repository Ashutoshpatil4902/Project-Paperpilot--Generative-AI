# frontend/

Web interface (Part 2, owner: Ashutosh). Plain HTML, CSS and JavaScript served by the
FastAPI backend at `/`, so there is no separate build step.

| File | Purpose |
|---|---|
| `index.html` | Page layout: paper selector, chat panel, evidence panel, section navigator |
| `app.js` | Calls the API, renders answers, evidence and errors |
| `styles.css` | Styles, including dark mode and a single-column layout on narrow screens |

## Areas

- **Paper selector** with the paper's abstract; a new session starts when the paper changes.
- **Chat panel:** each answer shows a status badge, **Supported**, **Inferred** or **Not in paper**.
- **Evidence panel:** each quote with its section, paragraph and sentence ids. Clicking a quote
  opens the section text with the cited sentences highlighted.
- **Section navigator:** lists every section; clicking one shows its text. Sections are found by
  position, so repeated headings get a number ("Introduction (2)") and a section without a
  heading shows as "Untitled section N".
- **Clarification:** when the paper does not answer, suggested questions appear as buttons.
- **Errors:** the server's plain message is shown; a **Retry** button appears only for retryable
  errors. A failed request never shows a partial answer.

All text from the server is inserted with `textContent`, never `innerHTML`, so paper text cannot
inject HTML into the page.
