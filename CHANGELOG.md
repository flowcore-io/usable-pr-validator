# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.3.4](https://github.com/flowcore-io/usable-pr-validator/compare/v2.3.3...v2.3.4) (2026-12-19)


### Bug Fixes

* allow fresh fallback review for invalid verdict fields ([#70](https://github.com/flowcore-io/usable-pr-validator/issues/70)) ([e2fd3d1](https://github.com/flowcore-io/usable-pr-validator/commit/e2fd3d1a7c69c2861519bb4f66c2f45ac2155dbb))

## [2.3.3](https://github.com/flowcore-io/usable-pr-validator/compare/v2.3.2...v2.3.3) (2026-12-17)


### Bug Fixes

* diagnose incomplete CLI grounding without private context ([8df6c93](https://github.com/flowcore-io/usable-pr-validator/commit/8df6c9301e36b2ea8fa6c5e259eb0db4fd3759da))
* diagnose incomplete CLI grounding without private context ([c4180c1](https://github.com/flowcore-io/usable-pr-validator/commit/c4180c159e9a55cd0b6f528408b8ba6aa8d8dc9f))

## [2.3.2](https://github.com/flowcore-io/usable-pr-validator/compare/v2.3.1...v2.3.2) (2026-12-16)


### Bug Fixes

* accept verified recovery of approved file reads ([7b69425](https://github.com/flowcore-io/usable-pr-validator/commit/7b694254d2dcf9253473cecb9e3587c6fcdd1ff0))
* allow literal bracket paths in structured reviews ([d460864](https://github.com/flowcore-io/usable-pr-validator/commit/d46086448b307eb878e9122d1424a24b61d7e5bc))
* clarify the verified report field contract ([9d9f579](https://github.com/flowcore-io/usable-pr-validator/commit/9d9f579c09d574088ff1bcde3088c089641f5a0c))
* classify grounding denials without exposing private context ([4bec074](https://github.com/flowcore-io/usable-pr-validator/commit/4bec0746b8779800191e111cd51a622c2213cb4e))
* classify private local verifier failures with safe labels ([da7ac1f](https://github.com/flowcore-io/usable-pr-validator/commit/da7ac1fe15ea02ce6a9a988a51fb233611372b48))
* classify rejected tool states without content ([d54d475](https://github.com/flowcore-io/usable-pr-validator/commit/d54d47533d0ee4596d82b96170fe75dc5ffbeb1d))
* classify strict report field failures without private text ([1cc2c9c](https://github.com/flowcore-io/usable-pr-validator/commit/1cc2c9cfdbfbfb00d9f0ace64f334221fefc09fe))
* distinguish content-free structured rejection reasons ([11bd813](https://github.com/flowcore-io/usable-pr-validator/commit/11bd8132648d3d92cb8bd5db02181dde0595c573))
* distinguish rejected path kinds without path disclosure ([2c17def](https://github.com/flowcore-io/usable-pr-validator/commit/2c17def97e35914bad84152502f0b1f0b2451194))
* distinguish text references in grounding diagnostics ([b5b02b8](https://github.com/flowcore-io/usable-pr-validator/commit/b5b02b8e7df4c71e05e0b588eafe7e52f4858ef6))
* exclude denied directory navigation from read evidence ([c0b14f0](https://github.com/flowcore-io/usable-pr-validator/commit/c0b14f0fe95ec3e7ffc5cbf271f2aeb892319048))
* exclude denied missing-path attempts from read evidence ([ec9942a](https://github.com/flowcore-io/usable-pr-validator/commit/ec9942a3e8c4e730bdcc44aadad26f98301310ca))
* identify evidence and grounding rejection boundaries ([1f16b94](https://github.com/flowcore-io/usable-pr-validator/commit/1f16b94811e38d6787bd3119b8862bd1ebd340c5))
* isolate structured reads from untracked worktree files ([a41ba0c](https://github.com/flowcore-io/usable-pr-validator/commit/a41ba0c57550f01bfebdd039487d744202ba30c1))
* preserve workspace routing for deterministic fragment reads ([5767911](https://github.com/flowcore-io/usable-pr-validator/commit/5767911b0d2fac399a867fcd58570a8397a21ccc))
* trace denied grounding reads across private review context ([3798a01](https://github.com/flowcore-io/usable-pr-validator/commit/3798a012a7494e94d6bb1f87607bae07d4471927))
* use configured fallback after eligible context overflow ([5b813cc](https://github.com/flowcore-io/usable-pr-validator/commit/5b813cc5edfce4cd2b1bb38d0a8bc4be21e8a66b))
* verify structured OpenCode reports and restrict review tools ([a2638a6](https://github.com/flowcore-io/usable-pr-validator/commit/a2638a6def04de252a2cb79f6a4b50c862fda1c9))
* verify structured OpenCode reports and restrict review tools ([f4eb98a](https://github.com/flowcore-io/usable-pr-validator/commit/f4eb98a586bf6dc26152f6408dbd0390f3ca30bd))

## [2.3.1](https://github.com/flowcore-io/usable-pr-validator/compare/v2.3.0...v2.3.1) (2026-12-02)


### Bug Fixes

* diagnose rejected verdict fields and restate report contract ([#64](https://github.com/flowcore-io/usable-pr-validator/issues/64)) ([a6e4b0f](https://github.com/flowcore-io/usable-pr-validator/commit/a6e4b0f58cd833e084934bccda662bbde40caf82))

## [2.3.0](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.10...v2.3.0) (2026-12-01)


### Features

* add opt-in encrypted final report diagnostics ([f0ac1be](https://github.com/flowcore-io/usable-pr-validator/commit/f0ac1be6d47fe90de47b55643a9fb6afc610aa10))
* add opt-in encrypted final report diagnostics ([1e39081](https://github.com/flowcore-io/usable-pr-validator/commit/1e39081095278bc7674c67a7580fee6718e0ae97))


### Bug Fixes

* **diagnostics:** :bug: classify opaque provider failures ([#61](https://github.com/flowcore-io/usable-pr-validator/issues/61)) ([299b307](https://github.com/flowcore-io/usable-pr-validator/commit/299b30732dcf003f5661d3379c1960823384ba96))
* preserve configured models and isolate validation output ([#63](https://github.com/flowcore-io/usable-pr-validator/issues/63)) ([48f0d0b](https://github.com/flowcore-io/usable-pr-validator/commit/48f0d0b8ae9214a655c5d3b0e6b1543ec466066a))

## [2.2.10](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.9...v2.2.10) (2026-10-10)


### Bug Fixes

* **ci:** complete comment revalidation context and check release pin freshness ([8c132df](https://github.com/flowcore-io/usable-pr-validator/commit/8c132df4fb321ba3e392bb319aa383d9ea8968e1))
* **ci:** restrict comment revalidation to trusted authors and same-repo PRs ([066e31c](https://github.com/flowcore-io/usable-pr-validator/commit/066e31c1e367342cea8dd8906a71a1ac25fd508e))
* **ci:** restrict comment revalidation to trusted authors and same-repo PRs ([db41e7c](https://github.com/flowcore-io/usable-pr-validator/commit/db41e7cc95962b038e5a66a2627a52d32ece6a68))
* **report:** clarify visibility migration and stabilize default coverage ([62868ad](https://github.com/flowcore-io/usable-pr-validator/commit/62868adcded09f8e0a5a3432ad1431982c371ccb))
* **report:** restore full report as the default publication mode ([9ba9ed0](https://github.com/flowcore-io/usable-pr-validator/commit/9ba9ed02f749dc40afe8e1d067b12e84c509eb7f))
* roll back metadata-only default and harden Usable ID/config handling ([ced2153](https://github.com/flowcore-io/usable-pr-validator/commit/ced215360027bdea57e2a1c50821c49d32c1abac))
* **security:** validate Usable IDs and build MCP config with jq ([1e2705c](https://github.com/flowcore-io/usable-pr-validator/commit/1e2705c590fce1d8c716b4bf68e3eb62fcfbdec3))

## [2.2.9](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.8...v2.2.9) (2026-10-09)


### Bug Fixes

* fetch prompts through current Usable API ([ea24f25](https://github.com/flowcore-io/usable-pr-validator/commit/ea24f250e99b103bd092e7a85728ba53a053cd27))


### Miscellaneous

* integrate current prompt API repair into publication candidate ([f6d50af](https://github.com/flowcore-io/usable-pr-validator/commit/f6d50af80e8705c1e61de0ac49ce9c8962a548cb))
* reconcile confidentiality publication with current main ([41774b6](https://github.com/flowcore-io/usable-pr-validator/commit/41774b65339952fc72f481304d9608b4d089dca0))

## [2.2.8](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.7...v2.2.8) (2026-10-03)


### Bug Fixes

* enforce hard provider deadline ([6e597b6](https://github.com/flowcore-io/usable-pr-validator/commit/6e597b697ee86a356b6e616d25492f12dc4e62ac))
* **prompts:** continue when optional workspace prompt is unavailable ([eb02563](https://github.com/flowcore-io/usable-pr-validator/commit/eb0256339883265d73a23ed4feb1cc73794a2db5))
* **prompts:** continue when optional workspace prompt is unavailable ([dce20ff](https://github.com/flowcore-io/usable-pr-validator/commit/dce20ffd1e5cd32469541fc5fc6e57dfc8e03824))
* **prompts:** keep dynamic fragment logs out of prompts ([9bad114](https://github.com/flowcore-io/usable-pr-validator/commit/9bad1143bc3bd894f53bfae61a5d482188862b90))
* recover bounded incomplete final reports ([83e353b](https://github.com/flowcore-io/usable-pr-validator/commit/83e353bc7db42f9aae62092a92efaae8a89a0a09))
* recover bounded incomplete final reports ([d34db58](https://github.com/flowcore-io/usable-pr-validator/commit/d34db581ba6517e2525f9a9cd709a2a8a98ed724))

## [2.2.7](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.6...v2.2.7) (2026-09-23)


### Bug Fixes

* expose safe structured provider error metadata ([f4ce9f7](https://github.com/flowcore-io/usable-pr-validator/commit/f4ce9f76fec9191520c55ef61b5828207ca207a8))

## [2.2.6](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.5...v2.2.6) (2026-09-23)


### Bug Fixes

* assemble completed assistant reports and normalize safe wrapping ([34b6a79](https://github.com/flowcore-io/usable-pr-validator/commit/34b6a796df89f1b259ba5078675e2e06edd2d65f))
* extract complete final assistant reports ([384d007](https://github.com/flowcore-io/usable-pr-validator/commit/384d007cb57f4d7ef9ca1c6e21e3e1d9fdf20aa4))
* preserve failed reports without fabricated critical findings ([061e4d6](https://github.com/flowcore-io/usable-pr-validator/commit/061e4d6c451ec0f883675367b13ab2f6a57d68b3))

## [2.2.5](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.4...v2.2.5) (2026-09-23)


### Bug Fixes

* close grounding and report publication review gaps ([34c67d5](https://github.com/flowcore-io/usable-pr-validator/commit/34c67d503300d309db32552ce8112284214d0ad6))
* make fragment reads deterministic and reject incomplete grounding ([64cc612](https://github.com/flowcore-io/usable-pr-validator/commit/64cc612431f1aee94b967f0242faf7e09deb958e))
* make fragment reads deterministic and reject incomplete grounding ([5067d94](https://github.com/flowcore-io/usable-pr-validator/commit/5067d9486d1bcaca6e60342391ac3c50c6f38623))

## [2.2.4](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.3...v2.2.4) (2026-09-07)


### Bug Fixes

* **ci:** harden validator release dependencies ([#40](https://github.com/flowcore-io/usable-pr-validator/issues/40)) ([142962c](https://github.com/flowcore-io/usable-pr-validator/commit/142962c00fc71e149d48a2f4869e61cc22791ea9))

## [2.2.3](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.2...v2.2.3) (2026-08-12)


### Bug Fixes

* **ci:** pin the OpenCode installer ([0cf96d3](https://github.com/flowcore-io/usable-pr-validator/commit/0cf96d358c8e65126401f58fdd25c7b2a1abe065))

## [2.2.2](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.1...v2.2.2) (2026-06-10)


### Bug Fixes

* pass prompt via stdin to avoid "Argument list too long" on large PRs ([#35](https://github.com/flowcore-io/usable-pr-validator/issues/35)) ([9618150](https://github.com/flowcore-io/usable-pr-validator/commit/961815053240e71082be8dbb149d6cf5ce9aea62))

## [2.2.1](https://github.com/flowcore-io/usable-pr-validator/compare/v2.2.0...v2.2.1) (2026-05-19)


### Bug Fixes

* Paths in README were wrong ([8a3d171](https://github.com/flowcore-io/usable-pr-validator/commit/8a3d171b3cf571138a8946d06af44bcb3710c619))
* Paths in README were wrong ([6f58789](https://github.com/flowcore-io/usable-pr-validator/commit/6f5878958fa07c1fdc1a33d165bb0b2e8caccadf))

## [2.2.0](https://github.com/flowcore-io/usable-pr-validator/compare/v2.1.2...v2.2.0) (2026-04-26)


### Features

* opencode fallback provider + deleted-file annotation ([#31](https://github.com/flowcore-io/usable-pr-validator/issues/31)) ([d2e86a5](https://github.com/flowcore-io/usable-pr-validator/commit/d2e86a51967ee9c07a8ea37d89a75e71e50f71df))

## [2.1.2](https://github.com/flowcore-io/usable-pr-validator/compare/v2.1.1...v2.1.2) (2026-04-15)


### Bug Fixes

* annotate deleted files + retry on transient upstream errors ([#29](https://github.com/flowcore-io/usable-pr-validator/issues/29)) ([f3e38fe](https://github.com/flowcore-io/usable-pr-validator/commit/f3e38feb3e26b9e0645b5e8a6f32a2b6c09df95c))

## [2.1.1](https://github.com/flowcore-io/usable-pr-validator/compare/v2.1.0...v2.1.1) (2026-02-11)


### Bug Fixes

* update OpenCode CLI installation URL to use the official site ([e5f5c02](https://github.com/flowcore-io/usable-pr-validator/commit/e5f5c0270185bae79ceb8f88d41cfad754bdfbe2))
* update OpenCode CLI installation URL to use the official site ([d3caf38](https://github.com/flowcore-io/usable-pr-validator/commit/d3caf38e43596c4887be586d25ea36c515144bef))

## [2.1.0](https://github.com/flowcore-io/usable-pr-validator/compare/v2.0.4...v2.1.0) (2026-02-11)


### Features

* add opencode-provider input for OpenCode integration and update related scripts ([9367c99](https://github.com/flowcore-io/usable-pr-validator/commit/9367c99c513a94a4ec65a1f40925e016a91515a6))
* enhance documentation for multi-provider support in Usable PR Validator ([013f3ca](https://github.com/flowcore-io/usable-pr-validator/commit/013f3ca511c09b4e1cdacec5596f592ac6b4310d))
* update OpenCode references to use consistent naming and improve documentation ([c852b91](https://github.com/flowcore-io/usable-pr-validator/commit/c852b9132e3d50a3926a4d69660b0573c70ec326))

## [2.0.4](https://github.com/flowcore-io/usable-pr-validator/compare/v2.0.3...v2.0.4) (2026-02-11)


### Bug Fixes

* add model flag to OpenCode CLI command in validation script ([828ea20](https://github.com/flowcore-io/usable-pr-validator/commit/828ea200594479921c540c958643a77aa498eb96))
* add model flag to OpenCode CLI command in validation script ([9e9f308](https://github.com/flowcore-io/usable-pr-validator/commit/9e9f308e1947a4e0ab60c8b14e93fb80383e32f2))

## [2.0.3](https://github.com/flowcore-io/usable-pr-validator/compare/v2.0.2...v2.0.3) (2026-02-10)


### Bug Fixes

* add quiet flag to OpenCode CLI command in validation script ([87d7c6b](https://github.com/flowcore-io/usable-pr-validator/commit/87d7c6b1c55958d330d7655d172b7cd5103813d7))

## [2.0.2](https://github.com/flowcore-io/usable-pr-validator/compare/v2.0.1...v2.0.2) (2026-02-10)


### Bug Fixes

* update OpenCode CLI command to use prompt flag ([9f0305f](https://github.com/flowcore-io/usable-pr-validator/commit/9f0305f3ed55bc4e4d62144a92d7a91ee2343e21))

## [2.0.1](https://github.com/flowcore-io/usable-pr-validator/compare/v2.0.0...v2.0.1) (2026-02-10)


### Bug Fixes

* improve OpenCode CLI installation path handling in setup script ([99e1787](https://github.com/flowcore-io/usable-pr-validator/commit/99e1787bfde6f0b4d41ccc9e589fa8b5e02be7be))
* improve OpenCode CLI installation path handling in setup script ([cc5c43b](https://github.com/flowcore-io/usable-pr-validator/commit/cc5c43b5487f6e102b5597629d6420eabf743698))

## [2.0.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.6.0...v2.0.0) (2026-02-10)


### ⚠ BREAKING CHANGES

* enhance AI provider support and update documentation for OpenCode and Gemini integration

### Features

* enhance AI provider support and update documentation for OpenCode and Gemini integration ([206df6d](https://github.com/flowcore-io/usable-pr-validator/commit/206df6dc5d4a6242bf2b264fcc08a80e5185d932))


### Bug Fixes

* update default provider to OpenCode in setup and validation scripts ([d132742](https://github.com/flowcore-io/usable-pr-validator/commit/d1327426d3bbdd9352ac2092b5c4195e5dfac09a))

## [1.6.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.5.2...v1.6.0) (2025-10-24)


### Features

* **validation:** :sparkles: smart diff summary for scalable PR validation ([473e73b](https://github.com/flowcore-io/usable-pr-validator/commit/473e73b8ba2d60344f818262e1851cced11cb5ec))
* **validation:** add PR validation prompt for Next.js standards ([350b533](https://github.com/flowcore-io/usable-pr-validator/commit/350b53342d2cf42d92bc71bc08328c49b8518905))
* **validation:** add PR validation prompt for Next.js standards ([366afe4](https://github.com/flowcore-io/usable-pr-validator/commit/366afe4dac6c8388de70ab3b8d7c154cf586dc60))


### Bug Fixes

* **fetch-prompt:** improve handling of custom prompt file fallback ([99c6661](https://github.com/flowcore-io/usable-pr-validator/commit/99c66615d503626defaa623a817b7f2739f302c4))
* **scripts:** improve error handling and environment variable exports ([783f9f8](https://github.com/flowcore-io/usable-pr-validator/commit/783f9f82d7bacb5e901a34ccb4c510c2e1437438))
* **validation:** :bug: redirect status messages to stderr in prepare_prompt ([bbbf39c](https://github.com/flowcore-io/usable-pr-validator/commit/bbbf39cd4e9b5b79d2805d79faf2e20767bc04cf))
* **validation:** :bug: separate local declaration and assignment (SC2155) ([e9414bf](https://github.com/flowcore-io/usable-pr-validator/commit/e9414bf380113170b9b24ae66e9a62da6b676582))

## [1.5.2](https://github.com/flowcore-io/usable-pr-validator/compare/v1.5.1...v1.5.2) (2025-10-13)


### Bug Fixes

* test feature branch validation ([9dc3479](https://github.com/flowcore-io/usable-pr-validator/commit/9dc34793b879dd135d4c5238c9bfb1411a426a8b))
* test feature branch validation ([ed7af84](https://github.com/flowcore-io/usable-pr-validator/commit/ed7af84cba79da6c6316bdb60f07a15af6dd4da4))
* **validate.sh:** add a newline at the end of the script for better compatibility ([4246f34](https://github.com/flowcore-io/usable-pr-validator/commit/4246f34409cbf79f589d0e4753e42524487d74cc))
* **validate.sh:** enhance output handling and extraction for Gemini CLI ([2036ab5](https://github.com/flowcore-io/usable-pr-validator/commit/2036ab59c92a5931dd84aad6666416ab0b37b6a8))
* **validate.sh:** improve Gemini CLI output handling and error reporting ([3ef920d](https://github.com/flowcore-io/usable-pr-validator/commit/3ef920d98d7143f6f6db31078cb2c9578e8b5b4a))
* **validate.sh:** simplify Gemini CLI output handling and remove unnecessary complexity ([86871a6](https://github.com/flowcore-io/usable-pr-validator/commit/86871a629b0be807cb5fd1c0460fcbfa48d34661))

## [1.5.1](https://github.com/flowcore-io/usable-pr-validator/compare/v1.5.0...v1.5.1) (2025-10-12)


### Bug Fixes

* **mcp:** :adhesive_bandage: revert incorrect workspace-id header and add MCP debug output ([9e3a09c](https://github.com/flowcore-io/usable-pr-validator/commit/9e3a09ca1cefa766958a3e2a673d1c537cc10fb3))
* **mcp:** :bug: fix MCP workspace context and git pager issues ([67bcf4f](https://github.com/flowcore-io/usable-pr-validator/commit/67bcf4f6e85cd46fa1355b1fb79e26fd00a8df7a))

## [1.5.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.4.0...v1.5.0) (2025-10-12)


### Features

* **scripts:** add fix-tag-and-push script for managing 'latest' tag ([5bfe2f8](https://github.com/flowcore-io/usable-pr-validator/commit/5bfe2f8919167aa0b12fa3fe25c5d57b3e32fdcf))
* **tests:** add diagnostic script for git diff issues and enhance validation output ([51fe80b](https://github.com/flowcore-io/usable-pr-validator/commit/51fe80bf5bf6b76a5403ad994f5e5b12d1822f5b))


### Bug Fixes

* **scripts:** :wrench: fix ShellCheck SC2155 warnings and add tag fix script ([0a79912](https://github.com/flowcore-io/usable-pr-validator/commit/0a79912ed2c3a480358795a4a36347dc39a1b31c))

## [1.4.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.3.0...v1.4.0) (2025-10-10)


### Features

* **action:** :sparkles: add PR diff integration and enhanced validation ([8ad046b](https://github.com/flowcore-io/usable-pr-validator/commit/8ad046b10aec4b07b491f14fe37d53c8742f337a))

## [1.3.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.2.1...v1.3.0) (2025-10-08)


### Features

* **release:** :sparkles: add automatic latest tag update on release ([ef180d3](https://github.com/flowcore-io/usable-pr-validator/commit/ef180d374b3a6d84e1d0999fb1cf78524bd0e6c5))

## [1.2.1](https://github.com/flowcore-io/usable-pr-validator/compare/v1.2.0...v1.2.1) (2025-10-08)


### Bug Fixes

* **workflow:** update release-please action reference from google-github-actions to googleapis for consistency ([80df12c](https://github.com/flowcore-io/usable-pr-validator/commit/80df12c6f5aecbdf72746a4a43ba0fb502540ec0))

## [1.2.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.1.0...v1.2.0) (2025-10-08)


### Features

* **action:** :sparkles: enhance action inputs for dynamic prompt fetching and validation ([21cf10c](https://github.com/flowcore-io/usable-pr-validator/commit/21cf10c07350937b54a76f42cd47d0456b8db867))
* **comment-revalidation:** add support for comment-triggered revalidation and override handling in workflows and scripts ([7860dee](https://github.com/flowcore-io/usable-pr-validator/commit/7860dee10e4792be60a0fbee6d9af2602781d5dc))
* **workflow:** add logic to determine validation base reference for release-please branches ([ebfb323](https://github.com/flowcore-io/usable-pr-validator/commit/ebfb3233738d72f98513b23bc719e7e682c012fb))


### Bug Fixes

* **action:** improve base reference handling in Git fetch logic and update diff commands for better compatibility with branches and tags ([51f5721](https://github.com/flowcore-io/usable-pr-validator/commit/51f57210a329b7632f0f5eddb1c92ef209113ed8))
* **fetch-prompt:** streamline variable declarations and improve readability in fetch functions ([4a1f10c](https://github.com/flowcore-io/usable-pr-validator/commit/4a1f10ce4747976405c76e0e5ae4cc6f67d8712a))
* **scripts:** update shebang to use env for portability and improve error message clarity in fetch-prompt script ([b290c29](https://github.com/flowcore-io/usable-pr-validator/commit/b290c29f78b92ff7a1036199662d55edb41e98b4))
* **validate:** enhance Gemini CLI execution logging and output handling in validation script ([1251ea9](https://github.com/flowcore-io/usable-pr-validator/commit/1251ea9c0e5ad7e5fe68778c109293b820a89d19))
* **workflow:** replace console.log with core.info for improved logging in comment revalidation workflow; add warning for empty MCP system prompt content in fetch-prompt script; enhance logging in validate script for real-time output display ([fc36d88](https://github.com/flowcore-io/usable-pr-validator/commit/fc36d88caa7c8100e1e20cb8cab1e881cf38d27a))

## [1.1.0](https://github.com/flowcore-io/usable-pr-validator/compare/v1.0.0...v1.1.0) (2025-10-06)


### Features

* **action:** :sparkles: add base-ref and head-ref inputs for diff comparison ([ef77323](https://github.com/flowcore-io/usable-pr-validator/commit/ef7732354f5afffb01ef64c43e42dc2860552113))


### Bug Fixes

* **readme:** :memo: add a new line for better readability ([11a5399](https://github.com/flowcore-io/usable-pr-validator/commit/11a5399d4e66822284237bc4066c9b1505f9a6af))
* **readme:** :memo: update Usable PR Validator to use latest version ([4359c42](https://github.com/flowcore-io/usable-pr-validator/commit/4359c42d2fabae977ffb3dae0da39e14a56cdea2))

## 1.0.0 (2025-10-06)


### Features

* **action:** :sparkles: add support for custom artifact naming and comment title ([4e1ffe8](https://github.com/flowcore-io/usable-pr-validator/commit/4e1ffe8c78aa82349790092bb50171c9ab337f92))
* initial implementation of AI-Powered PR Validator ([c99d1ed](https://github.com/flowcore-io/usable-pr-validator/commit/c99d1eddf4cdfaf5612f4363772ef70510e59003))
* **workflow:** :sparkles: enhance integration tests with detailed validation prompts ([4c41292](https://github.com/flowcore-io/usable-pr-validator/commit/4c412927f672c081508f8221c2dce7cd28e158f5))


### Bug Fixes

* **ci:** :bug: add debug information for prompt file validation ([6ab421b](https://github.com/flowcore-io/usable-pr-validator/commit/6ab421b0a7f4d61960f5d24fedcd26f992f4f5d2))
* **ci:** :bug: add debug steps for action and documentation test results ([06bb48c](https://github.com/flowcore-io/usable-pr-validator/commit/06bb48c21155ee04e146d5ef326a5094d7d2df32))
* **ci:** :bug: enhance secret detection regex in workflow ([91f9c92](https://github.com/flowcore-io/usable-pr-validator/commit/91f9c923c19409ba18e791765f0d55e2bee65727))
* **ci:** :bug: enhance validation report extraction with error handling ([7daafe0](https://github.com/flowcore-io/usable-pr-validator/commit/7daafe003d278692cb4394bf55e96f4bb4bd268c))
* **ci:** :bug: enhance validation result parsing and GitHub output handling ([dd62319](https://github.com/flowcore-io/usable-pr-validator/commit/dd62319669371af57d0e47a2829da71362f47fc5))
* **ci:** :bug: improve GITHUB_OUTPUT handling in validation script ([fc855a1](https://github.com/flowcore-io/usable-pr-validator/commit/fc855a135900b5dc6db78d3de6adad10ee8fb45f))
* **ci:** :bug: improve prompt placeholder replacement and add validation checks ([9b33cae](https://github.com/flowcore-io/usable-pr-validator/commit/9b33cae1335f2c65b6295a3a749b030df0a8291e))
* **ci:** :bug: improve secret detection regex in workflow ([6b13c1e](https://github.com/flowcore-io/usable-pr-validator/commit/6b13c1e0c697b1477f659d907d986fd45551f945))
* **ci:** :bug: refine secret detection logic in workflow ([c0a293d](https://github.com/flowcore-io/usable-pr-validator/commit/c0a293db3426a9ee4e12a8dc6bffc523318dcddb))
* **ci:** :bug: update validation script to use heredoc for GitHub output handling ([cd6b0e0](https://github.com/flowcore-io/usable-pr-validator/commit/cd6b0e0f1fc5daf1926238b96d2f36317c9513ab))
* **ci:** exclude echo statements from security check ([5155c60](https://github.com/flowcore-io/usable-pr-validator/commit/5155c6047c097839302a241b1abe0446371ced56))
* **ci:** exclude grep command from security check ([e660a25](https://github.com/flowcore-io/usable-pr-validator/commit/e660a2597e4b4002c10983e8e8487d6b5df53a57))
* **ci:** fix YAML syntax error and security check pattern ([263c43c](https://github.com/flowcore-io/usable-pr-validator/commit/263c43cef55e34e12dbf44c9f1bb8779222b406c))
* **release:** :sparkles: add GitHub token to release-please configuration ([08d7962](https://github.com/flowcore-io/usable-pr-validator/commit/08d79621078ec560b48c7358f87029af19483833))
* **release:** :sparkles: add release-please configuration and manifest files ([cd8be5a](https://github.com/flowcore-io/usable-pr-validator/commit/cd8be5a69df9b5a8519f549dc2ddf444f4c6b683))
* **yaml:** replace template literal with string concatenation ([cb17945](https://github.com/flowcore-io/usable-pr-validator/commit/cb1794568a7436d480bd9fcb45bd32652e6271f8))

## [Unreleased]

### Added
- Initial implementation of Usable PR Validator
- Google Gemini integration via Vertex AI
- Composite GitHub Action with full configuration
- Prompt placeholder replacement system
- Report extraction with multiple fallback strategies
- PR comment posting with update/new/none modes
- Artifact uploading for validation reports
- Retry logic with exponential backoff
- MCP server integration support
- Example prompt templates (basic and MCP)
- Comprehensive documentation

### Security
- Secure secret handling with automatic cleanup
- Base64 decoding of service account keys
- Restrictive file permissions (600) on sensitive files
- No secret logging or exposure

## [1.0.0] - 2025-01-XX

### Added
- First stable release
- Complete feature set as per PRD v1.0
- GitHub Marketplace submission

---

**Legend**:
- `Added` for new features
- `Changed` for changes in existing functionality
- `Deprecated` for soon-to-be removed features
- `Removed` for now removed features
- `Fixed` for any bug fixes
- `Security` for vulnerability fixes
