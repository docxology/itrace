# Maintain the retained iTrace render

Use the [reader index](README.md) and the [release notes](../README.md) to route
readers to the historical publication and the current build instructions.
The four `_build.*` files are archival artifacts. Preserve their bytes and
check their tracked blob IDs when reviewing a navigation edit.

The [published-reader input loader](../../../src/itrace/published_reader.py)
checks `_build.md` and the figures against anchored checksums. Use the
[publication receipt](../manuscript-2026-10-16-verification.json) for the
published revision's source and PDF identity.

Run current builds in an isolated checkout with the
[synthetic review recipe](../../SYNTHETIC_REVIEW.md). Its Stage 04 validation
and rendered provenance belong under `output/reports/`. Keep review outputs
with the checkout that produced them.
