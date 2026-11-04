# Codex spec: LifePIM App run page, remembered parameters and generated outputs

## Objective and governing principle

Implement a reusable App run page where the user can adjust parameters, run an existing external program, watch its status, inspect generated files and run again. Remember the last submitted parameters independently for each App action.

LifePIM is a wrapper around the user's existing tools. Python programs remain in their original repositories, such as PROCGEN or rawdata. They accept normal CLI arguments, finish writing outputs and exit. They must remain runnable from a terminal without LifePIM. Do not require LifePIM imports, wrappers, result manifests or pasted source code. Do not move generators into LifePIM or create a new tools repository.

Implement this in LifePIM only. A real PROCGEN CLI migration is a separate task. Use a small temporary/test fixture program to verify the integration.

## Starting points: inspect before modifying

Read repository instructions and current code; reconcile this spec with any changes since review. Reuse existing conventions and functionality:

- `src/modules/apps/schema.py`: parameter schema, validation, argument rendering, run records, detached worker, process waiting and logs.
- `src/modules/apps/runner.py`: CLI and worker entry points.
- `src/modules/apps/routes.py`: App editing, action launch/run routes and log downloads.
- `src/modules/apps/templates/apps_edit.html`: Execution Parameters editor.
- `src/modules/apps/templates/apps_run.html`: existing generated parameter form.
- `src/modules/apps/templates/apps_index.html`: latest/recent runs and manual refresh.
- Shared `widgets/action_parameter_fields.html` template: find and reuse.
- Existing Apps runner, task execution and local-security tests.
- `doc/spec_apps_bg_runner.md`, `doc/spec_tab_apps.md`, `doc/tab_apps.md`.

The reviewed worker already waits using `process.wait()` and records Completed/Failed from the exit code. Preserve that background execution model. The current form loads defaults, redirects after launch, and does not provide general output previews. Extend these paths rather than creating another execution engine or using the Data Processes importer framework.

## User experience

Extend the existing action run page into one combined page, styled like the rest of LifePIM. It contains:

1. App/action title and description; links back to App and Edit.
2. Parameter form generated from the existing action schema.
3. Run / Run Again and Reset to Defaults buttons.
4. Selected run status, elapsed/duration, exit code, useful errors and stdout/stderr links.
5. Generated output list with supported previews and download links.
6. Recent runs for this action, with View and Use These Parameters controls.

Opening the page never launches a job. Run submits current edited values. After the first run, the same button may say Run Again; it must submit the current form, not silently reuse an earlier command. Use These Parameters copies a historical run's compatible input values into the form without executing it. Reset to Defaults affects the form only; save defaults as last-used values only if the user subsequently launches them.

After a valid POST, use POST/Redirect/GET to return to this page with its run ID. Refreshing must not rerun a job. Persist validated input values so the redirect restores them. During execution poll a read-only status endpoint approximately every 1–2 seconds; stop at terminal state and when navigating away. Polling updates status/results, never replaces or resets the parameter form. Network errors show a retry message and must not be interpreted as job failure. Provide manual refresh as fallback.

Keep the form editable during a run, but disable starting another run of the same action until it finishes. Enforce the active-run restriction server-side atomically, including concurrent tabs and alternate launch routes. Other actions may run independently. Preserve or provide existing stale-worker recovery so a crashed worker does not permanently block launches; never mislabel an unknown/interrupted run as completed.

Keep a previous successful preview visible while a new run executes, clearly labelled with its run ID/time as a previous result. On failure, do not imply the old image belongs to the failed run. Selecting a historical run does not overwrite current form edits unless Use These Parameters is clicked.

Existing non-generator App launches (URLs, folders, executables) remain compatible. Route parameterised or output-configured actions to this page; offer an explicit Run page link for other actions without removing their simple launch behaviour.

## Remembered parameters

Store last-used user input values in SQLite, keyed by existing owner scope, App ID and action ID. Separate actions must not share values even if their parameter names match. Do not overwrite schema defaults. Store typed JSON, preserving false, zero and intentionally empty optional values.

