# Contributing to Claude Desktop RTL

First off, thank you for considering contributing to Claude Desktop RTL! It's people like you who make open source projects great.

## Code of Conduct

By participating in this project, you agree to abide by the terms of our [Code of Conduct](CODE_OF_CONDUCT.md).

## Getting Started

### Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/claude-rtl.git
   cd claude-rtl
   ```

2. Set up a virtual environment (optional but recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the package in editable mode:
   ```bash
   pip install -e .
   ```

### Running Tests

We write unit tests to verify the core ASAR manipulation functionality without needing full system permissions. Run them using Python's built-in `unittest` module:

```bash
python3 -m unittest tests/test_asar.py
```

Ensure all tests pass before submitting a Pull Request.

## Development Guidelines

- **Simplicity first**: Keep the architecture lightweight. Avoid adding external package dependencies unless absolutely necessary.
- **Portability**: Write code that is cross-platform. Always use `os.path.join` for file paths and verify compatibility with Linux, macOS, and Windows.
- **Fail Safely**: Any file operation (especially on the main `app.asar` file) must be atomic and include robust backup mechanisms.
- **No Side Effects**: Avoid making persistent changes to system configurations outside of the application folder unless cleanly documented and reversible (e.g. systemd service files or `.desktop` shortcuts are cleaned up automatically by the script).

## Submitting Pull Requests

1. Fork the repository and create your branch from `main`.
2. Add tests if you are adding new features or fixing bugs.
3. Make sure all tests pass.
4. Update the [CHANGELOG.md](CHANGELOG.md) if appropriate.
5. Submit a Pull Request with a clear description of your changes, referencing any relevant issues.
