# Signal Frontier — OXCE mods

Public distribution home for **Signal Frontier**, an original standalone game
for OpenXcom Extended (OXCE). It contains no commercial *UFO Defense* or
*TFTD* data and needs none.

**Play the browser preview:** https://sempersupra.github.io/oxce-mod-studio/

## Current release

**`signal-frontier-v0.1.0-preview.1` — development preview, chapters I–IV.**
This is not a finished game. The complete game is **NOT_QUALIFIED**.

- Game package: `signal-frontier-v0.1.0-preview.1.zip` (release asset),
  135 files, SHA-256
  `d0f28d7a1956741d27bbd9d001a5ccc74292f4096adc86e687fdfc1c3ace5735`
  (also in [`SHA256SUMS`](SHA256SUMS)).
- Optional Chapter IV starter saves:
  `signal-frontier-v0.1.0-preview.1-chapter-iv-starters.zip`, SHA-256
  `acd1be16f64d385974577590552aed4413b77a3478a070a4f6e547542791478e`.
- Mission source gate: `PASS_RUNTIME_UNVERIFIED`.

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

## Source

The corresponding game source is the positively selected 116-file snapshot
in the Studio repository:
https://github.com/SemperSupra/oxce-mod-studio/tree/main/signal-frontier
(hash-pinned by
https://github.com/SemperSupra/oxce-mod-studio/blob/main/signal-frontier.snapshot.json),
built by the public source-build pipeline in that repository. The canonical
development repository is private; the snapshot is the public source of
record for this preview.

## Licenses

- Code: **Apache License 2.0** — [`LICENSE-CODE`](LICENSE-CODE).
- Creative content (game rulesets and data, writing, art, audio, saves):
  **CC BY 4.0** — [`LICENSE-CONTENT`](LICENSE-CONTENT).
- The boundary, attribution, trademark reservation, and third-party
  exclusions are stated in [`LICENSING.md`](LICENSING.md).
- The OXCE engine is GPL-3.0 and is not distributed from this repository.
