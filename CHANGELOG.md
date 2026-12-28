# Changelog

All notable changes to gnomad-link are documented here.

## [Unreleased]

## [10.0.7] - 2026-12-28

### Changed

- Adopt GeneFoundry Deploy Contract Standard v1: merge the deployed stack into one standalone `docker/docker-compose.npm.yml` (`name: gnomad-link`, `image: ${GF_IMAGE:-${GNOMAD_LINK_IMAGE}}`, external `npm-network` only, no merge directives) and pin `container-release.json` `service.deployed_compose_files` to `["docker/docker-compose.npm.yml"]`.
- Update `make docker-npm-config` to render `docker/docker-compose.npm.yml` standalone.
- Unify `get_gene_variants` parameter to `gene` with legacy `gene_id` alias (#157, #184), bump GitHub Actions dependencies (#180), and publish the `10.0.6` fixes.

## [10.0.6] - 2026-12-23

### Fixed

- `get_gene_variants`: `max_af` and `min_ac` now read the variant's combined exome and genome counts.
  gnomAD gene rows have no top-level `ac`/`af`, so `max_af` filtered nothing and any `min_ac`
  above 0 dropped every variant.
- `get_coverage`: a region above 100 kb was silently cut; the clamp is now reported in a
  `truncated` block, as `get_region` does.
- `compare_variant_across_datasets`: a dataset that failed upstream was indistinguishable from one
  that lacks the variant; `build_notes` now says it is unknown. A failed liftover no longer fails
  the whole comparison.
- Cache statistics counted every successful fetch as a hit; they now come from the caches.
- A gnomAD meta answer without a ClinVar release date is no longer cached as null for the process lifetime.

### Changed

- Refresh all locked dependencies and bump `github/codeql-action` to v4.39.6.

## [10.0.5] - 2026-12-03

### Fixed

- Route logging `StreamHandler` output to `sys.stderr` instead of `sys.stdout` to prevent corrupting stdio JSON-RPC MCP streams.

## [10.0.4] - 2026-12-03

### Fixed

- Register `HostOriginGuardMiddleware` outside `CORSMiddleware` (outermost in Starlette's LIFO stack) so foreign `Origin` preflight `OPTIONS /mcp` and `POST /mcp` requests return 403 without `Access-Control-Allow-Origin`.
- Declare `MCP_ALLOWED_HOSTS` and `MCP_ALLOWED_ORIGINS` in `docker/docker-compose.npm.yml` and remove `user: root` from `docker/docker-compose.dev.yml`.

### Changed

- Refresh the pinned `python:3.14-slim` base image digest and add a Python stdlib `HEALTHCHECK` in `docker/Dockerfile`.
- Remove unused runtime dependencies (`orjson`, `gunicorn`, `prometheus-client`) from `pyproject.toml` and `uv.lock`, and ignore `.claire/` worktree files.
- Re-vendor fleet conformance gates (`behaviour.py` validates `untrusted_text` UTC-Z `retrieved_at`; `conformance.py` checks foreign `Origin` rejection on POST/OPTIONS).
- Remove legacy `docker.yml` and `release.yml` workflows, add `make lint-all`, split CI into static checks + single coverage test run, pin/cache `uv` in `conformance.yml`, and set timeouts in `security.yml`.

## [10.0.3] - 2026-11-26

### Fixed

- `_meta.next_commands` and `fallback_args` no longer carry the caller's unvalidated input
  (GTS-CORE-TXT-04): on a not-found or invalid-input error from `get_gene_details`,
  `get_gene_summary`, `search_structural_variants`, `resolve_variant_id` and
  `search_variants`, the `search_genes` step is seeded only with a value that matches the
  gene symbol / Ensembl id form. Free text (spaces, control or format characters) now falls
  back to the argument-free `get_server_capabilities` step.

## [10.0.2] - 2026-11-26

### Added

- `search_genes`, `resolve_variant_id` and `search_variants` report `_meta.pagination`
  (Response-Envelope Standard v1 §5): `total_count`, `has_more` and `next_cursor`. The tools
  page by `limit` only, so `next_cursor` is always null. The top-level `total_count` and
  `has_more` are unchanged.
- `get_gene_variants` and a gene-scoped `search_structural_variants` name the gene their rows
  belong to as `gene: {gene_id, symbol}`, whichever form was sent, so an Ensembl gene id and
  its symbol are visibly the same gene. No extra upstream request is made.

## [10.0.1] - 2026-11-26

### Fixed

- `get_clinvar_variant_details` keeps `raw_sha256` and `provenance.retrieved_at` on every
  fenced `untrusted_text` in compact mode, as Response-Envelope schema v1.2.0 requires;
  the compact result now validates (#161). `response_mode` is still accepted, and both
  modes return the same payload. Cost: about 32 tokens per fenced text (chars/4), i.e.
  about 64 per submission with one condition. Measured on a 25-submission record (the
  default `submissions_limit`): 3,473 to 5,085 tokens (+1,612, +46%); one submission:
  347 to 412; 200 submissions: 26,386 to 39,286. `submissions_limit` remains the lever
  for a smaller payload.

## [10.0.0] - 2026-11-26

Adopts the Response-Envelope Standard v1.2 (#160).

### Changed (BREAKING)

- Every successful result is the standard frame `{success, result | results, _meta}`. A
  tool that returned its fields at the top level (`headline`, `variant_id`, `exome`,
  `variants`, ...) now returns them unchanged under `result`: read `result.headline`
  instead of `headline`. `resolve_variant_id`, `search_genes`, `search_variants` and
  `compute_variant_liftover` already used `results` and are unchanged. Error envelopes
  keep their shape.

### Added

- Provenance on every successful result: `_meta.source` (`gnomad`), `_meta.data_version`
  (the gnomAD release; `_meta.gnomad_release` stays next to it) and `_meta.retrieved_at`
  (RFC 3339 UTC time of the upstream fetch). A cached answer keeps the time of the fetch
  that filled the cache entry; a result built from several fetches reports the oldest.
- `_meta.request_id` and `_meta.elapsed_ms` on every result, success and error.
- Tests validate every tool result the suite produces against the envelope JSON Schema
  (berntpopp/genefoundry-envelope v1.2.0, vendored with its sha256). Known gap:
  `get_clinvar_variant_details` in compact mode omits `raw_sha256` and
  `provenance.retrieved_at` from fenced texts (#161).

## [9.3.6] - 2026-11-22

### Fixed

- `GNOMAD_REQUEST_TIMEOUT` (60 s) now applies: gql's own 10 s `execute_timeout` cut every
  request first. The queue-wait and per-call wait budgets count waiting only (pacing, slot
  wait, backoff, cooldown), not time spent inside upstream requests. A timeout is not
  retried and answers `upstream_unavailable` (retryable) instead of `rate_limited`; a budget
  that runs out after a 5xx re-raises that 5xx; a `rate_limited` after a 429 is chained to
  it (#154).
- Fewer upstream requests per call, the main source of `rate_limited` (#155):
  `search_genes` caches under the trimmed, upper-cased query (`pcsk9` after `PCSK9` is
  free); `resolve_variant_id`'s variant search is TTL-cached; empty and not-found answers
  of `search_genes`, variant search and `get_variant_frequencies` are kept 5 minutes;
  enrichment covers the top 3 hits (was 5), never waits for a rate token and stops at the
  first rate-limited one, returning the unenriched candidates.

## [9.3.5] - 2026-11-21

### Fixed

- Variant-id fields (`get_variant_frequencies`, `get_variant_details`,
  `get_clinvar_variant_details`, `compute_carrier_frequency`,
  `compare_variant_across_datasets`, `compute_variant_liftover`,
  `get_structural_variant`, `get_mitochondrial_variant`) keep their `pattern` server-side
  but no longer publish it: clients enforced it and showed only a bare regex error, so the
  server's recovery hint never arrived. A wrong CHROM-POS-REF-ALT shape now gets
  `invalid_input` naming the field, the accepted form and a ready next call:
  `resolve_variant_id` with `rs<number>` for a bare number, with the canonical id for a
  near-miss (`chr17:7674232 G>A`), `vep_recode_variant` for HGVS or an empty-ALT
  deletion (`12-102843751-AGA-`), else `resolve_variant_id` with the value (#151).
- `resolve_variant_id` / `search_variants` no longer advertise `CHROM:POS` queries,
  which gnomAD rejects (#152).

## [9.3.4] - 2026-11-21

### Fixed

- `resolve_variant_id` / `search_variants`: a gene-symbol HGVS change (`PTEN c.-72C>T`,
  `BRCA2 c.3901ACT[1]`, `BRAF p.V600E`, optionally followed by ` p.(...)`) is answered
  locally as `invalid_input` instead of reaching the gnomAD API, and no longer offers
  `search_genes` with the whole string. The recovery names `vep_recode_variant` with a
  transcript accession; an accession HGVS with a space or protein tail gets the
  ready-to-send `vep_recode_variant` call with the bare expression (#149).

## [9.3.3] - 2026-11-20

### Fixed

- Enable `aiohttp` `trust_env=True` on `AIOHTTPTransport` so `HTTP_PROXY` / `HTTPS_PROXY` /
  `NO_PROXY` environment variables apply to gnomAD GraphQL requests (#148).

## [9.3.1] - 2026-11-20

### Fixed

- Upstream 429s reaching callers under bursts (#146). Requests are now paced by a
  token bucket (`GNOMAD_MAX_REQUESTS_PER_MINUTE`, default 20; `GNOMAD_RATE_BURST`,
  default 5) in front of the concurrency cap, sharing the `GNOMAD_QUEUE_WAIT_TIMEOUT`
  budget. A 429 without `Retry-After` now stops the whole client for
  `GNOMAD_RATE_LIMIT_COOLDOWN` (default 15 s) and the retries wait it out. A
  `rate_limited` error carries `retry_after_seconds`.
- A tool call never waits on upstream longer than `GNOMAD_CALL_WAIT_BUDGET` (default 40 s)
  across all its requests and retries: if the next wait would pass it, the call returns
  `rate_limited` with `retry_after_seconds` at once.
- Requests that were already queued no longer go out during a 429 cooldown, and a cancelled
  call gives its send slot back.
- `get_variant_frequencies` on `not_found` looks the id up once in the other genome
  build's dataset (#145). If it exists there the error names it (`found_in`) and says to
  use it only if the coordinates are on that build, because the same id can be a different
  variant there; the re-call is listed after the liftover step, never first. If not, it says
  the id is in neither build. The answer is cached.
- `compute_gene_carrier_frequency` with `include_conflicting_clinvar=True` sends its ClinVar
  chunks one after another instead of all at once (most were refused by the queue). At most
  12 chunks (288 conflicting variants) are resolved per call; the rest are excluded and
  reported in `degraded` (`cause: resolution_cap`, `capped`).
- An identifier in a namespace a tool does not take is answered before any upstream
  request with `invalid_input`, `field`, `allowed_values` and the converter call first in
  `_meta.next_commands` (genefoundry-router#343), instead of an empty success or a
  "GraphQL rejected" error:
  - gene tools (`search_genes`, `get_gene_details`, `get_gene_variants`, `get_gene_summary`,
    `compute_gene_carrier_frequency`, and a gene `target` of `get_coverage` /
    `search_structural_variants`): `HGNC:n` or a RefSeq accession → `hgnc_resolve_symbol`;
    `NCBIGene:n` or a bare number → `hgnc_resolve_gene_by_xref`; an Ensembl transcript id →
    `get_transcript_details`.
  - variant tools: an HGVS expression on a reference sequence accession or chromosome →
    `vep_recode_variant` (`fields: vcf_string`), on `resolve_variant_id` / `search_variants`
    and on every `variant_id` parameter; a mitochondrial `m.` expression →
    `get_mitochondrial_variant` and the `M-POS-REF-ALT` form.
- `search_genes` with no hit for a single-token query points `_meta.next_commands` at
  `hgnc_resolve_symbol` (aliases, previous symbols, accessions).

### Removed

- `search_structural_variants` no longer takes `response_mode` (tool-schema change). The
  parameter was never read: `compact` and `full` returned the same rows, which is one fixed
  key-set. A caller that still sends it gets `invalid_input`.

### Changed

- `get_gene_variants` accepts a gene symbol as `gene_id`, like `get_gene_details`. gnomAD
  looks the gene up by symbol in the same single request (no extra upstream call), and the
  response echoes `resolved_from: {input, form: "symbol", resolved_to}`. The `gene_id`
  schema pattern is gone; the shape is checked in the tool.
- Every upstream request is logged (`gnomad_upstream_request`: query name, outcome,
  attempt, duration) and a 429 logs its rate-limit headers (`gnomad_upstream_429`).
- `search_genes` results are cached for `GENE_SEARCH_CACHE_TTL_MINUTES` (default 1440)
  instead of `CACHE_TTL_MINUTES`, in a cache of `CACHE_SIZE` entries (was a quarter).

## [9.3.0] - 2026-11-19

### Added

- `get_variant_frequencies` and `get_variant_details` accept a dbSNP rsID as `variant_id`
  (genefoundry-router#319). It is converted in-tool with the same gnomAD lookup behind
  `resolve_variant_id`, and the response echoes
  `resolved_from: {input, form: "rsid", resolved_to}`. A multi-allelic rsID returns
  `ambiguous_query` with `candidates` (never a guess); an unknown rsID returns `not_found`.
  Both point `_meta.next_commands` at `resolve_variant_id`. HGVS is still rejected: gnomAD's
  variant search does not convert it.

## [9.2.3] - 2026-11-19

- Tool descriptions lead with what each tool returns (D1, Tool-Schema Documentation v1.1).

## [9.2.2] - 2026-11-19

### Fixed

- Upstream 429s from the Broad gnomAD API (#140): our retry layer is now the only one
  (gql's inner 5-try retry ran nested inside it while holding the concurrency slot, so one
  call could make up to 25 POSTs). A `Retry-After` on 429/503 is honoured (capped at 30 s) and
  shared across the client, so concurrent requests also wait.
- `CACHE_TTL_MINUTES` is now applied to the variant/gene caches (it was ignored), and
  `search_genes` results are TTL-cached. Errors are still never cached.

## [9.2.1] - 2026-11-19

### Fixed

- `get_gene_details` now points to the cytogenetic band instead of leaving agents to guess it:
  `_meta.next_commands` gains `hgnc_resolve_symbol(query=<symbol>)` (HGNC `location`), and the
  description states gnomAD returns coordinates only (#138).

## [9.2.0] - 2026-11-18

### Changed

- Upgrade FastMCP 3.4 → 4.2.2 and MCP SDK 1.x → 2.x; supports the 2026-07-28 sessionless
  protocol era alongside the legacy handshake.
- Not-found guard Layer 3 (protocol backstop) and the output-validation interceptor are ported
  to `get_request_handler`/`add_request_handler` (SDK 2 removed `request_handlers`); the
  resource/prompt backstop raises `MCPError(INVALID_PARAMS)` so callers keep `-32602`.
- Security: SDK 2 echoes an unknown JSON-RPC method name in the METHOD_NOT_FOUND error `data`
  (both eras); a low-level middleware now strips it (fixed `-32601 Method not found`), and the
  log scrub covers the SDK 2 runner/dispatcher lines (`mcp.server.runner`) that echo the method.
- `httpx2`/`httpcore2` loggers pinned to WARNING alongside `httpx`/`httpcore`.
- Tests: a modern-era `server/discover` → `tools/list` → `tools/call` test through the
  Host/Origin guard.

## [9.1.2] - 2026-11-13

### Changed

- CI: re-pin the reusable container CI/release workflows to genefoundry-router v0.10.17 (`2cd86e3`), picking up the release recovery-path (v0.10.14), validate-config evidence-predicate (v0.10.16), and recovery attestation / GHCR tag-race / partial-rerun fixes (v0.10.17).

## [9.1.1] - 2026-11-12

### Fixed
- A mitochondrial id (`M-`/`MT-`/`chrM-POS-REF-ALT`) sent to an autosomal variant tool
  (`get_variant_frequencies`, `get_variant_details`, `compute_carrier_frequency`,
  `compare_variant_across_datasets`, `get_coverage`) now returns `invalid_input` explaining the id is
  mitochondrial, with `fallback_tool`/first `next_commands` = `get_mitochondrial_variant` and the same id,
  instead of a regex error pointing at `get_diagnostics`.

## [9.1.0] - 2026-11-12

### Added
- `get_variant_frequencies` `summary.faf95.{exome,genome,joint}` = `{grpmax, grpmax_pop}`: gnomAD's
  filtering allele frequency (95% CI lower bound at grpmax, continental groups only), at every
  response mode including minimal -- the ClinGen/Whiffin frequency comparator (#125).
- `resolve_variant_id` / `search_variants` resolve mitochondrial ids (`M-`/`MT-`/`chrM-POS-REF-ALT`)
  through the gnomAD mitochondrial dataset, returning `af_hom`/`af_het`, gene, consequence, and
  `filters`, with follow-ups routed to `get_mitochondrial_variant` (#127).

### Fixed
- chrM ids no longer return an empty success from `resolve_variant_id`; an absent id is `not_found`
  with mitochondrial recovery guidance, and `gnomad_r2_1` is an explicit `invalid_input` (#127).
- `summary.max_pop` / `top_enriched_population` never report the `remaining` catch-all group (#125).
- `get_mitochondrial_variant`'s `get_region` follow-up echoes the requested dataset instead of
  hardcoding `gnomad_r4`.

## [9.0.11] - 2026-11-11

### Security
- Fleet dependency sweep: fastmcp floor >=3.4.10 (3.4.11 locked); joserfc 1.8.0, opentelemetry-api 1.45.2, filelock 4.2.10, virtualenv 21.15.6 (clears all open Dependabot alerts); GitHub Actions pins bumped (setup-python v7.1.0, setup-uv v10.3.3, codeql-action v4.39.1).

## [9.0.10] - 2026-10-28

### Security

- Authlib 1.9.1 (CVE-2026-96760 critical, CVE-2026-114615/114616 high) and dnspython 2.9.0
  (CVE-2026-114605 high); both transitive, lock-only bump.
- graphql-core 3.2.13 (CVE-2026-75507, CVE-2026-75508 high, denial of service); transitive, lock-only bump.

## [9.0.9] - 2026-10-20

### Security

- certifi 2026.10.19: drops emSign root CAs whose intermediate CA keys were compromised (critical).
- Raise the `mcp[cli]` floor to `>=1.30.0` so a fresh resolve cannot pick a version affected by the StreamableHTTP session-exhaustion advisory.

### Changed

- Dependabot no longer proposes `mcp` major updates (fastmcp caps `mcp<2.0`).
- Unify on Python 3.14 (`requires-python`, tooling, CI single-version matrix, router reusable workflows v0.10.5); cancel superseded PR runs; Dependabot no longer proposes Python minor jumps.

## [9.0.8] - 2026-10-20

### Security

- Upgrade aiohttp to 3.14.5 (fixes high-severity advisories; yarl to 1.25.1 as required by aiohttp 3.14.4+), multidict to 6.9.1, and mcp to 1.30.0 (Dependabot alerts #46-#50).

### Changed

- Update the Python dependency group (fastapi, mypy, orjson, pydantic, pydantic-core, ruff, typer, typing-extensions, typing-inspection, librt, ast-serialize).
- Update GitHub Actions pins: setup-uv v10.3.0, upload-artifact v7.0.2, codeql-action v4.38.3.
- Move reusable container workflows to `genefoundry-router` v0.10.4.

## [9.0.7] - 2026-10-03

- Update PyJWT to 2.15.0, AnyIO to 4.14.2, virtualenv to 21.7.13, and urllib3 to 2.8.0.
- Consolidate the open grouped Python dependency and GitHub Actions targets.
- Refresh the pinned Python 3.14 base image and router v0.9.3 reusable container workflows.


## [9.0.6] - 2026-09-18

- Consolidated Dependabot dependency updates and security maintenance.
- Updated reusable workflows to `genefoundry-router` v0.9.1 and updated action pins.
- Updated the reported live gnomAD data provenance from 4.1.0 to 4.1.1 after
  verifying the current GraphQL gene, variant, constraint, and coverage contract.

## [9.0.5] - 2026-09-02

- Deploy: declare the image's numeric uid:gid in docker/docker-compose.npm.yml so the fleet
  controller can deploy the service; a guard test keeps `user` out of the release Compose files.

## [9.0.4] - 2026-08-31

- Re-pinned the Python base image and all CI workflow dependencies to reviewed immutable revisions.

## [9.0.3] - 2026-08-10

Security dependency maintenance. No MCP tool, schema, response shape, or production
source changed. Research use only; not for clinical decision support.

### Changed

- Updated the locked transitive dependency `cryptography` 49.0.0 -> 50.0.0 and
  `aiohttp` 3.14.1 -> 3.14.3. Their public interfaces used by gnomAD Link remain
  compatible across the supported Python 3.12 and shipped Python 3.14 runtimes.
- Updated Uvicorn to 0.52.1 and Ruff to the current 0.16.x release, and re-pinned
  both reusable container workflows to the reviewed `genefoundry-router` v0.7.4
  commit.
- Added compatibility regressions covering a PKCS#7 enveloped-data round-trip with an
  X.509 recipient and the real GQL/`aiohttp` chunked-response path used by the GraphQL
  transport.

### Notes

- The release version is 9.0.3 because `v9.0.2` already identifies commit `1d69e67`.
  Reusing that tag for the dependency candidate would not identify the candidate source
  and is rejected by the release preflight.

## [9.0.2] - 2026-07-30

CI now exercises the interpreter this project actually ships. No runtime code, MCP
tool, schema, or response shape changed. Research use only; not for clinical decision
support.

### Changed

- **CI runs a Python matrix (`3.12`, `3.14`) instead of a single 3.12 job.** The
  container has shipped `python:3.14-slim` in both build stages since 9.0.0, but the
  unit and integration suites only ever ran on 3.12 — the image was exercised on 3.14
  by `container-ci`/`conformance`, yet a 3.14-only stdlib or typing regression would
  have reached production untested. 3.12 stays in the matrix because it is the declared
  `requires-python` floor; dropping it would make that floor a false claim. The coverage
  gate still runs once, on 3.14.
- The CI job now exports `UV_PYTHON` from the matrix entry. Without it the matrix would
  have been decorative: this repo pins `.python-version` to `3.12`, and uv honours that
  file over whatever `actions/setup-python` puts on `PATH` — every `uv sync`/`uv run`
  rebuilt the environment on 3.12, so both legs would have tested the same interpreter
  while reporting two. `UV_PYTHON` outranks `.python-version`, so the file still gives
  local development a deterministic default while CI runs the interpreter each leg is
  named after.

### Notes

- `requires-python` deliberately stays `>=3.12`, ruff's `target-version` stays `py312`
  and mypy's `python_version` stays `3.12`. All three track the supported *floor*, not
  the shipped interpreter: `>=3.12` is satisfied by the 3.14 container, and a `py314`
  ruff target would let the `UP` rules rewrite code into syntax the declared floor
  cannot run. Raising the floor would also contradict the `Python 3.12+` badge that
  README Standard v1 pins by exact string in the vendored `scripts/check_readme.py`.
- `docker/Dockerfile` and `container-release.json` are unchanged; this release only
  closes the gap between what CI tests and what the image runs.

## [9.0.1] - 2026-07-30

Consolidated Dependabot sweep. No MCP tool, schema, or response shape changed; the
runtime dependency bumps are patch/minor and the rest is CI tooling and the development
toolchain. Research use only; not for clinical decision support.

### Changed

- Bumped runtime dependencies `fastapi` 0.139.0 -> 0.141.1, `fastmcp` 3.4.4 -> 3.4.5,
  `typer` 0.26.8 -> 0.27.0 and `prometheus-client` 0.25.0 -> 0.26.0. `fastapi` resolves
  above Dependabot's proposed 0.140.13; as elsewhere in this project the declared floor
  is set to the locked version.
- Bumped development dependencies `ruff` 0.15.21 -> 0.16.0, `pre-commit` 4.6.0 -> 4.6.1
  and `mkdocs-material` 9.7.6 -> 9.7.7.
- **Ruff's lint rule set is now declared in full (`select`) instead of extending Ruff's
  defaults (`extend-select`).** Ruff 0.16.0 grew its implicit default set from 59 to 413
  rules, which would otherwise have turned an upstream default change into this repo's
  lint policy (52 new findings, none of them a decision made here). The declared list is
  a superset of Ruff's pre-0.16 default (`E4`/`E7`/`E9` + `F`) via its wholesale `E` and
  `F` entries, so the enforced policy is unchanged; adopting the new rule families stays a
  deliberate decision rather than a side effect of a dependency bump.
- Bumped pinned GitHub Actions: `actions/checkout` 7.0.0 -> 7.0.1, `actions/setup-python`
  v6 -> 7.0.0, `astral-sh/setup-uv` 8.3.2 -> 9.0.0. Every SHA-pinned action in
  `.github/workflows` — not only the bumped ones — was re-verified against the upstream
  tag refs, so each trailing `# vX.Y.Z` comment names the release its SHA actually is.
  Neither major bump affects this repo: `setup-python` v7 drops the unused `pip-install`
  input, and `setup-uv` v9 flips a `prune-cache` default that was never set here.
- Bumped the `python:3.14-slim` base image digest `d3400aa` -> `cea0e60` in
  `docker/Dockerfile`, verified against the live registry manifest.
- Regenerated `CITATION.cff`, which had drifted to 8.0.5 while the package was at 9.0.0.

## [9.0.0] - 2026-07-15

MCP contract hardening: honest error envelopes, honest pagination, and a tool
surface an agent can trust. Research use only; not for clinical decision support.

### Changed (BREAKING)

- **`error_code` is now a closed 6-value enum**: `invalid_input`, `not_found`,
  `ambiguous_query`, `upstream_unavailable`, `rate_limited`, `internal`. Prior
  codes are folded in: `validation_failed`, `build_mismatch`, and
  `response_limit_exceeded` → `invalid_input`; `internal_error` and
  `output_validation_failed` → `internal`. The specific classification (e.g.
  `build_mismatch`) is preserved in a new `error_subtype` field, so callers keep
  the detail without switching on an open-ended code set.
- **Single required identifier parameters.** `get_gene_details`,
  `get_gene_summary`, and `compute_gene_carrier_frequency` now take one required
  `gene` (a symbol OR an Ensembl id); `get_coverage` and
  `search_structural_variants` take one required `target`; and
  `compute_variant_liftover`'s `source_genome` is now required. This replaces the
  prior "provide exactly one of `gene_symbol` / `gene_id` / …" optional pairs.
- **`get_gene_variants` `consequence` and `search_structural_variants` `sv_type`
  are now declared enums.** An out-of-vocabulary value is rejected with
  `invalid_input` instead of silently returning zero rows.

### Added

- **`isError: true` is now set on every error envelope**, per the MCP contract,
  so hosts and the router can detect a failed call without parsing the payload.
- **Honest pagination.** `get_gene_variants`, `search_genes`, `resolve_variant_id`
  and `search_variants` expose `total_count` and `has_more` that are invariant
  under `limit`; `get_region` reports true headline totals with the cap made
  explicit and sets `has_more` / `truncated` when the response is capped.
- **The `populations` filter is validated against the closed gnomAD ancestry
  vocabulary** at a shared layer (`get_variant_frequencies`, `get_variant_details`,
  `compute_carrier_frequency`, `compare_variant_across_datasets`): an unrecognised
  code is rejected as `invalid_input` naming the parameter, never a silently-empty
  breakdown.
- **A coordinate-shaped but invalid `target`** (e.g. a mitochondrial `MT-1-200`
  region) on `get_coverage` / `search_structural_variants` is rejected as
  `invalid_input` rather than silently reinterpreted as a gene symbol.
- **`compute_gene_carrier_frequency` now flags reduced- and variable-penetrance
  contributing variants** and carries a permanent caveat that gene-level
  ClinVar-P/LP estimates overestimate carrier frequency for genes with common
  reduced-penetrance alleles (e.g. CFTR).
- **`get_clinvar_variant_details` gained a `response_mode` (`compact` / `full`)**
  to trim per-submission provenance; its token-cost hint is corrected.
- Vendored **Behaviour Conformance v1** gate
  (`tests/conformance/behaviour.py` + `test_behaviour_v1.py`) wired into the
  `mcp-conformance` CI workflow after the transport probe.

### Fixed

- **Tool surface reduced from ~20.3k to under 10k tokens**: `outputSchema` is
  suppressed on every tool (including `get_server_capabilities`) and
  `dereference_schemas=False`.
- `get_variant_details`'s description no longer promises ClinVar annotation; it
  points to `get_clinvar_variant_details` instead.
- `get_gene_summary`'s `next_commands` entry for `get_clinvar_variant_details`
  now carries a real `variant_id` (or is omitted) rather than a placeholder.
- **Reduced-penetrance flagging is derived from real ClinVar semantics**: only a
  Pathogenic/Likely-pathogenic call carrying a penetrance qualifier is flagged;
  Benign, Uncertain-significance and Conflicting classifications are no longer
  false-positives.
- **Recovery `next_commands` are callable under the collapsed identifiers**:
  emitters now use `search_structural_variants(target=…)`,
  `get_gene_details(gene=…)`, or a callable discovery fallback instead of stale
  `region` / `dataset` keys and empty argument objects.
- **The output-schema-validation error envelope keeps its `structuredContent`**
  (it previously nulled it on the `isError` result).
- **`get_gene_summary` compact mode no longer drops `pext.regions` silently**: it
  emits a `truncated_pext` marker with a `response_mode='full'` restore hint, and
  the mode is documented.
- Re-vendored the behaviour conformance gate from genefoundry-router `56db958`
  (`docs/conformance/behaviour.py` blob `c69801687`) so live MCP contract checks
  treat not-found example probes as inconclusive and keep empty auxiliary objects from hiding counted rows.

### Build

- Re-pinned the reusable container CI and release workflows to the current
  GeneFoundry container standard revision.
- Refreshed the Python base-image digest, updated development dependencies, and
  made the Dockerfile digest-pinning regression test resilient to future
  digest-only Dependabot bumps.

## [8.0.5] - 2026-07-14

### Fixed

- **The NPM deployment would have lost its public hostname on the next deploy.**
  `docker-compose.prod.yml` sets `container_name: !reset null`, which is right for the
  standalone production stack it targets. But the deployed chain is
  `docker-compose.yml -f docker-compose.prod.yml -f docker-compose.npm.yml`, and Nginx
  Proxy Manager forwards to a **container name** on the shared network — the live proxy
  host emits `proxy_pass http://gnomad_link_server:8000;`. With the name reset and nothing
  restoring it, Compose would have named the container `gnomad-link-gnomad-link-1`, NPM
  could not have resolved it, and `gnomad-link.genefoundry.org` would have started
  returning 502 the moment the server pulled this compose. `docker-compose.npm.yml` now
  restores `container_name: gnomad_link_server`. `docker-compose.prod.yml` is untouched.

### Added

- `GNOMAD_LINK_IMAGE` in `.env.docker.example`. The prod overlay has always required it
  (it fails closed without it), but it was documented nowhere an operator would copy.

## [8.0.4] - 2026-07-13

### Fixed

- Re-pin the reusable container CI and container release workflows to the
  corrected GeneFoundry container release standard revision
  (`58d011d9c72efe90337244342fdec703f2b5b4b9`). The previously pinned revision
  carried latent release-pipeline defects that were fixed centrally, including
  GHCR authentication before the version alias push. Research use only; not for
  clinical decision support.

## [8.0.3] - 2026-07-13

### Build

- Adopt the GeneFoundry container-release standard: add SHA-pinned central
  container CI/release callers, typed `container-release.json`, digest-only
  production Compose, complete OCI image labels, and normalized Docker context
  exclusions. Research use only; not for clinical decision support.

## [8.0.2] - 2026-07-11

### Security (defense in depth)

- Guard the FastMCP-core not-found reflection surface. FastMCP core echoed the
  caller's own requested tool name / resource URI / prompt name (with any
  control/zero-width/bidi/NUL code points) back to the caller and to logs before
  backend middleware ran. A new `NotFoundGuard` middleware preflights the tool
  name (unknown -> fixed name-free `not_found` envelope) and fixes the
  `on_read_resource` boundary; a protocol-handler backstop replaces the
  unknown-tool return path and the unknown-prompt / malformed-resource dispatch
  errors with fixed input-free messages; and a validation-log scrub filter
  neutralizes the FastMCP/MCP-SDK records that reflected the raw name/URI. The
  requested name is never fed into the cross-session `get_diagnostics` error
  rings. Caller self-reflection surface (low-medium); no success or error
  envelope schema changed. Research use only.

## [8.0.1] - 2026-07-11

### Security (defense in depth)

- Caller-visible error messages are sanitized of control/zero-width/bidi/NUL
  code points; the upstream gnomAD GraphQL error text (including
  transport-exception bodies) is no longer echoed into MCP messages; the gql
  transport DEBUG body-logging is pinned off. Research use only.

## [8.0.0] - 2026-07-11

### Changed (BREAKING)

- **ClinVar submitter/condition prose is now fenced as a Response-Envelope
  Standard v1.1 `untrusted_text` typed object.** `get_clinvar_variant_details`
  surfaces two ClinVar submitter-authored free-text fields verbatim through
  gnomAD's `clinvar_variant` GraphQL passthrough:
  `submissions[*].conditions[*].name` and `submissions[*].submitter_name`.
  Both fields changed from a bare JSON string to
  `{kind: "untrusted_text", text, provenance: {source, record_id,
  retrieved_at}, raw_sha256}` -- defense in depth so the router and any host
  treat retrieved ClinVar prose as data, never instructions. This is a
  breaking reshape (not an additive dual-field); callers reading either field
  as a plain string must update to read `.text`. Frequency/constraint output
  elsewhere in this server is numeric and unaffected. The v1.1 object/byte
  ceilings are enforced over the EMITTED (post-`submissions_limit`) submissions
  only, so a large upstream ClinVar record never trips the limit when the
  capped response it returns is small.

### Added

- New error envelope `error_code: "response_limit_exceeded"`
  (`recovery_action: "reformulate_input"`, non-retryable) returned when a
  fenced response would exceed a Response-Envelope v1.1 object-count/byte
  ceiling. Distinct from `validation_failed` (caller input) and
  `internal_error`; recover by requesting fewer records.

## [7.0.0] - 2026-07-10

### Security

- Replace the disabled FastMCP Host/Origin protection with strict validation on
  the outer ASGI application and the native MCP transport. Untrusted Host values
  are rejected on health and MCP routes; browser Origin values must be
  same-origin or explicitly approved.
- Reject wildcard Host patterns and declare the production proxy hostname and
  loopback health-check Host explicitly in the supplied Compose profiles.

### Changed (BREAKING)

- Custom reverse-proxy deployments must add their exact public hostname to
  `MCP_ALLOWED_HOSTS`. JSON lists are accepted; the safe default permits only
  localhost and loopback addresses.

## [6.0.4] - 2026-07-10

### Fixed

- Preserve sanitized `validation_failed` MCP envelopes with FastMCP 3.4.4 by unwrapping only
  framework validation errors caused by pre-body Pydantic argument validation. Framework errors
  without that cause continue to propagate and are not mislabeled as caller input failures.

### Build

- Upgrade FastAPI to 0.139.0, Uvicorn to 0.51.0, FastMCP to 3.4.4, Ruff to 0.15.21,
  mypy to 2.2.0, mkdocstrings to 1.0.5, and `astral-sh/setup-uv` to the immutable v8.3.2
  commit. Dependency PR #32 supersedes the automatically closed #29.

## [6.0.3] - 2026-07-07

Security remediation (fleet audit 2026-07-06).

- **No PII in the caller-facing diagnostics rings (finding M4).** `get_diagnostics`
  returns two process-global rings to any caller, so one caller's variant
  coordinates / rejected input could leak cross-session. The error and
  schema-drift recorders no longer retain raw exception text (`message` /
  `raw_message`) or raw upstream drift text; each record reduces to non-PII
  fields only (`tool_name` + `error_code` + `exc_type`; `tool_name` +
  `error_field`). A regression test asserts a sentinel never survives into the
  diagnostics output.
- **Loopback-bind the base compose host port.** The base
  `docker/docker-compose.yml` now publishes on `127.0.0.1` so copying it to a
  server never exposes the unauthenticated backend on the public IP (Docker
  otherwise binds `0.0.0.0` and bypasses the host firewall). Production still
  fronts the container via the reverse-proxy overlays (`ports: !reset []`). A
  guard test enforces the loopback bind.

## [6.0.2] - 2026-07-03

Advertise the gnomAD Link **package version** in the MCP `initialize`
handshake, and standardize version single-sourcing. The `FastMCP(...)`
constructor was built without a `version=` argument, so `serverInfo.version`
reported the FastMCP framework version (e.g. `3.4.2`) instead of the real
package version. The facade now passes `version=__version__`, so
`serverInfo.version` matches `/health` and the installed distribution metadata.

The version is now single-sourced from `pyproject.toml` (`[project].version`):
`gnomad_link.__version__` is derived from the installed distribution metadata
via `importlib.metadata.version("gnomad-link")` (previously a hardcoded literal
in `gnomad_link/__init__.py` with hatch reading it back as a dynamic version).
Future bumps only edit `pyproject.toml`. A regression test locks the contract
(pyproject -> metadata -> `__version__` -> `serverInfo.version`).

## [6.0.1] - 2026-06-29

Adopt the **GeneFoundry Container & Deployment Hardening Standard v1** (closes #19):
pin the base image by digest (`python:3.14-slim@sha256:b877e50…`) and never send
CORS credentials with a wildcard origin.

## [6.0.0] - 2026-06-16

Adopt the **GeneFoundry Logging & CLI Standard v1**: a `typer` CLI, `structlog`
structured logging, and Streamable-HTTP-only transport.

### Changed (BREAKING)

- **CLI is now a `typer` app** (`gnomad_link.cli:app`). Server start is always
  `gnomad-link serve …` — the previous bare `gnomad-link --transport …`
  invocation is gone. Commands: `serve` (`--transport {unified,http}` default
  `unified`, `--host`, `--port`, `--mcp-path`, `--log-level`, `--disable-docs`,
  `--dev`), `config [--validate]`, `health [--url]`, `cache stats|clear`,
  `version`.
- **Single console script** `gnomad-link = "gnomad_link.cli:app"`. The
  `gnomad-link-mcp` script and the root `server.py` / `mcp_server.py` entry
  points are deleted.
- **stdio transport removed.** The fleet is Streamable-HTTP-only: `stdio` is
  dropped from `ServerConfig.transport` / `Settings.MCP_TRANSPORT`, the
  `start_stdio_server` path and stdio logging branch are deleted, and the dead
  `gnomad_link/transports/` package is removed.
- **Logging migrated from stdlib to `structlog`** (`gnomad_link/logging_config.py`):
  canonical processor chain (`merge_contextvars → add_log_level →
  TimeStamper(iso) → StackInfoRenderer → format_exc_info → static fields`),
  JSON in production and `ConsoleRenderer` in development (selected by
  `LOG_FORMAT`, default `json`), with `asgi-correlation-id` bound into every
  event. The `TransportAwareFormatter` and `get_*_logger` helpers are removed;
  call sites use `structlog.get_logger(__name__)`. `STDIO_LOG_LEVEL` /
  `MCP_LOG_LEVEL` settings are replaced by `LOG_FORMAT`.

### Added

- CLI tests via `typer.testing.CliRunner` and `tests/unit/test_logging_config.py`
  asserting the canonical JSON event shape and bound `correlation_id`.

## [5.0.0] - 2026-06-15

Adopt the **GeneFoundry Tool-Naming Standard v1** so the server composes cleanly
behind `genefoundry-router` (tools surface as `gnomad_<tool>` at the gateway).

### Changed (BREAKING)

- Renamed the discovery tool `get_gnomad_diagnostics` → **`get_diagnostics`**. The
  embedded `gnomad` source token was redundant under the gateway's `gnomad_`
  namespace prefix (it produced `gnomad_get_gnomad_diagnostics`). The
  gateway-qualified name is now `gnomad_get_diagnostics`. The payload, behaviour,
  and the underlying service method are unchanged; update any direct callers of
  the tool name.
- Renamed the liftover tool `liftover_variant` → **`compute_variant_liftover`**.
  `liftover` is not in the Standard v1 canonical verb set
  (`get|search|list|resolve|find|compare|compute`); the operation is a coordinate
  computation, so it now uses the canonical `compute` verb. The payload and
  behaviour are unchanged.
- Dropped the deprecated `reference_genome` alias on the liftover tool. Use the
  canonical **`source_genome`** parameter instead (the only accepted way to
  declare the build of `source_variant_id`). No deprecation shim is retained.

### Added

- Tool-name compliance test (`tests/unit/test_tool_names.py`): every registered
  tool must match `^[a-z0-9_]{1,50}$`, start with a canonical verb
  (`get|search|list|resolve|find|compare|compute`), and not self-prefix the
  `gnomad` namespace token.
- README documents the canonical gateway **namespace token** `gnomad`.

### Fixed

- Reconciled the package version (`pyproject.toml` was `2.0.0`, `__init__.py` was
  `4.0.0`) to a single `5.0.0`.

## [2.0.0]

Prior release. Unified server providing REST API and MCP interfaces for gnomAD
allele-frequency data (variant/gene/region/coverage/structural/mitochondrial
queries, carrier-frequency computation, ClinVar enrichment, and cross-dataset
comparison).
