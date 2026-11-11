# Git workflow

- **Never commit to `master` directly.** Commit to a new, descriptively named branch and push it;
  the user reviews and merges on GitHub. Commit or push only when the user asks.
- Push with `git -c http.sslBackend=schannel push -u origin <branch>` (the default SSL backend fails here).
- Keep pure renames/moves in their own commit, separate from content changes, so GitHub diffs stay reviewable.
- Never commit PDFs, page images, OCR caches, built `.epub` files, `epubcheck-*/`, or `.venv/`.
  Commit only text: the EPUB source, configs, OCR text output, review decisions, word lists, and code.
- **Do not modify, move, or delete anything in `C:\Projects\fb2-books`.** It is the user's original
  repository and keeps its own copy of this work. This repo was split from it with history (2026-11-11).
