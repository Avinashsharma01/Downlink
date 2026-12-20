# Downlink user guide

Downlink lets you choose what to save from a link, track downloads and edit files on your computer. This guide covers **Downlink 0.2.1 for Linux**. The screenshots use example links. Follow along with a video you own or have permission to download.

[Install Downlink](../README.md#install) · [First download](#quick-start) · [Keyboard shortcuts](#keyboard-shortcuts) · [Troubleshooting](#troubleshooting)

| I want to… | Go to |
| --- | --- |
| Save an MP3, subtitles or a thumbnail | [Choose an output](#choose-an-output) |
| Pick a language, save a clip or select playlist entries | [Source studio](#choose-streams-captions-and-clips) |
| Set filenames, limit speed or reuse settings | [Customize and save a profile](#customize-and-save-a-profile) |
| Save both video and audio for several links | [Batch planner](#plan-multiple-outputs) |
| Schedule, reorder, cancel or retry a job | [Queue and history](#queue-and-history) |
| Track new uploads | [Watchlist](#follow-channels-and-playlists) |
| Convert a local file or capture a frame | [Media library](#work-with-existing-media) |
| Import a configuration or use yt-dlp flags | [Advanced options and privacy](#advanced-usage-and-privacy) |

## Quick start

1. Open **Downlink** from your application menu. On the first launch after a Debian installation, allow time for setup to download dependencies.
2. Choose **New download**. Paste one video URL into **Source**. Leave **Download full playlist** unchecked for a single video.
3. Select **Video**. Start with **Best available** and **Automatic**, or try **1080p** and **MP4** as shown below. Preferred quality guides the selection. Actual resolution depends on the source.
4. Click **Browse** beside **Save to** and choose a folder you can write to.
5. Click **Download**. Downlink opens **Queue**. Select your job to see progress and messages under **Activity**.
6. When the job finishes, open **History**, select it and click **Open folder**. To play a recorded video, open **Media library**, select it and click **Play**.

![New download with a single example URL, 1080p preference, MP4 container and a Downloads folder](images/downlink.png)

**Starting another download?** The **Paste** button appends links. To replace the list, press **Ctrl+L** and then **Ctrl+V**. This keeps the output settings. Check **Advanced options** for any clip, playlist or format choices left from the previous job.

## Choose an output

On **New download**, select one output, check the folder, then click **Download**.

| Goal | Settings |
| --- | --- |
| Listen offline | Choose **Audio**, set **Format** to **MP3** and **Audio quality** to **192K**. Use **M4A**, **Opus**, **FLAC** or **WAV** if your player or editor needs another format. |
| Save a separate subtitle file | Choose **Subtitles**, select a language and choose **SRT**. Enable **Include automatic captions** if you also want machine-generated tracks. This mode skips the video. |
| Save the cover image | Choose **Metadata → Thumbnail**. Leave **Comments** at **Video only**. |
| Save details about the source | Choose **Metadata → Info JSON** or **All files** for JSON, description and thumbnail. **Include comments** also requests comments in the JSON when available. |
| Put captions inside a video | Stay in **Video** and follow [the captions steps](#add-captions-to-a-video). |

FFmpeg handles merging, clipping and conversion. Check **Engine & tools** for both `ffmpeg` and `ffprobe` if these tasks fail.

## Choose streams, captions and clips

Paste a link and click **Inspect** or press **Ctrl+I**. **Source studio** loads the available choices. Applying a choice returns you to **New download**. Click **Download** when ready.

### Pick a video and audio track

1. On **Streams**, filter by resolution, codec, language or format ID.
2. Choose a row. If **Audio** says `none`, use **Pair audio** to select a sound track. A row with both video and audio already has sound.
3. Check the estimated transfer size and free space, then click **Use format**. Allow extra space for temporary files.

![Video-only format 137 paired with English audio 140 in Source studio](images/studio.png)

In this example, `137+140` combines a 1080p picture with English audio. Format IDs vary across sources. Inspect one link at a time for precise choices because the selected format applies to every link in the draft.

### Add captions to a video

1. In **Video** mode, open **Inspect → Captions**.
2. Search for a language and check the tracks you want. Availability varies by source.
3. Check **Embed in media when supported** to include the tracks in the video container. Leave it off to save separate files.
4. Click **Use captions**, review the destination and click **Download**.

### Save a 30-second clip

1. Open **Inspect → Clip**. Select a chapter or choose **Custom range**.
2. Set **Start** to `00:00:15` and **End** to `00:00:45`. The end is a position in the original video. It must be within the source duration.
3. For more accurate boundaries, enable **Force keyframes at cuts**. Re-encoding takes longer.
4. Click **Apply clip**, then **Download**. The default clip filename includes the time range.

![Clip settings for the section from 15 seconds through 45 seconds](images/clip.png)

**Combine choices in one visit.** Click **Keep and continue** on each tab you want to include, including the last one. For example, keep **Streams**, then **Clip**, then **Captions**. Check the **Included** list and click **Apply choices**. **Clear** discards the choices held in this dialog.

### Download part of a playlist

1. Paste a single playlist URL and check **Download full playlist** so Downlink treats links that also identify a video as playlists.
2. Open **Inspect → Playlist**. Search by title or uploader and check the entries you want. **Select visible** and **Clear visible** affect the filtered list.
3. Review the total selected, click **Use selection**, then **Download**.

Inspection previews up to 100 entries. If you know the positions, use **Customize → Playlist items** and enter `1,3,5` to choose the first, third and fifth items.

For a specific stream from **one** entry, select that entry at the top of Source studio and click **Load streams** when offered. Applying its stream or clip limits the job to that entry.

## Customize and save a profile

Open **New download → Customize**. For example, give each file a readable name with a unique source ID and limit the transfer rate.

![Customize output with a title and ID filename template and a 2M speed limit](images/customize.png)

1. In **Filename template**, enter `%(title)s [%(id)s].%(ext)s`. Downlink fills in the title, source ID and actual extension.
2. In **Speed limit**, enter `2M` to request about 2 MiB per second. Leave a field empty to omit that setting.
3. Click **Apply settings**. Open **Command** to review the generated arguments.
4. Click **Save profile**, enter a name such as `Travel videos` and confirm.
5. For your next download, paste the new links, open **Profiles**, select the name and click **Apply profile**. Confirm the replacement and check **Save to** before starting.

Profiles keep the output settings and destination. Your current links stay in place when you apply a profile. Remove source-specific format IDs and clip ranges before saving a general-purpose profile. Downlink blocks known private arguments from saved profiles.

## Plan multiple outputs

Use **Download** to process all pasted links together in one job. Use **Batch planner** to give each link its own jobs and track them separately.

1. Paste two different URLs, one per line, or use **Import file** with a UTF-8 text list. Choose **Video** and a destination.
2. Press **Ctrl+B**. Review **Sources**. **New only** skips exact repeats and recognized queue or history matches. Check a skipped link manually if you need another copy.
3. Under **Outputs**, check **Current settings** and **MP3 audio**. Two links × two outputs gives **four jobs**. Additional presets and saved profiles use their own settings.
4. Keep **Separate folders for parallel downloads** checked to create a timestamped batch folder with one subfolder per job. Turn it off if you use a custom filename template or path.
5. Optionally check **Start at** and choose a future local time. Under **On failure**, choose up to three extra attempts. Eligible failed jobs wait ten seconds between attempts.
6. Confirm the job count and click **Add to queue**.

![Batch planner showing a skipped duplicate, two selected links and four jobs](images/batch.png)

A playlist counts as one source per output. Duplicate detection uses saved information and cannot tell whether you moved or deleted a file.

## Queue and history

| Action | What to do |
| --- | --- |
| Change concurrency | In **Queue**, choose **1 at once** through **6 at once**. The default is two. Jobs sharing a folder or archive may run one at a time. |
| Reorder waiting jobs | Select **Pause queue**, choose a waiting row and use **Up** or **Down**. Click **Resume queue** when ready. Running jobs continue during a pause. |
| Start a scheduled job early | Select the scheduled row while the queue is enabled and click **Start now**. It starts when a slot and the destination are available. |
| Stop a job | Select the row and click **Cancel**. A partial file may remain. |
| Retry a job | Open **History → Details** to read the result. Click **Load for retry** if available, review the settings and click **Download** again. Resuming depends on the source and yt-dlp. |
| Find a saved file | Search **History** by source, filename, folder, date or status. Select **Open folder**. |

Keep Downlink open for scheduled batches. Closing it interrupts unfinished jobs. Review them in **History** after restarting. **Clear history** removes finished records and their media library entries. It leaves files, watches and watch archives on disk.

## Follow channels and playlists

**Check now downloads files.** Start with one entry so you can check the result before enabling a schedule.

1. Open **Watchlist → Add watch**. Enter a name and a public channel or playlist URL without tracking parameters or private tokens.
2. Choose a folder, select the preferred output, set **First entries to check** to **1** and leave **Download schedule** at **Manual only**.
3. Click **Save watch**. Select the watch, click **Check now** and open **Queue** to see the job.
4. After checking the result, use **Settings** to increase the limit or select **Hourly**, **Every 6 hours**, **Daily** or **Weekly**.

![A manual watch set to check the first entry and prefer 1080p](images/watch.png)

Downlink checks the first entries in the order supplied by the source. It skips live and upcoming items. Each watch keeps an archive of downloaded items. Changing the output keeps that archive, so previously saved items stay skipped.

Scheduled checks run while Downlink is open and the queue is enabled. An overdue check can run after reopening. Choose **Manual only** to stop recurring checks. **Remove** deletes the watch and keeps its media and archive.

## Work with existing media

Press **Ctrl+4**. Select a recorded file and click **Media tools**, or click **Open local file** to choose a file from your computer. Wait for the stream details to appear.

| Goal | Choose under **Export a copy** | Time fields |
| --- | --- | --- |
| Make a shorter MP4 | **MP4 · H.264 + AAC** | Start `00:00:15`, end `00:00:45` |
| Reduce resolution for sharing | **MP4 · Share at 720p** | Leave both blank for the whole file |
| Extract audio | **MP3 · 192 kbps** | Leave both blank or enter a range |
| Save a still image | **JPEG · Frame at start** | Enter the desired timestamp in **Start** |
| Keep original streams | **MKV · Copy streams** | Cuts follow keyframes |

Click **Export copy** and choose a **new filename** with the correct extension. The original stays in place. **Stop export** can leave an incomplete copy. Use **Refresh** in the library after moving files.

## Advanced usage and privacy

### Add or remove a yt-dlp option

1. Click **Advanced options** or press **Ctrl+,**. Search for `--limit-rate` and double-click the result.
2. Enter `2M` and click **Add option**. If you already set the limit in **Customize**, select it in the applied list and use **Edit** instead.
3. Use **Up**, **Down** or drag to reorder entries. Downlink applies them after the preset. Use **Remove** to drop one entry or **Reset all** to clear the list and turn off native configuration and plugins.
4. Click **Apply options**, then **Command** to review the masked preview. For ordinary media presets, **Simulate** shows the selection in **Queue → Activity** without saving the media.

The editor recognizes 394 option spellings in the bundled yt-dlp version. The 31 deprecated registrations issue warnings. yt-dlp checks the final combination when the job runs.

### Import settings or run a CLI job

- **Advanced options → Import** appends a UTF-8 yt-dlp configuration after confirmation. Shell-style quoting is supported. Comments and formatting are discarded. **Export** writes only the advanced option list.
- **New download → Import file** accepts a text list of links or a saved info JSON file. A JSON import adds `--load-info-json` to the advanced options. Remove it before returning to ordinary links.
- **CLI** uses the selected folder as its working directory and omits media presets and automatic progress formatting. Configure the flags, then click **Run job**. A file input such as `-a -` prompts for a file. Binary output with `-o -` prompts for a new destination. Avoid combining file input with interactive prompts.
- Open **Engine & tools → CLI help** for the bundled engine's reference. Look in **Queue → Activity** for the output.

### Protect your data

Only use configurations and plugins you trust. Native configuration discovery and plugins start disabled. Hooks and external tools can run commands with your permissions, even during simulation.

Downlink normally stores history and profiles in `~/.local/share/Downlink/library.sqlite` and watch archives in the adjacent `archives` folder. Simple jobs can retain URLs. Watch URLs are stored in plain text. Logs stay in memory and masking has limits. Remove private URLs, account details and local paths before sharing screenshots, logs or metadata.

## Keyboard shortcuts

| Shortcut | Action |
| --- | --- |
| **Ctrl+L** | Focus and select all source links |
| **Ctrl+Enter** | Start the job from New download |
| **Ctrl+I** | Open Source studio |
| **Ctrl+B** | Open Batch planner |
| **Ctrl+,** | Edit advanced options |
| **Ctrl+1** / **Ctrl+2** / **Ctrl+3** | New download / Queue / History |
| **Ctrl+4** / **Ctrl+5** | Media library / Watchlist |
| **F1** | Open this online guide in builds with the **Engine & tools → User guide** button |

## Troubleshooting

| Symptom | Try this |
| --- | --- |
| The app does not open after setup | Launch `downlink` in a terminal, or `~/.local/bin/downlink` for a per-user installation. Check the setup message, internet access and Python venv installation. |
| A format is unavailable on the next link | In **Advanced options**, remove the previous `--format` selection and click **Apply options**. Inspect the new link separately. |
| A clip range or playlist selection keeps returning | Remove `--download-sections` or `--playlist-items` in **Advanced options**. Check the filename template and **Download full playlist** too. |
| A video has no sound | Inspect **Streams** and choose a row with audio or pair a sound track. Check FFmpeg in **Engine & tools**. |
| No subtitles were saved | Inspect **Captions** to see what the source offers. Check the language and try automatic captions if available. |
| A job says **Waiting for files** | Let the current job finish or choose separate destinations in the next batch. |
| A finished job has no media file | Review **History → Details**. Simulation, metadata and subtitle jobs can finish without a video. A watch may have no new entries. |
| **Load for retry** is disabled | Re-enter the link and settings. Jobs with private URLs or advanced settings can lose their retry data when the app closes. |
| A source stops working | Check **History → Details** and **Engine & tools**. Some sites require Node.js or Deno. Check for a [new Downlink release](https://github.com/Avinashsharma01/Downlink/releases/latest) because Downlink uses its own yt-dlp package. |

Still stuck? [Report an issue](https://github.com/Avinashsharma01/Downlink/issues/new/choose) with your Linux distribution, Downlink version, installation method and steps to reproduce. For sensitive reports, follow the [security policy](../SECURITY.md).

[Back to the top](#downlink-user-guide) · [Update or uninstall](../README.md#update-or-remove)
