# Offline manuscript reader

The [configuration](../manuscript/config.yaml) lists tracked public sections
under `docs/manuscript/resolved/`. The repository-standard audit reads those
files directly. Edit the corresponding [authored templates](../manuscript/)
one directory above them and keep the numeric tokens in place.

## Validate a checkout

Use Python 3.12 or later with PyYAML. Run from the repository root.

```bash
python scripts/standard_manuscript.py --root . --validate-only
```

Validation reads the listed files without substituting tokens into them. It
checks the order and compares each file byte for byte with a fresh public
build in memory. Missing files, raw placeholders, changed pages and missing
or altered figures fail the check. Validation never repairs files.

The public build uses the historical [verification metrics](../verification_metrics.json)
bound by [the development record](../development_surface.json), the noise
ledger under `output/figures/` and the [published reader](../PUBLISHED_READER.md).
It checks the retained reader, its approved values and four historical panels
against their published-reader checksums. It also verifies the noise ledger,
cover and all linked figures against [the figure manifest](../figure_manifest.json).
It needs no recordings, participant reports, camera, network or Pandoc.

## Regenerate the tracked pages

After editing templates, review the generated changes alongside their sources.
Never edit a resolved page or substitute new results into the historical ledgers.

```bash
python scripts/standard_manuscript.py --root . --write-resolved
python scripts/standard_manuscript.py --root . --validate-only
```

For a preview, add `--output-dir NEW_DIRECTORY` to `--write-resolved`. This
stages the same page bytes in a new directory. The image links still target
the final location under `docs/manuscript/resolved/`. A regular checkout
includes the generated pages so the external audit needs no preparation.

## Render and check the combined reader

```bash
python scripts/standard_manuscript.py --root . --formats md,html
python scripts/standard_manuscript.py --root . --check
```

The default destination is `output/manuscript/`. To use a different directory,
pass the same `--output-dir PATH` to both commands. The renderer adjusts figure
links for that directory and writes `_combined_manuscript.md`, `manuscript.html`
and `render_manifest.json`. The check requires the full SHA-256 inventory of
inputs and promised outputs. It compares the documents with a fresh build
without rewriting them.

## Template builds

Use separate clean output trees for the [synthetic review](../SYNTHETIC_REVIEW.md)
and the [published reader](../PUBLISHED_READER.md). Both run
`scripts/z_generate_manuscript_variables.py` on the authored templates.
The default mode withholds historical values and replaces four panels with
notices. Passing `--published-reader` uses the pinned public edition. Each
mode prepares individual pages and a matching config in `output/manuscript/`.
Template discovers individual Markdown files there, so direct the combined
standard reader elsewhere with `--output-dir` when using the same checkout.
