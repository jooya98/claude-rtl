# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-07-03

This is the initial release of the production-ready Right-to-Left (RTL) patch tool for Claude Desktop.

### Added
- Pure-Python streamed ASAR reader/writer implementation inside `src/claude_rtl/asar.py`.
- Preload script injection mechanism for injecting RTL stylesheet and observers directly into the Claude main web contents (`src/claude_rtl/injector.py`).
- Command Line Interface (CLI) supporting `install`, `uninstall`, `status`, and `diagnose` commands (`src/claude_rtl/cli.py`).
- Automated tests verifying correct file offsets, sizes, and content patching layout (`tests/test_asar.py`).
- Platform detection supporting Linux, macOS, and Windows installations.
- Automated cleanup of legacy CDP components (systemd user services, launcher wrappers, and `.desktop` shortcuts).
