# Contributing to Škoda Charging Profiles

Thank you for your interest in contributing to Škoda Charging Profiles!

## Development setup

1. Clone the repository:
   ```bash
   git clone https://github.com/JuhlTurner/ha-skoda-charging-profiles.git
   cd ha-skoda-charging-profiles
   ```

2. Set up the development environment:
   ```bash
   uv venv --python 3.14
   uv pip install --python .venv/bin/python -e '.[test]'
   ```

3. Run the tests:
   ```bash
   .venv/bin/python -m pytest
   ```

4. Run the linter:
   ```bash
   .venv/bin/ruff check custom_components tests
   .venv/bin/ruff format --check custom_components tests
   ```

## Making changes

1. Create a new branch for your change:
   ```bash
   git checkout -b my-feature
   ```

2. Make your changes and ensure tests pass.

3. Commit your changes with a clear commit message.

4. Push your branch and open a pull request.

## Pull request guidelines

- Fill in the pull request template completely.
- Ensure all CI checks pass (tests, ruff, hassfest, HACS validation).
- Keep changes focused — one feature or fix per pull request.
- Update the README if you add or change user-facing functionality.

## Reporting issues

- Use the [issue tracker](https://github.com/JuhlTurner/ha-skoda-charging-profiles/issues) for bug reports and feature requests.
- Include your Home Assistant version, integration version, and relevant log entries.
- Never include your API key or VIN in bug reports.
