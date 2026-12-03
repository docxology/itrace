# iTrace developer documentation

Start with the [developer index](README.md) and the [documentation guide](../AGENTS.md).
Check package names, extras, and runtime support against [the manifest](../../pyproject.toml),
[the checkout's Python pin](../../.python-version), and [the lockfile](../../uv.lock).
Use the [development guide](../DEVELOPMENT.md) for the current verification commands.

- Keep synthetic analysis examples runnable with the core package. Use seeded
  inputs from [`synthetic.py`](../../src/itrace/synthetic.py) and the existing
  [headless tests](../../tests/AGENTS.md) when checking numerical behavior.
- Check CSV examples against the [I/O implementation](../../src/itrace/io.py).
  Carry the vertical-axis and pupil-unit conventions through examples about
  replay and analysis.
- Describe optional capture and serving requirements only where the workflow needs
  them. Keep private stimuli, records, and participant information outside public
  examples and render inputs. Follow the [synthetic review recipe](../SYNTHETIC_REVIEW.md)
  for camera-free manuscript checks.
