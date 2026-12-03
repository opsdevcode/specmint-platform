# SpecMint releases

SpecMint uses service SemVer independently from its versioned protocol and
schema contracts. Mint (`opsdevcode/specmint-language`) is the language and
entry product; SpecMint is the governed runtime.

| Version family | Example | Meaning |
| --- | --- | --- |
| Service SemVer | `0.1.0-alpha.3` | Source and GitHub release version |
| Python normalized | `0.1.0a3` | Wheel/sdist metadata |
| Git tag | `v0.1.0-alpha.3` | Immutable Release Please tag |
| Hosted image tag (suspended) | `0.1.0-alpha.3` | Not published. See [Publication channels](#publication-channels). |
| Protocol | `mint.integration/v0` | Mint Integration Protocol |

This public preview is **not** production-ready. There is no `mint apply`.
Do not tag or publish `latest`, `stable`, or `1.x` while the alpha channel is
active. `v0.1.0-alpha.2` remains immutable and incomplete: it has source
archives only and no GHCR image.

## Automated release train

Humans and local scripts do not calculate or push release tags.

1. Every product PR title and commit follows Conventional Commits.
2. Merged `fix:` commits contribute fixes; `feat:` contributes features; a
   `!` or `BREAKING CHANGE:` records a breaking change.
3. During the alpha channel, Release Please's prerelease strategy advances
   the immutable `0.1.0-alpha.N` sequence while preserving those categories
   in the changelog.
4. The Release Train workflow maintains a protected release PR containing
   the version, changelog, and manifest update.
5. Merging that green release PR is the release approval. Release Please
   creates the canonical tag and GitHub prerelease.
6. The release event (`release.yml`) builds and tests the Python artifacts,
   writes checksums and an SBOM, attests them, and attaches them to the
   GitHub prerelease. It does not push a hosted container image, and it
   never pushes `latest`.

Release Please uses a one-hour GitHub App installation token scoped to only
`opsdevcode/specmint-platform`, with only contents, metadata, and pull request permissions. This lets generated PRs receive the repository's normal
required checks; no PAT is used.

## Boundaries

- The Platform distribution is `opsdevcode-specmint`; it is not published to
  the PyPI project `specmint`, which belongs to the Mint language CLI.
- Published GitHub assets are sdist, wheel, checksums, SBOM, and attestations.
- Hosted container publication to GHCR is suspended pending review. No
  workflow in this repository pushes to `ghcr.io`. Previously published
  images are historical and are not changed by this policy.
- Any image that exists, including the historical ones below, is fake/local
  by default and does not enable live providers.

## Publication channels

| Channel | Status | Trigger and workflow | What it publishes |
| --- | --- | --- | --- |
| Python artifacts on GitHub Releases | Current | `release` published (prerelease), `release.yml` | sdist, wheel, SHA-256 checksums, SBOM, attestations, as release assets |
| Git tag and GitHub prerelease | Current | Merged release PR, `release-train.yml` (Release Please) | Canonical `v0.x.y-alpha.N` tag and prerelease |
| Hosted container image (GHCR) | Suspended | Formerly `container.yml` on `release` published; removed | Nothing. Resuming requires a reviewed change to the release configuration |
| PyPI project `specmint` | Not used | None | Belongs to the Mint language CLI |

## Historical hosted images

These records come from GitHub Actions run logs. They describe what the
workflows did, not what the registry currently serves. Anonymous reads of
`ghcr.io/opsdevcode/specmint` returned HTTP 401, so present registry state
was not verified.

- `v0.1.0-alpha.1`: the then tag-triggered container workflow ran twice
  (runs 36505779339 and 36505963915) and both succeeded, including the step
  that pushed the tagged image. The CHANGELOG does not list an image for this
  release.
- `v0.1.0-alpha.2`: container run 37068140527 failed in the smoke probes
  before any push step ran. The GitHub Release has source archives only and
  no hosted image was pushed.
- `v0.1.1-alpha.2`, `v0.1.2-alpha.2`, `v0.1.3-alpha.2`, `v0.1.4-alpha.2`:
  release-triggered container runs 37214171888, 37215477360, 37860833116,
  and 37929037391 succeeded and pushed `ghcr.io/opsdevcode/specmint:<version>`.
  These tags are not withdrawn and are not retagged by this policy.
- Contract versions do not automatically track the service SemVer.
- Promoting from alpha or publishing a stable/latest alias requires a separate
  reviewed change to the release configuration.

## One-time credential setup

Repository owners must make the organization secret
`REPAVE_GITHUB_APP_PRIVATE_KEY` available to this repository. The existing
`repave-opsdevcode` App installation already covers the organization; the
workflow downscopes each token to this repository and the explicit permissions
above. Do not add a PAT or copy the private key into source.
Org policy (`opsdevcode.release/v0`): GitHub Releases are canonical. GHCR is a mirror of the GitHub tag. This program does not change GHCR visibility or publish `latest`. See https://github.com/opsdevcode/.github/blob/main/docs/github-releases.md.

This repository's hosted GHCR publication is suspended (see Publication channels). The contract keeps `downstream.ghcr.role` set to `mirror` because org validation requires that value for the `mint-platform` profile; the suspension is recorded in the contract notes.
