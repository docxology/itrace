# Retained manuscript render

The four `_build.*` files preserve the earlier standalone manuscript in
Markdown, LaTeX, plain text, and PDF. Use the [publication record](../manuscript-2026-10-16.md)
and its [verification receipt](../manuscript-2026-10-16-verification.json) to
identify the released revision, source commit, and deposited PDF checksum.

- To render the canonical sources with the published reader inputs, follow the
  [offline published-reader recipe](../../PUBLISHED_READER.md). It uses the
  checksum-pinned `_build.md` and the published figures listed in that guide.
- To review the synthetic analysis and manuscript, follow the
  [synthetic review recipe](../../SYNTHETIC_REVIEW.md). Its PDF, HTML, and
  validation reports are written under `output/` in the review checkout.
- For the native standalone renderer, follow the
  [development guide](../../DEVELOPMENT.md#manuscript-and-evidence).
  Its default destination is `output/manuscript-preview/`.