Save values after validation and acceptance of a run into persistent run history, not after successful completion. A subsequently failed job should still remember its submitted inputs. Invalid submissions retain entered values and errors on the page but do not replace saved values. Editing the form or loading a page does not write preferences. Background task/agent/CLI launches must not overwrite interactive preferences; explicitly identify interactive launches using the existing trigger conventions.

Each run also stores an immutable parameter snapshot, distinct from last-used settings. Capture the resolved command/arguments, working directory and output configuration at launch; editing the App while a run executes must not change the worker's behaviour or reinterpret historical results.

Form loading priority: values from a validation-error response; explicitly selected historical parameters; compatible remembered values; current schema defaults. Drop removed keys; apply defaults to new keys. Revalidate saved values against current types/options. For incompatible values fall back to defaults with a visible explanation; never silently run incompatible historical values. Handle nullable owner identifiers correctly in uniqueness constraints. Apply normal ownership scope on every read/write.

Do not persist runtime-generated output paths as remembered parameters. Do not add secret-input handling as part of this task; preserve existing redaction rules if any exist.

## Generated output configuration

Add an optional Generated Outputs section to the App action editor. Default is no outputs; existing actions require no migration or configuration changes by the user.

Support a small explicit list of expected files, each with a stable key, display label, path template, required flag and preview preference (auto/image/text/download). Do not introduce a product catalogue, workflow DSL, automatic directory crawling or output manifests. Multiple declared files are sufficient for version one; glob discovery can be a later enhancement.

Preferred path mode is a unique per-run output directory below the existing app-runs data root, e.g. `app_runs/<run_id>/outputs/`. Provide reserved runtime substitutions such as `run_id`, `run_dir`, `output_dir` and a named output path. Reuse the existing argument-template syntax and document the exact new placeholder spelling after inspecting its renderer. Do not introduce a second competing parameter syntax. Reject name collisions and unresolved placeholders before spawning a program.

Example concept (not a claim about existing placeholder syntax):

- Executable: the generator environment's `python.exe`.
- Arguments: script/module, width, height, seed and an ordinary `--output` argument.
- Named output `image`: path under this run's output directory, filename `image.png`, required, image preview.
- The `--output` argument resolves to that same named output path.

Allocate the run ID and directory before resolving runtime placeholders. Render each argument correctly for the existing execution mode. For EXECUTABLE actions pass an argument vector without a shell; spaces, Unicode and shell metacharacters in user values must remain literal data. Preserve intentional COMMAND actions and existing semantics. Do not implement raw string concatenation that loses argument boundaries.

Optional compatibility mode: allow an explicitly configured fixed/external file path for programs that cannot accept an output path. Before execution record whether the file exists, its size, nanosecond mtime and content hash when present. After completion require new/changed evidence; an unchanged existing file is not a verified output. This conservative rule may reject an identical rewrite on a filesystem with unchanged timestamps; explain this and recommend unique output paths. Do not delete the user's previous output to force freshness. Prevent overlapping managed runs that resolve to the same fixed destination. External writers remain a documented limitation. Copy a verified fixed output into the run directory so historical previews cannot silently change on a later overwrite.

## Completion and output verification

Normal program contract: accept CLI inputs, save/close files synchronously, wait for any renderer subprocesses it starts, and exit nonzero on failure. No sleeps to guess when files are ready. LifePIM waits for the launched process; it cannot infer completion of arbitrary detached children.

After process exit, verify declared outputs before reporting final success. Required outputs must be regular, readable, nonempty files attributable to this run. Validate supported raster images sufficiently to reject corrupt/partial files, using existing dependencies where practical. Check optional outputs too, but their absence produces warnings rather than failing an otherwise successful job.

- Nonzero exit: Failed, regardless of output existence; keep logs and explicitly labelled partial artifacts if useful.
- Zero exit plus missing/invalid required output: Failed with an output-validation explanation, while retaining exit code 0.
- Zero exit plus verified required outputs: Completed; expose results.
- No output configuration: retain existing exit-code behaviour.

Keep status Running with a verification phase indicator until output handling is finished, or use an existing equivalent lifecycle convention. Store per-output validation results separately from process exit code. Record output path, display name, detected/validated type, size and useful verification details. Handle disappearance after completion with an unavailable message, not a 500 error or a stale replacement.

