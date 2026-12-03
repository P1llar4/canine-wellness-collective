# Canine Wellness Collective

**Unified project repository** | v11.1 local development release | Production launch not verified

This repository consolidates the five professional portfolio wins for Canine Wellness Collective: platform engineering, project governance, requirements and quality, performance baseline, and business architecture.

## Evidence index

- [Canine Wellness Collective platform](evidence/platform-development/README.md)
- [Integrated project governance](evidence/project-governance/README.md)
- [Requirements engineering and quality planning](evidence/requirements-quality/README.md)
- [Integrated project performance baseline](evidence/performance-baseline/README.md)
- [Digital business architecture](evidence/business-architecture/README.md)

## Source and execution

The original v11.1 application archive was recovered and smoke-tested in an isolated local environment. See [test evidence](evidence/platform-development/smoke-test.md). The full release is supplied separately in an upload-ready ZIP; the application is runnable from this repository only once the original source files have been uploaded. Once uploaded, use Python 3.10+ and run `python server.py`; open http://127.0.0.1:8000/ . Configure real credentials outside Git.

## Verification and safety

Project planning counts and document completion are reported, not independently reconciled. Never commit customer data, live databases, uploaded media, credentials, or private financial records. The original server logs its administrator password at startup; fix that before production. A local smoke test is not a security audit or production acceptance test.

## Consolidation

The four legacy repositories' original README files and source commit identifiers are preserved in [the consolidation register](docs/consolidation/README.md). Retirement means archiving, not deletion.
