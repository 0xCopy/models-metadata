# kinfer: the models-metadata grammar on /v1/models

- Upstream: `verdantbloom/kinfer`, tip `a192afe` (main). Deliverable: `models-metadata.patch`.
- PR: https://github.com/verdantbloom/kinfer/pull/1
- Integration point: the `GET /v1/models` and `GET /models` branch of `route()` in
  `src/main/kotlin/kinfer/Server.kt` (`serve` mode, the koboldcpp-compatible HTTP surface).
- Behavior: the listing entry carries `describedby`, one OCI content descriptor for the grammar
  (`mediaType` `text/tab-separated-values`, the table's sha256 and size, its URL). The descriptor is
  then walked against the grammar and every warning is printed to stderr. Nothing throws, nothing is
  removed, and the entry's native members (`id`, `object`, `created`, `owned_by`, `status`,
  `permission`, `root`) are untouched.
- The grammar is embedded in `ModelsMetadata.kt` from `integrations/grammar.v0.paths.tsv`, generated
  by `scripts/grammar.sh` in this repository. Validation is lenient: a key outside the grammar is a
  warning, a wrong type is a warning, and a `null` where a value is expected is a warning.

## Verification

- `kotlinc src/main/kotlin -d /tmp/kinfer-classes` (kotlinc 2.4.20, JRE 25) compiles the whole
  server, including `ModelsMetadata.kt` and the changed route, with warnings only.
- A small driver compiled against `ModelsMetadata.kt`:
  - `check(listOf(describedby()))` → `[]` (the descriptor the server attaches is inside the grammar);
  - `check(listOf(mapOf("mediaType" to "x", "size" to "big", "bogus" to 1)))` →
    `describedby.size: expected integer, got string`, `describedby.bogus: unknown member (not in models-metadata v0)`;
  - `check(null)` → `describedby: null where a value is expected`.
- The patch reverse-applies against the `a192afe` checkout.
- Not run: the full `gradle installDist` build and a live `serve` request (the Gradle install on this
  host is broken, and the server needs a CUDA model to start).

## Reproducing

```sh
git clone git@github.com:jnorthrup/kinfer.git /tmp/kinfer && cd /tmp/kinfer && git checkout a192afe
git apply /path/to/models-metadata.patch
~/.sdkman/candidates/gradle/9.6.1/bin/gradle installDist   # when Gradle is healthy
```
