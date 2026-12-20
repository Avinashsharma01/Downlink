# Downlink user guide

[Installation](../README.md#install) · [Quick start](#quick-start) · [Advanced usage and privacy](#advanced-usage-and-privacy)

## Choose streams, captions and clips

![Source Studio with sample stream metadata](images/studio.png)

Open **Inspect** or press **Ctrl+I**. Source Studio previews up to 100 entries. Filter streams by type or search for an ID, codec, language or resolution. Select a video-only stream to choose an audio track. Transfer estimates include the selected pair and use file size or bitrate when available. They exclude temporary processing space and may differ from the final file size.

Use **Clip** to select a chapter or enter start and end times. Enable keyframe creation for more precise cuts. Use **Captions** to choose human or automatic tracks. To combine settings, click **Keep and continue** on each tab you want, then **Apply choices**. The draft's Advanced options show the resulting arguments. A single choice can be applied directly.

For one playlist, search titles and uploaders, check the entries and apply the selection. **Load streams** requests the chosen entry through the original playlist. Choosing its stream or clip narrows the job to that entry. When inspecting multiple independent links, format choices apply to the entire draft. IDs can vary by source.

## Plan multiple outputs

![Batch planner showing two sample sources, a duplicate and two outputs](images/batch.png)

Paste or drop URLs, import a text list or load saved info JSON. Open **Batch planner** with **Ctrl+B** for pasted links. Select any combination of current settings, MP3, info JSON and stored profiles. Two links and three outputs produce six separate jobs. Each output uses its own settings. A playlist remains one job per output so playlist-level options stay together.

- Exact duplicate links are unchecked by default, including matches in the queue or known single-source history with recorded files. **All** includes them again. History matching depends on retained source data and does not prove the file still exists.
- Separate folders create a timestamped batch directory and a numbered subfolder per output. Disable this for custom paths or filename templates. Overlapping destinations, CLI work, archives and sensitive operations run separately.
- The queue starts with two slots. Choose one to six and select any job to see its activity. Pausing holds new starts. Cancel affects the selected job. Job-level retries are opt-in, wait ten seconds and exclude shared or custom operations. They supplement the engine's own retry settings.
- Schedule a one-time batch in local time. Keep the app open. Quitting marks unfinished jobs interrupted on next launch. These batches do not automatically resume.

## Follow channels and playlists

**Watchlist** (Ctrl+5) saves a public URL, output, folder and check limit. Manual mode is the default. **Check now** downloads unseen entries from the first 1–100 positions in source order. The initial check can download the entire chosen window. Each watch has an independent yt-dlp archive. Changing the format retains the archive.

Hourly, six-hour, daily and weekly checks are opt-in. They run while the app is open and dispatch is enabled. An overdue watch can run after reopening. No background service is installed. The saved URL is stored in plain text, so use public URLs without secrets. Removing a watch leaves media and its archive intact.

## Work with existing media

**Media library** (Ctrl+4) lists file paths recorded for managed downloads and local exports. Filter by type or find missing files. Play media with the system player, reveal a folder, or open **Media tools** for stream details and FFmpeg export. **Open local file** works without a prior download.

Export a clip, H.264 video, smaller 720p video, MKV stream copy, MP3, M4A, FLAC, WAV or JPEG frame. Each export requires a new filename. Stopping FFmpeg may leave a partial copy. Clearing history removes library records and leaves the files on disk.

## Quick start

1. Paste links one per line, import a text batch or choose an info JSON file. Enable playlist mode for links that point to both a video and a playlist.
2. **Inspect** requests metadata and displays up to 100 entries, formats and subtitle languages. Picking a format applies the selector to the whole job. Different playlist entries can have different formats.
3. Choose Video, Audio, Subtitles or Metadata and a destination. Preferred resolution is a sorting preference. Use **Customize** for strict format expressions, time ranges, filters, playlist positions, output names and embedding.
4. **Advanced options** searches all 394 spellings in the 2026.12.12 parser. Double-click an entry to configure it. Drag applied entries to reorder them. The 31 deprecated registrations only produce warnings. The editor handles syntax and basic types. yt-dlp validates the final combination.
5. **Command** shows a masked POSIX preview. **Simulate** asks yt-dlp to simulate and print the selection. Account changes, commands and other explicitly requested actions may still occur. **Download** keeps all input links in one job. Use the batch planner to split them into parallel jobs.
6. Pause dispatch to reorder waiting jobs. Cancel stops the active job. **History → Load for retry** restores settings for review. Start again to resume when yt-dlp and the source permit it. Clear history to forget records without deleting media.
7. Save settings as a profile for use with other sources. Profiles exclude links and block known private options. Config import accepts UTF-8 flag lists with shell-style quoting. It removes comments and rejects unrecognized options without modifying the current list. Export writes only the advanced option list.

## Advanced usage and privacy

- CLI mode omits media presets and automatic progress formatting. Use Advanced options to build the job. The selected folder is the working directory. The runner accepts interactive format and filter replies and masked password prompts. Explicit stdin sources such as `-a -` prompt for a file. Explicit `-o -` prompts for a new binary output file. Avoid combining stdin data with prompts.
- Configuration discovery and plugins are off by default. Enable them separately in Advanced options only for trusted local content. Review imported settings before use. Hooks, plugins, executable paths and external tools can run code with your user permissions. The runner is not a sandbox.
- SQLite lives in the Qt app data directory, normally `~/.local/share/Downlink/library.sqlite` on Linux. It stores profiles, host names, destination paths, recorded output paths and job status. Simple job snapshots can include plain HTTP(S) URLs. Jobs with query strings, credentials or advanced settings can be reloaded only in the same session. Interrupted jobs never auto-run on restart. Saved watches have independent recurring schedules. Their archives are kept alongside the database in the archives directory.
- Job logs are bounded, kept in memory and filtered for known private values. Treat diagnostics and generated metadata as sensitive. Redaction cannot recognize every site-specific secret. External tools and files written by yt-dlp have separate privacy behavior.
- Engine & tools displays detected dependencies and runs lookup commands. Update the pinned version in pyproject.toml and regenerate the lock file when upgrading. yt-dlp's self-update options are subject to package-install restrictions.