Preview raster images such as PNG/JPEG/WebP. Show text as escaped, bounded content with a full download link. PDF and other files may initially be download links. Generated HTML/SVG must not execute in LifePIM's origin: download-only is sufficient for version one. Do not render arbitrary output using Jinja `safe`.

Serve files through owner-scoped run/output identifiers, not arbitrary request-supplied filesystem paths. Verify App/action/run relationships, canonical paths and symlink resolution, including when serving after completion. Use unique run URLs to avoid stale browser image caching. Keep configured external destinations distinct from which files may be served. Preserve existing local-only protections and CSRF/Host/Origin policy on all new endpoints; a new login system is out of scope.

## Persistence and compatibility

Use additive, idempotent migrations consistent with the repository. Suggested logical records are action preferences, immutable run input/output snapshots and run output records; choose physical names after inspection. Preserve existing run status values where possible and avoid a broad schema.py refactor unrelated to this feature. Extract focused helpers if necessary for clarity.

Existing rows with no parameter snapshot or output configuration remain viewable. Historical Use These Parameters is unavailable when no snapshot exists. Existing Task/CLI/agent execution and confirmation flags must continue to work. Do not alter scheduled task inputs based on interactive preferences. No generated files, machine-specific paths or preferences belong in the public repository. No automatic artifact cleanup in this change.

## Implementation sequence

1. Inspect current schema, template substitution, ownership/security and runner tests; record any material differences from this spec.
2. Add migrations, remembered interactive values and immutable run snapshots.
3. Extend the run page, POST/Redirect/GET flow, recent-run selection and polling.
4. Add action output configuration, per-run substitutions and verification in the existing worker.
5. Add controlled output serving and image/text previews.
6. Validate the complete workflow and update Apps documentation, including a copyable ordinary CLI example and configuration instructions.

Avoid new infrastructure such as Celery, Redis, a frontend framework or generic plugin discovery. Use existing Flask/Jinja/SQLite and small JavaScript polling.

## Required acceptance tests

Use temporary scripts and directories; no personal PROCGEN setup is required to run tests.

1. A fixture accepts width/height/seed/output arguments, deliberately takes time and writes a valid PNG before exiting. The web request returns promptly, polling reports execution, and preview appears only after verification. The same command works directly in a terminal.
2. Submit parameters, leave the page and restart LifePIM: values are restored. Different actions/owners remain isolated. False/zero/empty values survive. Invalid submissions do not overwrite preferences.
3. A failed run remembers its valid submitted inputs. Task/CLI launches do not replace interactive preferences. Reset and historical parameter loading do not execute anything.
4. Change form values while status polling runs: edits remain intact. Run Again uses the edits. Refresh after POST does not launch again. Concurrent submissions cannot start duplicate active runs for the same action.
5. New/deleted/changed schema fields are reconciled explicitly. Editing action configuration during a run cannot affect that run's frozen command or output expectations.
6. Test executable paths/output paths containing spaces and Unicode, and literal quotes/metacharacters in argument values. Verify the exact argv received by the fixture, including on Windows through applicable platform tests.
7. Nonzero exit, zero exit with missing required file, empty/corrupt image, optional missing file, unchanged fixed output, changed fixed output and disappeared historical output produce the defined statuses/messages. Previous previews never masquerade as new results.
8. Unique output files remain independent across runs; fixed outputs are snapshotted. Declared multi-file outputs are listed correctly. Actions with no outputs still behave as before.
9. Verify ownership checks, App/action/run mismatches, path traversal/symlink escape rejection, escaped text and non-execution of generated HTML/SVG.
10. Run existing relevant Apps/background-worker/task/local-security tests. Manually inspect the page at desktop and narrow widths, including failure and long-running states.

## Definition of done and handover

Deliver the implementation plus tests and documentation. Report changed files, tests actually run, any limitations and exact steps to register one external image generator. Explicitly distinguish LifePIM capabilities from CLI work still needed in PROCGEN/rawdata. Do not claim every PROCGEN generator is now compatible.

The user can configure an ordinary external CLI, edit its parameters in LifePIM, run it without blocking the interface, view verified output, tweak and run again, and return later to the remembered values. The generator remains completely independent of LifePIM.
