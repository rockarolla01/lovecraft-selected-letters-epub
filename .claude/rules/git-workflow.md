# Git workflow

- **Never commit to `master` directly.** Commit to a new, descriptively named branch and push it;
  the user reviews and merges on GitHub. Commit or push only when the user asks.
- The user **squash-merges** PRs on GitHub. Always start a new branch from a freshly fetched
  `origin/master`, and don't stack a branch on another unmerged branch: after the squash merge the
  stacked PR conflicts, and its commits have to be cherry-picked onto a new branch.
- Push with `git -c http.sslBackend=schannel push -u origin <branch>` (the default SSL backend fails here).
  The `gh` CLI is not installed: give the user the `.../pull/new/<branch>` link to open the PR.
- Keep pure renames/moves in their own commit, separate from content changes, so GitHub diffs stay reviewable.
- Never commit PDFs, page images, OCR caches, built `.epub` files, `epubcheck-*/`, or `.venv/`.
  Commit only text: the EPUB source, configs, OCR text output, review decisions, word lists, and code.
