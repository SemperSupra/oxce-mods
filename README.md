# Signal Frontier — OXCE mods

> **Provenance:** Original content — Signal Frontier: code Apache-2.0, content CC BY 4.0, by the SemperSupra contributors. Requires the OXCE engine (upstream, GPL-3.0); no upstream code or assets are included.
> Unofficial fan project — not affiliated with or endorsed by the OpenXcom or OXCE projects.

Public distribution home for **Signal Frontier**, an original standalone game
for OpenXcom Extended (OXCE). It contains no commercial *UFO Defense* or
*TFTD* data and needs none.

**Play the browser preview:** https://sempersupra.github.io/oxce-mod-studio/

![Screenshot: Signal Frontier chapter scene in the browser preview — the Geoscape at the start of a new campaign, 1 January 2580.](docs/images/signal-frontier-preview.png)

## Current release

**`signal-frontier-v0.1.0-preview.1` — development preview, chapters I–IV.**
This is not a finished game. The complete game is **NOT_QUALIFIED**.

- Mission source gate: `PASS_RUNTIME_UNVERIFIED`.

## Verification

- Game package: `signal-frontier-v0.1.0-preview.1.zip` (release asset),
  135 files, SHA-256
  `d0f28d7a1956741d27bbd9d001a5ccc74292f4096adc86e687fdfc1c3ace5735`
  (also in [`SHA256SUMS`](SHA256SUMS)).
- Optional Chapter IV starter saves:
  `signal-frontier-v0.1.0-preview.1-chapter-iv-starters.zip`, SHA-256
  `acd1be16f64d385974577590552aed4413b77a3478a070a4f6e547542791478e`.

## Compatibility and install

You need **stock OXCE 8.6.5** (OpenXcom Extended, upstream
`MeridianOXC/OpenXcom` commit
`668880bb756852f0734cfe92e438e400080a2f4d`; the mod metadata requires
Extended 8.6+). No modified engine is required or supplied here.

1. Use a separate, clean OXCE profile. Keep your existing profiles and saves
   intact.
2. Download the game package ZIP and verify it against `SHA256SUMS`.
3. Extract the ZIP so its two top-level directories land in the profile:
   `data/SF_ORIGINAL/` and `user/mods/signal-frontier/`.
4. Start OXCE with that profile and enable **Signal Frontier** as the master
   mod.
5. Optional: extract the starter-saves ZIP and place its four `.sav` files in
   the profile's `user/signal-frontier/` folder, then load one from
   **Load Game**. `START-HERE.txt` in that ZIP explains each starting slot.

## Scope and qualification — read this first

What has been demonstrated: the source pipeline rebuilds the game package
byte-exact; the strategic path and Chapter IV content were replayed on the
stock OXCE 8.6.5 WebAssembly build; a production Studio edit → package →
stock-gameplay roundtrip passed and restored byte-exact.

NOT_RUN / not claimed: complete campaign qualification, native Linux/Windows
execution on these exact bytes, independently driven tactical play, balance,
audio acceptance, and assistive-technology / human acceptance.

## Edit Signal Frontier in the browser

[Open the editable ruleset in github.dev](https://github.dev/SemperSupra/oxce-mods/blob/main/signal-frontier/user/mods/signal-frontier/Ruleset/10-core.rul).

The mod root is [signal-frontier/user/mods/signal-frontier](signal-frontier/user/mods/signal-frontier/).
Accept the workspace's Ruleset Tools and YAML recommendations when prompted.
For automatic installation of the experimental Studio VSIX, use Codespaces.
See [editor setup](docs/EDITOR-SETUP.md) and [source provenance](docs/SIGNAL-FRONTIER-WORKSPACE.md).

## Source

The editable tree is a verified copy of the public Studio snapshot at
`290b1266b8c30ec831336127b417362ca1abf977`. Its original file hashes are in
[the baseline manifest](provenance/signal-frontier-studio-baseline.json).
The [Studio source](https://github.com/SemperSupra/oxce-mod-studio/tree/290b1266b8c30ec831336127b417362ca1abf977/signal-frontier)
and its [snapshot manifest](https://github.com/SemperSupra/oxce-mod-studio/blob/290b1266b8c30ec831336127b417362ca1abf977/signal-frontier.snapshot.json)
identify the published baseline. Changes here remain on this repository's
branch until separately reconciled with the canonical development source.
Release downloads remain fixed at their published checksums.

## Licenses

- Code: **Apache License 2.0** — [`LICENSE-CODE`](LICENSE-CODE).
- Creative content (game rulesets and data, writing, art, audio, saves):
  **CC BY 4.0** — [`LICENSE-CONTENT`](LICENSE-CONTENT).
- The boundary, attribution, trademark reservation, and third-party
  exclusions are stated in [`LICENSING.md`](LICENSING.md).
- The OXCE engine is GPL-3.0 and is not distributed from this repository.
