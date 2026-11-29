Source for https://ayansiv.github.io/

## Adding work

Research and Hijinks each list their entries in an `index.html` file.

- **Research** — Add papers, policy writing, and empirical projects to `research/index.html`. Link to the publication, demo, data, or repository. For a full-text cross-post, copy the Research page to `research/your-piece/index.html`, update its heading, title, and description, set the Research link’s `aria-current` to `location`, and replace the contents of `<main>` with the piece and a link to its original publication. Add the new page to the Research index.
- **Hijinks** — Add creative work to `hijinks/index.html` with a linked title and an optional description.

For the first entry on an empty page, replace the empty-state paragraph with a `<ul class="entries">` and put the linked title and description inside an `<li>`.
