# Release history and scope

See [CHANGELOG.md](CHANGELOG.md) for individual releases and [README.md](README.md) for setup and rollback

| Version | Scope |
| --- | --- |
| 0.1 | Window identity guard, manual copy, app icon and sound meter |
| 0.2 | In-memory recall and microphone signal warnings |
| 0.3 | Optional clipboard readiness check and paste timing |
| 0.4 | Local vocabulary and per-app formatting |
| 0.5 | Spoken edits within the current utterance |
| 0.6 | Optional expiring history |
| 0.7 | Local selection editing with preview |
| 0.8 | Translation preview and explicit dictionary exchange |
| 0.9 | Service switching with rollback on startup failure |
| 1.0 | Separate private theme inputs and verified upstream builds |

## Remaining validation

- Compare last-word-to-paste latency on real microphones and multiple clipboard providers
- Exercise physical suspend, wake and unplug events on more devices
- Validate new upstream releases before changing the pinned checksums
- Preserve the distinction between window identity and individual fields or tabs
