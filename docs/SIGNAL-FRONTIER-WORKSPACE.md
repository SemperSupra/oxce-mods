# Signal Frontier editing workspace

Open [the ruleset in github.dev](https://github.dev/SemperSupra/oxce-mods/blob/main/signal-frontier/user/mods/signal-frontier/Ruleset/10-core.rul) and expand the adjacent Ruleset, Language and Resources directories. The mod metadata is in `signal-frontier/user/mods/signal-frontier/metadata.yml`.

Accept the workspace recommendations for OpenXcom Ruleset Tools and Red Hat YAML. Plain github.dev requires user confirmation. Codespaces runs the pinned experimental Studio VSIX installer described in [EDITOR-SETUP.md](EDITOR-SETUP.md).

## Source and release boundaries

The 116 files under `signal-frontier/` were copied from the publicly available [Studio source snapshot](https://github.com/SemperSupra/oxce-mod-studio/tree/290b1266b8c30ec831336127b417362ca1abf977/signal-frontier). All bytes were checked against [the original manifest](../provenance/signal-frontier-studio-baseline.json). That manifest describes the initial import and will differ after edits.

The tree includes the original generators and source checks. Some packaged resources are generated from source, so rebuild and inspect the resulting package before testing it in OXCE. The source check is `python3 scripts/qualify-signal-frontier-source.py` from the `signal-frontier` directory. It requires the tools documented in the script and does not launch the game.

Commit changes on a branch. Reconcile accepted changes with the canonical development source before producing a new official release. This workspace has no automatic write-back or release promotion. The published preview ZIP and checksums remain unchanged.

Licensing follows [the repository license boundary](../LICENSING.md).
