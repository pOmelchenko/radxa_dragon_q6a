# Radxa Dragon Q6A board package

Own board boot, storage, generic interfaces and host tools here. Check
[development](docs/development/README.md) against the current guides and
[validation records](docs/reference/validation/README.md). Record the host,
board revision, firmware identities, OS and recovery route. Camera drivers,
panel profiles and their results belong to the respective device packages.

## Tracking component work

- Check the current default branch, open and closed issues, PRs and hardware
  evidence before planning work. Reuse an existing outcome. For authorized
  changes, track each independent result in this repository with context,
  acceptance, prerequisites, a verification method and a source link. Link
  the issue from the relevant record. Keep questions and local work read-only.
- When working with Scann3r, verify the original issue and PR separately in
  [Project 3](https://github.com/users/pOmelchenko/projects/3). Check by full
  URL before adding missing items. Verify Status, Priority and one Subproject
  by outcome (usually Hardware). Preserve manual choices. If access is limited,
  report missing fields. A repository link alone does not add cards.
- Use native sub-issues for independent parts and blocking links for required
  inputs. Check for cycles. Reference consumer work by full URL. Leave product
  integration, pinned revisions and scanner acceptance with the consumer.
  This package must work without a consumer checkout.
- Target `main`. Use `Refs #N` for intermediate PRs. Use `Closes #N` only when
  merge satisfies all criteria. Keep pending physical checks open in
  Verification. Separate offline tests from measurements on the named fixture.
  Link the exact revision and results before closing and check Done afterward.
  Do not publish private configurations, raw logs or device identifiers.
