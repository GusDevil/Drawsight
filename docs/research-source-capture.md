# Research source capture

The manually dispatched **Research source check** workflow captures selected public official
sources on a GitHub-hosted runner. It stores response bytes by SHA-256 and records local
observation times and failures in a run artifact. The job fails if any source is unavailable;
the artifact is still uploaded. This workflow does not change forecasts or run on a schedule.

GitHub artifacts expire according to repository settings. Download and preserve the artifact
before expiry. Merge a downloaded artifact into a persistent research state directory with:

```sh
python -m work.model_lab.source_evidence_import \
  --input-dir /path/to/download \
  --state-dir /path/to/research-state \
  --restore-monitor-state
```

The importer validates source metadata, content and hashes and refuses conflicting files.
Restoring monitor state allows later checks in that same directory to compare against the
imported observations. Separate workflow runs start with fresh state, so they do not detect
cross-run changes automatically.

An observation time is based on the runner clock, not a signed timestamp or proof of first
publication. Hashes detect inconsistent bytes; they do not authenticate a downloaded artifact.
Captures cannot retrospectively establish what was available before the capture, and source
checks do not automatically apply data, infer policy or update production models.
