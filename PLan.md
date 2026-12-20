# Build plan for a full yt-dlp interface

**Status** — Downlink 0.2.0 adds source inspection, multi-output batches, parallel dispatch, watchlists and local media tools to the Linux desktop app. See the [README](README.md) for installation, tested workflows and remaining gaps. The milestones below describe the full target.

Build a local desktop app where someone can paste a link, choose an output and start a download in one screen. The same job can open in an advanced editor with every option supported by the selected yt-dlp version. Users should be able to move between those views without losing settings.

**Proposed platform** — Start on Linux with Python, PySide6 and SQLite. Keep the process runner portable and test Windows and macOS before claiming support there. A desktop app gives direct access to local files, FFmpeg, terminal prompts and system credential storage. This is a design recommendation, open to revision before implementation.

## 1. Define and measure full coverage

Pin the first catalog to [yt-dlp 2026.12.12](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12). I compared its [option declarations](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/yt_dlp/options.py) with its [published option list](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#usage-and-options). Count one registration per parser entry. Several spellings can invoke the same entry, and positive and negative switches can have separate entries.

| Inventory | Entries | Spellings | Required behavior |
| --- | ---: | ---: | --- |
| Public | 250 | 317 | Searchable controls or actions with help, validation and tests |
| Hidden | 42 | 46 | Advanced compatibility controls with version and behavior notes |
| Deprecated callbacks | 31 | 31 | Recognize on import, explain the warning and offer migration where possible |
| **Total** | **323** | **394** | **Every spelling accounted for in the appendix** |

The [deprecated callbacks](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/yt_dlp/__init__.py) issue warnings. Preserve them for faithful import and export without advertising a working feature. Distinguish removed flags, which the selected engine may reject. Never silently delete an option.


### What counts as complete

- **CLI** — All 292 public and hidden entries have a discoverable control or action. Every spelling is searchable. A generic text box alone earns no coverage credit. Use purpose-built editors for complex values and always retain a lossless expression view.
- **Beyond flags** — Track positional inputs, stdin, stdout, interactive prompts, aliases, presets, config precedence, output templates, extractor arguments, compatibility values, plugins, environment settings and Python extension points as separate test suites.
- **Site coverage** — Accept any input supported by the engine, including new extractors and trusted plugins. Discover names and descriptions at runtime. Show site-specific availability after inspection. A complete interface cannot guarantee that every remote site works.
- **Release claim** — Report coverage against a named engine version and operating system. Show untested, unavailable and changed features explicitly. An unknown version gets a compatibility report until its behavior is verified.

## 2. Design the user workflow

### New download

1. **Add sources.** Paste one or many URLs or search terms, drop a text file, open saved info JSON, or load a profile. Allow direct queueing when inspection would be slow or unnecessary.
2. **Inspect.** Show title, uploader, duration or live status, thumbnail, playlist size when known and available tracks. Fetch playlist summaries first and expand selected entries on demand. Allow cancellation and show unknown values honestly.
3. **Choose output.** Offer best available, resolution limit, audio only, subtitles only, metadata only and custom. Show selected streams, expected output, known or estimated size, destination, filename preview and required tools. Distinguish a container change from re-encoding.
4. **Review.** Show active settings, their source, conflicts, possible overwrites and an expandable redacted command. Keep **Inspect**, **Simulate**, **Save supporting files** and **Download** distinct. Label side effects such as writing archives or updating watched status.
5. **Run.** Start immediately or enqueue. Follow individual items through extraction, downloading, merging, conversion and final move. Open resulting files or folders, retry failed items or duplicate the job with changes.

### Main views

| View | Primary interactions |
| --- | --- |
| New download | Source field, preset, destination, preview and primary action. Keep routine work on one screen. |
| Advanced editor | Group navigation, search by task or exact flag, changed-only filter, reset per field, ordered arguments and help for the selected engine. |
| Queue | Active and pending jobs, reorder, limit concurrent jobs, pause dispatch, cancel, resume eligible partials and inspect item errors. |
| History and files | Search by source, status or date, reveal files, rerun a snapshot, clear records independently of media and download archives. |
| Profiles and configs | Save, duplicate, compare, import and export profiles. Review inherited settings, alias expansions and sensitive operations. |
| Engine and tools | Select executable, inspect dependencies, list extractors, manage trusted extensions, check updates and view coverage differences. |

Use one shared job model across all views. Show a summary of advanced settings even in the simple view. Preserve edits when changing presets and ask how to resolve conflicting overrides. Support keyboard-only operation, screen readers, scalable text, high contrast and status descriptions independent of color.

## 3. Map the complete option surface

Numbers refer to registrations in the pinned parser. A feature can appear in more than one view, but it has one underlying definition.

| Upstream group | Public | Hidden | Interface responsibilities |
| --- | ---: | ---: | --- |
| General Options | 33 | 2 | Engine help, version, updates and rollback, error policy, extractor lists and selection, search, configs, plugins, JS runtimes, remote components, playlist depth, live start and scheduled waits, watched status, colors, compatibility switches and aliases. |
| Network Options | 8 | 0 | Connection profile with timeouts, proxy, source address, IP family, available client targets and local file access. |
| Geo-restriction | 2 | 4 | Advanced region settings with separate verification proxy and forwarded address policy. |
| Video Selection | 21 | 7 | Playlist range and step editor, size, date and age limits, filter groups, interactive selection, archive, download limits and stop conditions per input. |
| Download Options | 23 | 5 | Transfer and clip settings for fragments, rate limits, retry policies by failure type, buffers, chunks, random and lazy playlists, HLS, section ranges and external downloaders by protocol. |
| Filesystem Options | 37 | 3 | Batch and saved JSON input, typed destinations and names, portability, collisions, resume, temporary files, timestamps, descriptions, comments, metadata, playlist files, cookie sources and cache management. |
| Thumbnail Options | 4 | 0 | Preview available sizes, save one or all, link to conversion and embedding. |
| Internet Shortcut Options | 4 | 0 | Create native, Windows, macOS or Linux shortcuts alongside output. |
| Verbosity and Simulation Options | 23 | 10 | Run modes, print stages and files, JSON streams, archive writes, progress display, quiet mode, warnings, diagnostics and sensitive debug output. |
| Workarounds | 10 | 2 | Encoding, connection compatibility, custom headers, bidirectional text, request and subtitle delays, randomized waits. |
| Video Format Options | 16 | 5 | Format table and selector, sort rules and reset, stream counts, format checks, free format preference and merge containers. |
| Subtitle Options | 7 | 1 | List human and automatic tracks, select languages with inclusion and exclusion patterns, prioritize formats, link to conversion and embedding. |
| Authentication Options | 14 | 0 | Account and video prompts, two-factor input, netrc sources, TV provider directory and sign-in, client certificates and keys. |
| Post-Processing Options | 37 | 3 | Audio extraction, quality, remux, recode, tool arguments, intermediate files, overwrite rules, embedding, metadata transforms, extended attributes, concatenation, fixes, FFmpeg path, commands, conversion, chapters, cuts and custom processors. |
| SponsorBlock Options | 5 | 0 | Select categories for chapter markers and cuts independently, edit title template, service URL and disable switch. Explain when identifiers go to a third party. |
| Extractor Options | 6 | 0 | Extractor retries, dynamic DASH manifests, HLS discontinuities and repeatable site-specific arguments. |
| **Total** | **250** | **42** | **31 additional deprecated registrations are tracked separately.** |

### Editors for features with their own syntax

| Editor | Required behavior and acceptance example |
| --- | --- |
| [Formats](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#format-selection) | Filter by codec, language, HDR, resolution, FPS, protocol, bitrate and size. Support IDs, grouping, filters, merges, fallbacks, multiple outputs and ordered sorts. Round-trip `bv*[height<=1080]+ba/b[height<=1080]` intact. Resolve choices per playlist entry. |
| Playlist and filters | Support slices, negative indices, steps, date expressions, missing fields, regex, AND inside a filter, OR across repeated filters, break rules and per-video prompts. Explain exclusions. Avoid assuming a known total for lazy lists. |
| [Paths and templates](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#output-template) | Offer field completion, typed paths, temporary folders, nested values, alternate fields, defaults, formatting and escaping. Preview `%(uploader)s/%(title)s [%(id)s].%(ext)s` using real or sample metadata. Flag absolute paths, collisions and invalid names. |
| Timeline and chapters | Select multiple time ranges or chapter patterns, edit exact expressions and distinguish downloading sections, splitting files, removing segments and marking chapters. Explain keyframe accuracy and re-encoding costs. |
| Metadata and processing | Edit ordered parse and replace operations, stage selectors, conversion rules, embedded tracks, postprocessor arguments and custom processors. Preview transformed fields and retain expressions the visual editor cannot represent. |
| [Extractor arguments](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#extractor-arguments) | Generate per-extractor help from the matching documentation. Preserve repeated keys, lists, escaping and unknown plugin values. Test at least two non-YouTube extractors and the generic extractor. |
| Config and aliases | Model main, portable, home, user and system config discovery, explicit paths, encodings and stop rules. Support user aliases with arguments, built-in presets (`mp3`, `aac`, `mp4`, `mkv`, `sleep` in this release) and compatibility switches. Show expansions and detect recursion. |
| Terminal and streams | Handle batch or config stdin, interactive format and filter choices, credential prompts, custom print stages, JSON lines, one JSON document, output files and binary media stdout. Detect conflicting uses of stdin. Preserve exact stdout when requested. |

## 4. Build the engine integration

### Components

- **Desktop UI** — PySide6 views and models. Keep network, parsing and process work off the UI thread. Virtualize long lists and bound log memory.
- **Catalog** — Generate a versioned manifest from the matching parser in an isolated build environment. Cross-check help, README, preset definitions and changelog. Maintain reviewed rules for interactions, dependencies, sensitivity and value grammars that help text cannot describe.
- **Job compiler** — Convert ordered settings into an executable path, argument vector, working directory, environment policy and input/output channels. Keep the display command separate. Pass arguments directly without a shell and put `--` before positional inputs.
- **Runner** — Use a supervised child process per job with asynchronous stream readers and process-tree cancellation. Keep one invocation for a batch when order, archives, concatenation or per-input stopping rules depend on it. Use a terminal adapter for interactive sessions.
- **Storage** — SQLite for profiles, job snapshots, attempts, item status and artifact paths. Store the engine identity and catalog version with each run. Use migrations, atomic transitions and a retention policy. Keep yt-dlp archive files separate from app history.
- **Optional Python worker** — Use a separately versioned environment for [embedding](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#embedding-yt-dlp). Inventory [documented YoutubeDL parameters and public methods](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/yt_dlp/YoutubeDL.py), map CLI equivalents and expose API-only behavior through settings or trusted local extensions. Include custom selectors, filters, loggers, hooks, extractors and postprocessors. Report Python coverage separately. Arbitrary third-party code has no finite control list.

### Data and command fidelity

| Record | Essential fields |
| --- | --- |
| Engine | Resolved path, version, build identity, platform, capabilities, dependency versions and catalog revision |
| Option definition | Stable ID, spellings, group, action, argument count, type, choices, repeat/reset behavior, conflicts, prerequisites, sensitive fields, help, UI route and test IDs |
| Setting occurrence | Definition ID or unknown token, original spelling, ordered value tokens, origin, position and secret reference when applicable |
| Job snapshot | Sources, profile revision, ordered occurrences, engine, run mode, destinations, approved side effects and stream policy |
| Attempt and item | State, timestamps, progress, exit reason, warnings, artifacts and sanitized diagnostic summary |

1. Preserve **inherit**, **enable** and **disable** separately. Do not emit a flag for an inherited default. Keep repeated, additive, reset and multi-argument options in their original order. For example, `--replace-in-metadata` takes three values and `--print-to-file` takes two.
2. In managed mode, begin with isolated configuration, then apply app defaults, profile and job edits. Show how each value was chosen. In native mode, let yt-dlp load its configuration using [upstream precedence](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#configuration). Mark unresolved external effects clearly.
3. Parse imported configs as data. Keep comments, unknown arguments and original order where possible. Show a diff before a lossy conversion. Never run pasted shell syntax. Preserve unknown options for explicit review on a matching engine.
4. Verify round trips by comparing parsed behavior and ordered tokens. A profile containing repeated outputs, a sort reset, a negative switch and a custom template must survive a trip through the simple view unchanged.

### Execution contracts

| Mode | Contract |
| --- | --- |
| Inspect | Use an allowlisted probe with `--ignore-config`, plugins disabled, `--simulate` and `--dump-single-json` for a single item. For large playlists stream `--flat-playlist --dump-json` results in bounded batches. Never inherit arbitrary execution hooks or write actions. Explain when a trusted profile is needed for accurate inspection. |
| Managed download | Use explicit `--no-simulate` for an intended download, `--newline`, `--progress` and tagged `--progress-template` records. Track final paths with `--print` at `after_move`. Use escaped JSON fields, tolerate missing totals and verify final artifacts after processing. |
| Exact CLI behavior | When the user controls print templates, simulation, progress, terminal behavior or media stdout, preserve those settings. Route binary output directly to the chosen sink. Show only reliable status if structured progress is unavailable. |
| Maintenance | Run help, list, update and cache operations as dedicated actions with appropriate input requirements. Prevent engine replacement during active jobs. Re-probe after changes and preserve the previous catalog for history. |

Follow [upstream integration guidance](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#embedding-yt-dlp) for machine-readable output. Keep stdout and stderr separate. Do not infer success from a percentage, a human-readable log line or exit code alone when errors were ignored. Show incomplete evidence as **Finished with warnings** or **Outcome unknown**.

### Queue and recovery

- Normal path — Draft → Inspecting (optional) → Ready → Queued → Running → Processing → Completed. Allow stages to repeat for playlists and skip stages for metadata-only jobs.
- Other outcomes — Waiting for a stream or user input, skipped, partially completed, failed, interrupted and cancelled. Persist item outcomes separately from the parent process.
- Pause queue dispatch immediately. For active transfers, request a graceful stop, preserve partial files and offer restart with continuation where supported. Warn that live and external downloads may have to restart. Escalate cancellation to descendants only after a timeout.
- On restart, reconcile interrupted jobs with existing files, partials and archives before retrying. Prevent simultaneous writes to the same destination or shared archive. Recheck expired sources and changed engine versions. Never repeat a command hook silently.

## 5. Protect local files, accounts and extensions

- **First run** — Resolve the selected executable, verify its version and check [dependencies](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#dependencies), including FFmpeg, FFprobe, EJS, an enabled JS runtime, optional networking backends and external tools. Show the affected features and a repair action for each missing capability.
- **Private data** — Use masked prompts, ephemeral values and optional OS keyring references. Prefer protected input channels over plain process arguments. Keep passwords, tokens, private headers, cookie contents and signed URLs out of logs, exports, crash reports and persistent snapshots. Ask for missing secrets again on retry. Treat diagnostic dumps as sensitive.
- **Trusted code** — Set `YTDLP_NO_PLUGINS=1` during clean discovery and inspection. [Plugins can load on import](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/README.md#plugins). Review plugin directories, configs, external commands, executable paths, remote components and Python extensions before enabling them. No automatic execution from imported profiles.
- **File safety** — Preview destinations and overwrite effects. Warn before writes outside selected roots, local file URL access, cache deletion, insecure connection settings and exporting sensitive debug data. Keep media deletion separate from removing a job.
- **Updates** — Identify whether the engine is managed by the app, the user or a package manager. Expose supported channels and versions, verify managed artifacts against upstream release checks, test before switching and offer rollback. Never overwrite a system-managed installation. Review redistribution licenses before bundling dependencies.

## 6. Deliver in testable milestones

Each milestone builds on the previous one. The first usable download is an intermediate checkpoint. Full coverage requires the remaining milestones.

| Stage | Deliverable | Exit test |
| --- | --- | --- |
| 0. Catalog and fixtures | Version probe, manifest generator, compatibility diff, fixture media and test harness | Reproduce 250 public, 42 hidden and 31 deprecated registrations for the pinned version. Detect a deliberately added flag and a changed argument count. |
| 1. First working download | Desktop shell, inspection, format choice, directory picker, runner, progress and result | Inspect a controlled source, download it, verify its final file with FFprobe, cancel a second job and recover it. |
| 2. Full option editor | Generated controls, search, advanced values, reusable profiles, native configs, aliases, command preview and maintenance actions | Find all 394 spellings. Compile each active entry with valid sample values. Import all deprecated entries with warnings. Verify no lost settings across views. |
| 3. Media workflows | Format builder, playlists, filters, archives, clips, live waits, subtitles, metadata, chapters, SponsorBlock, conversion and sidecar files | Run the workflow suite below and compare selected streams, paths, archive effects and output files against direct CLI runs. |
| 4. Reliability and advanced integration | Durable queue, recovery, authentication prompts, network profiles, terminal and binary streams, trusted plugins and Python worker | Exercise interruption, interactive input, plugin discovery, API-only hooks and sensitive-data tests. Verify no surviving child processes. |
| 5. Release and maintenance | Platform packages, accessibility checks, help, update and rollback flow, coverage report | Pass clean-machine installation and parity tests for every advertised platform and version. Publish known gaps alongside the results. |

### Verification suite

- [ ] **Catalog completeness** — For every registration record a UI route, representative values, expected parsed behavior, test ID and result. Check aliases, negative switches, repeated entries, resets, invalid values and version restrictions. Fail CI on unexplained changes.
- [ ] **Real media** — Serve owned fixtures locally. Test a combined file, separate audio and video, audio extraction, remux, recode, multiple languages, subtitles only, thumbnail and metadata embedding, chapter splitting, range cuts and a mocked SponsorBlock response. Verify streams, timestamps, tags and sidecars.
- [ ] **Collections and live** — Test mixed availability, large lazy playlists, negative indices, archive duplicates, stop conditions, concatenation, scheduled streams, indefinite progress and cancellation. Verify per-item and aggregate outcomes.
- [ ] **Exact behavior** — Compare the GUI with the same binary invoked directly in identical isolated environments. Cover custom templates, Unicode paths, spaces, shell metacharacters, stdin, byte-exact stdout, multiple print stages, simulation, skip-download, explicit config paths and interactive prompts.
- [ ] **Failures and privacy** — Test missing tools, missing formats, unavailable sources, connection failures, disk full, permission errors, cancelled merges, crashes, retries and imported profiles containing commands. Search stored data and exported diagnostics for synthetic secret markers.
- [ ] **Extensions** — Run a controlled extractor and postprocessor plugin, verify disabled mode, exercise Python callbacks and compare the documented API inventory with the implemented mappings. Keep optional live-site smoke tests separate from deterministic release tests.
- [ ] **Upstream changes** — On each release, diff parser entries, aliases, arity, defaults, choices, preset expansions, compatibility values, extractor docs and API parameters. Review the [changelog](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/Changelog.md), update mappings, migrate profiles with a preview and rerun the suite. Block a full-coverage claim while new items are unclassified.

**Implementation checkpoint** — The initial catalog, comparison test and download screen share the job model with the full editor. The [tests](tests/) exercise each option spelling through the form and run selected media workflows. Full behavioral parity remains a release target.

---

## Appendix — Complete registered option inventory

Source — [2026.12.12 parser](https://github.com/yt-dlp/yt-dlp/blob/2026.12.12/yt_dlp/options.py). **P** means public and **H** means hidden. A dot separates registrations. A slash connects spellings for the same registration. The final section lists deprecated callbacks. User-defined aliases are dynamic. The positional separator `--` and special input values such as `-` are tested separately.

### General Options

- **P** `-h` / `--help` · `--version` · `-U` / `--update` · `--no-update` · `--update-to`
- **P** `-i` / `--ignore-errors` · `--no-abort-on-error` · `--abort-on-error` / `--no-ignore-errors` · `--list-extractors` · `--extractor-descriptions`
- **P** `--use-extractors` / `--ies` · `--default-search` · `--ignore-config` / `--no-config` · `--no-config-locations` · `--config-locations`
- **P** `--plugin-dirs` · `--no-plugin-dirs` · `--js-runtimes` · `--no-js-runtimes` · `--remote-components`
- **P** `--no-remote-components` · `--flat-playlist` · `--no-flat-playlist` · `--live-from-start` · `--no-live-from-start`
- **P** `--wait-for-video` · `--no-wait-for-video` · `--mark-watched` · `--no-mark-watched` · `--color`
- **P** `--compat-options` · `--alias` · `-t` / `--preset-alias`
- **H** `--force-generic-extractor` · `--no-colors` / `--no-colours`

### Network Options

- **P** `--proxy` · `--socket-timeout` · `--source-address` · `--impersonate` · `--list-impersonate-targets`
- **P** `-4` / `--force-ipv4` · `-6` / `--force-ipv6` · `--enable-file-urls`

### Geo-restriction

- **P** `--geo-verification-proxy` · `--xff`
- **H** `--geo-bypass` · `--no-geo-bypass` · `--geo-bypass-country` · `--geo-bypass-ip-block`

### Video Selection

- **P** `-I` / `--playlist-items` · `--min-filesize` · `--max-filesize` · `--date` · `--datebefore`
- **P** `--dateafter` · `--match-filters` · `--no-match-filters` · `--break-match-filters` · `--no-break-match-filters`
- **P** `--no-playlist` · `--yes-playlist` · `--age-limit` · `--download-archive` · `--no-download-archive`
- **P** `--max-downloads` · `--break-on-existing` · `--no-break-on-existing` · `--break-per-input` · `--no-break-per-input`
- **P** `--skip-playlist-after-errors`
- **H** `--playlist-start` · `--playlist-end` · `--match-title` · `--reject-title` · `--min-views`
- **H** `--max-views` · `--break-on-reject`

### Download Options

- **P** `-N` / `--concurrent-fragments` · `-r` / `--limit-rate` / `--rate-limit` · `--throttled-rate` · `-R` / `--retries` · `--file-access-retries`
- **P** `--fragment-retries` · `--retry-sleep` · `--skip-unavailable-fragments` / `--no-abort-on-unavailable-fragments` · `--abort-on-unavailable-fragments` / `--no-skip-unavailable-fragments` · `--keep-fragments`
- **P** `--no-keep-fragments` · `--buffer-size` · `--resize-buffer` · `--no-resize-buffer` · `--http-chunk-size`
- **P** `--playlist-random` · `--lazy-playlist` · `--no-lazy-playlist` · `--hls-use-mpegts` · `--no-hls-use-mpegts`
- **P** `--download-sections` · `--downloader` / `--external-downloader` · `--downloader-args` / `--external-downloader-args`
- **H** `--test` · `--playlist-reverse` · `--no-playlist-reverse` · `--hls-prefer-native` · `--hls-prefer-ffmpeg`

### Filesystem Options

- **P** `-a` / `--batch-file` · `--no-batch-file` · `-P` / `--paths` · `-o` / `--output` · `--output-na-placeholder`
- **P** `--restrict-filenames` · `--no-restrict-filenames` · `--windows-filenames` · `--no-windows-filenames` · `--trim-filenames` / `--trim-file-names`
- **P** `-w` / `--no-overwrites` · `--force-overwrites` / `--yes-overwrites` · `--no-force-overwrites` · `-c` / `--continue` · `--no-continue`
- **P** `--part` · `--no-part` · `--mtime` · `--no-mtime` · `--write-description`
- **P** `--no-write-description` · `--write-info-json` · `--no-write-info-json` · `--write-playlist-metafiles` · `--no-write-playlist-metafiles`
- **P** `--clean-info-json` / `--clean-infojson` · `--no-clean-info-json` / `--no-clean-infojson` · `--write-comments` / `--get-comments` · `--no-write-comments` / `--no-get-comments` · `--load-info-json`
- **P** `--cookies` · `--no-cookies` · `--cookies-from-browser` · `--no-cookies-from-browser` · `--cache-dir`
- **P** `--no-cache-dir` · `--rm-cache-dir`
- **H** `--id` · `--autonumber-size` · `--autonumber-start`

### Thumbnail Options

- **P** `--write-thumbnail` · `--no-write-thumbnail` · `--write-all-thumbnails` · `--list-thumbnails`

### Internet Shortcut Options

- **P** `--write-link` · `--write-url-link` · `--write-webloc-link` · `--write-desktop-link`

### Verbosity and Simulation Options

- **P** `-q` / `--quiet` · `--no-quiet` · `--no-warnings` · `-s` / `--simulate` · `--no-simulate`
- **P** `--ignore-no-formats-error` · `--no-ignore-no-formats-error` · `--skip-download` / `--no-download` · `-O` / `--print` · `--print-to-file`
- **P** `-j` / `--dump-json` · `-J` / `--dump-single-json` · `--force-write-archive` / `--force-write-download-archive` / `--force-download-archive` · `--newline` · `--no-progress`
- **P** `--progress` · `--console-title` · `--progress-template` · `--progress-delta` · `-v` / `--verbose`
- **P** `--dump-pages` · `--write-pages` · `--print-traffic`
- **H** `-g` / `--get-url` · `-e` / `--get-title` · `--get-id` · `--get-thumbnail` · `--get-description`
- **H** `--get-duration` · `--get-filename` · `--get-format` · `--print-json` · `--load-pages`

### Workarounds

- **P** `--encoding` · `--legacy-server-connect` · `--no-check-certificates` · `--prefer-insecure` / `--prefer-unsecure` · `--add-headers`
- **P** `--bidi-workaround` · `--sleep-requests` · `--sleep-interval` / `--min-sleep-interval` · `--max-sleep-interval` · `--sleep-subtitles`
- **H** `--user-agent` · `--referer`

### Video Format Options

- **P** `-f` / `--format` · `-S` / `--format-sort` · `--format-sort-reset` · `--format-sort-force` / `--S-force` · `--no-format-sort-force`
- **P** `--video-multistreams` · `--no-video-multistreams` · `--audio-multistreams` · `--no-audio-multistreams` · `--prefer-free-formats`
- **P** `--no-prefer-free-formats` · `--check-formats` · `--check-all-formats` · `--no-check-formats` · `-F` / `--list-formats`
- **P** `--merge-output-format`
- **H** `--all-formats` · `--list-formats-as-table` · `--list-formats-old` / `--no-list-formats-as-table` · `--allow-unplayable-formats` · `--no-allow-unplayable-formats`

### Subtitle Options

- **P** `--write-subs` / `--write-srt` · `--no-write-subs` / `--no-write-srt` · `--write-auto-subs` / `--write-automatic-subs` · `--no-write-auto-subs` / `--no-write-automatic-subs` · `--list-subs`
- **P** `--sub-format` · `--sub-langs` / `--srt-langs`
- **H** `--all-subs`

### Authentication Options

- **P** `-u` / `--username` · `-p` / `--password` · `-2` / `--twofactor` · `-n` / `--netrc` · `--netrc-location`
- **P** `--netrc-cmd` · `--video-password` · `--ap-mso` · `--ap-username` · `--ap-password`
- **P** `--ap-list-mso` · `--client-certificate` · `--client-certificate-key` · `--client-certificate-password`

### Post-Processing Options

- **P** `-x` / `--extract-audio` · `--audio-format` · `--audio-quality` · `--remux-video` · `--recode-video`
- **P** `--postprocessor-args` / `--ppa` · `-k` / `--keep-video` · `--no-keep-video` · `--post-overwrites` · `--no-post-overwrites`
- **P** `--embed-subs` · `--no-embed-subs` · `--embed-thumbnail` · `--no-embed-thumbnail` · `--embed-metadata` / `--add-metadata`
- **P** `--no-embed-metadata` / `--no-add-metadata` · `--embed-chapters` / `--add-chapters` · `--no-embed-chapters` / `--no-add-chapters` · `--embed-info-json` · `--no-embed-info-json`
- **P** `--parse-metadata` · `--replace-in-metadata` · `--xattrs` / `--xattr` · `--concat-playlist` · `--fixup`
- **P** `--ffmpeg-location` · `--exec` · `--no-exec` · `--convert-subs` / `--convert-sub` / `--convert-subtitles` · `--convert-thumbnails`
- **P** `--split-chapters` / `--split-tracks` · `--no-split-chapters` / `--no-split-tracks` · `--remove-chapters` · `--no-remove-chapters` · `--force-keyframes-at-cuts`
- **P** `--no-force-keyframes-at-cuts` · `--use-postprocessor`
- **H** `--metadata-from-title` · `--exec-before-download` · `--no-exec-before-download`

### SponsorBlock Options

- **P** `--sponsorblock-mark` · `--sponsorblock-remove` · `--sponsorblock-chapter-title` · `--no-sponsorblock` · `--sponsorblock-api`

### Extractor Options

- **P** `--extractor-retries` · `--allow-dynamic-mpd` / `--no-ignore-dynamic-mpd` · `--ignore-dynamic-mpd` / `--no-allow-dynamic-mpd` · `--hls-split-discontinuity` · `--no-hls-split-discontinuity`
- **P** `--extractor-args`

### Deprecated registrations

- **Switches** `--xattr-set-filesize` · `--dump-user-agent` · `--youtube-include-dash-manifest` · `--no-youtube-skip-dash-manifest` · `--youtube-skip-dash-manifest`
- **Switches** `--no-youtube-include-dash-manifest` · `--youtube-include-hls-manifest` · `--no-youtube-skip-hls-manifest` · `--youtube-skip-hls-manifest` · `--no-youtube-include-hls-manifest`
- **Switches** `--youtube-print-sig-code` · `--sponskrub` · `--no-sponskrub` · `--sponskrub-cut` · `--no-sponskrub-cut`
- **Switches** `--sponskrub-force` · `--no-sponskrub-force` · `--prefer-avconv` · `--no-prefer-ffmpeg` · `--prefer-ffmpeg`
- **Switches** `--no-prefer-avconv` · `-C` · `--call-home` · `--no-call-home` · `--include-ads`
- **Switches** `--no-include-ads` · `--write-annotations` · `--no-write-annotations`
- **One argument** `--sponskrub-location` · `--sponskrub-args` · `--cn-verification-proxy`
