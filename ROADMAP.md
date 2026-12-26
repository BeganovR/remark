# Release plan

Each wave gets a separate tag, a changelog, an upgrade test and a return to the previous version. Never replace published tags. Optional features default to off

- 0.1.0: focus guard, manual copy, app icon, level meter, local version selector
- 0.2.0: reliability, last-result recovery in memory, device reconnect and resume tests, microphone error indicator
- 0.3.0: local latency measurements without transcripts, optimize only after comparing median and p95 on identical audio
- 0.4.0: private user vocabulary, punctuation tests, application-specific formatting
- 0.5.0: opt-in voice commands and spoken corrections with undo
- 0.6.0: optional local history with expiry and deletion controls
- 0.7.0: optional local cleanup and editing of selected text with preview
- 0.8.0: optional translation and explicit vocabulary sync between paired devices
