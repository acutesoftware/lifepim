# Notes

LifePIM Notes are markdown files on disk with metadata stored in SQLite.

## Overview

The Notes tab lists markdown files that have been imported into the `lp_notes` table. The database stores metadata only:

- `file_name`
- `path`
- `folder_id`
- `size`
- `title`
- `color`
- `date_created`
- `date_modified`
- `area`
- `important`
- `source_note_id`

The note body remains in the `.md` file on disk. Viewing or editing a note reads/writes the markdown file directly.

### View Notes

Open the Notes tab from the top navigation.

Use the left area/sidebar tabs to filter notes by saved `lp_notes.area` metadata. Use the Folders section inside the Notes view to drill into subfolders under the current notes root or current area folder.

The Notes list header includes:

- `View as`: Table, List, Grid, Preview, or Names only.
- `Sort by`: filename/title, size, color, area, date created, date modified, or folder, with ascending/descending direction.
- `New Note`.
- Note count and selected-count toolbar.
- `Selected` bulk-action menu, enabled after selecting one or more notes.
- `...` menu with `Import Folder`.

Bulk actions available for selected notes:

- Link selected note records to another LifePIM record.
- Delete selected notes.
- Move selected notes to an Area.
- Set selected note colors.

Current list views:

| View | Behavior |
| --- | --- |
| Table | Columns: checkbox, filename, color, area, size, date created, date modified, controls. |
| List | One row per note with checkbox, color dot, filename, and folder path. |
| Grid | Card layout using saved note color and text preview. |
| Preview | Card layout using rendered markdown preview. |
| Names only | Compact filename list. |

The Folders panel is included above the list when a specific area is selected. It combines explicit area folder rules with detected note folders from the matching notes. The separate Subfolders panel is a navigation aid for drilling through child folders under the current folder filter.

The main body is paginated.

### Folders Panel

The `Folders` panel appears on selected area views such as:

```text
/notes/table?area=food
```

It has two kinds of rows.

| Row type | Source | Meaning |
| --- | --- | --- |
| Explicit folder rule | `lp_area_folders` | A saved area-to-folder rule used by new-note defaults, sync, import/materialization, and area mapping maintenance. |
| Detected from notes | `lp_notes.path` | A real folder already represented by notes in the selected area. This row is derived from note metadata and is not a saved folder rule. |

This distinction matters because an area can have accurate note results even when it has no explicit folder rules. For example, if three notes have `lp_notes.area = food` and all three live in:

```text
N:\duncan\LifePIM_Data\DATA\notes\50-Fun\Food
```

then the Food area list is accurate from saved note metadata. The `Folders` panel should still show that folder as `Detected from notes` so it can be viewed or synced.

Folder panel actions:

| Action | Explicit folder rule | Detected from notes |
| --- | --- | --- |
| `Add` | Adds a new saved folder rule for the selected area. | Not applicable. |
| `Sync` | Syncs that saved area folder rule. | Syncs that detected folder through the scoped Notes sync route. |
| `Open` | Opens the saved folder in the operating system. | Not shown. |
| `View` | The path itself is shown as text. | Opens the Notes list filtered to that folder. |
| `Set Default` | Makes a non-default saved folder the write/default folder. | Not shown because detected rows are not saved rules. |
| `Disable` / `Enable` | Toggles the saved folder rule. | Not shown. |
| `Remove` | Removes the saved folder rule. | Not shown. |
| `Remove from Area` | Not shown. | Clears this Area from the indexed notes in that exact folder. It does not delete note records or Markdown files. |

When detected folders are present, the `Detected folder actions` menu also provides
`Remove all detected folders`. This clears the current Area assignment from notes in
every detected folder while leaving explicitly linked folders untouched. Cleared notes
appear under `Unmapped`. A later sync does not restore an old legacy `folder:` value,
although an explicit modern `area:` value in a Markdown file remains authoritative.

An Area can have multiple folder rules: one enabled `Default` write folder and any
number of `Included`, `Archive`, or `Output` folders. Different Areas can each use
different folders. Avoid linking the same physical folder to several Areas because a
note has only one materialized Area assignment.

When no explicit folder rules and no detected note folders exist for the selected area, the panel shows:

```text
No folders linked to this area.
```

### Folder Sync

LifePIM Notes are markdown files on disk, so files may also be changed outside LifePIM in tools such as VS Code, Emacs, Obsidian, Explorer, or command-line scripts.

LifePIM keeps a small folder index in SQLite in `lp_note_folders`. The index stores known Notes folders, their parent/child relationships, and each folder's last observed filesystem modification timestamp.

When a Notes list, grid, table, or preview is opened with a selected area or folder, LifePIM runs a lightweight folder check for the visible Notes folder paths only:

```text
resolve the selected area/folder to a Notes root
load known folders for that visible path from SQLite
stat() that folder path
if the folder timestamp is unchanged, do nothing
if the folder timestamp changed, scan that one folder
```

This means the normal unchanged case should be cheap. LifePIM does not recursively scan every note file each time the Notes tab opens, and it does not treat unrelated area folders such as media or development folders as Notes sync roots.

The first run after the folder index is created is different. If `lp_note_folders` has no row for the visible Notes folder yet, LifePIM performs an initial recursive scan for that selected folder so it can learn the folder tree. After that, routine checks only scan folders whose directory timestamp changed.

Recognized Notes roots include both the shared Notes tree and per-user LAN Notes trees:

```text
...\DATA\notes
...\DATA\lan_users\<user>\notes
```

When a changed folder is scanned, LifePIM reconciles the immediate contents of that folder:

- new `.md` files are added to `lp_notes`
- renamed files in the same folder are detected conservatively and the existing note row is preserved where possible
- confirmed deleted files are removed from `lp_notes` and the note content search cache
- new subfolders are discovered and indexed recursively once
- deleted subfolders are marked missing in `lp_note_folders`

Example:

```text
N:\duncan\LifePIM_Data\DATA\notes\50-Fun
```

If you create this file outside LifePIM:

```text
N:\duncan\LifePIM_Data\DATA\notes\50-Fun\board-game-ideas.md
```

then the `50-Fun` folder timestamp should change. The next time Notes checks folders, LifePIM scans `50-Fun`, adds `board-game-ideas.md` to `lp_notes`, and the note appears in the Notes list for that folder/area.

If you create a whole new subtree outside LifePIM:

```text
N:\duncan\LifePIM_Data\DATA\notes\40-Dev\42-HOWTO
    blender.md
    python\
        sqlite.md
```

then the parent folder is detected as changed. LifePIM discovers the new subtree once, indexes the new folders, and imports the markdown files in those folders.

External edits to the contents of an existing `.md` file do not always change the containing folder timestamp. That is acceptable: opening the note still reads the current file from disk. Folder sync is mainly for structural changes such as new, renamed, moved, or deleted files and folders.

### Full Notes Sync

Use the Notes list sync button to reconcile the current Notes scope from the filesystem. The button label depends on the current filter:

```text
Notes tab with no area/folder filter -> Full Sync
Notes tab with an area, folder, or template filter -> Sync
```

In a filtered view, `Sync` only scans folders for the selected scope. For example, if the `Food` area currently has notes in one Food folder, `Sync` scans that Food folder rather than every configured Notes root.

Use Full Sync when you want LifePIM to rebuild/reconcile all configured Notes roots from the filesystem. It is also available from settings:

```text
Admin -> Settings -> Notes -> Sync notes
```

Full Sync is deliberately more expensive than the automatic folder check. It recursively walks the configured Notes roots, refreshes `lp_note_folders`, and reconciles markdown files with `lp_notes`.

Use Full Sync when:

- the folder index may be stale
- a large external move/rename happened
- timestamps were preserved by a copy/restore tool
- a network drive was unavailable during a previous check
- you want an authoritative repair pass

Full Sync is idempotent and safe to run repeatedly. It adds and updates note rows and removes confirmed missing-on-disk rows within the scanned scope. Directory scan failures abort reconciliation; file access errors do not authorize deletion. Source files are never deleted by sync.

### Notebooks and Books

Use `View as: Notebooks` to group existing notes into ordered collections without copying, moving, or rewriting the source markdown files.

The default Notebooks screen shows:

- a full-width Notebooks toolbar with status and type filters
- a compact create-notebook form in that toolbar
- a full-width Notebook List library of book-style notebook covers when no notebook is selected

Opening a notebook or book shows a compact read-only metadata header at the top. The header shows the collection name, type, description, linked areas, and linked projects. It is intentionally small so the working controls and chapter/note list remain immediately available.

Use `Edit` to change notebook metadata. Edit mode exposes:

- name
- type: `Notebook` or `Book`
- description
- book cover background colour
- book cover image, from generated presets or a browsed local image
- book cover style
- book cover font
- area checkboxes
- project checkboxes

Click `Save` to store those metadata changes and return to the compact read-only view. Click `Cancel` to leave metadata unchanged.

Notebook contents are managed separately from metadata:

- `Add Heading` adds an ordered heading/chapter marker.
- `Add Divider` adds a visual divider.
- The right-hand `Available Notes` panel adds existing notes into the notebook.
- `Open` opens the source note for that row.
- Up/down controls reorder rows.
- `Remove` removes the row from the notebook only; it does not delete the source note.
- `Read` shows readable note entries together in notebook order.

`Available Notes` only offers notes whose markdown source file exists on disk. This prevents stale `lp_notes` rows from being added after a file has been renamed, moved, or deleted outside LifePIM. If a browser already has an old Available Notes form open and that file no longer exists, LifePIM rejects the add action and asks you to sync the folder.

When a note file is renamed outside LifePIM and the containing folder is synced, LifePIM tries to preserve the existing note ID for a conservative same-folder rename. The rename check only applies when a folder has exactly one missing markdown file and one new markdown file with the same recorded size. Broader changes are treated as new files plus removal of the missing old rows, so the folder list matches disk. These replacements receive new note IDs.

`Notebook` and `Book` use the same underlying collection model and controls. The difference is intent and filtering:

- A `Notebook` is a flexible working collection for research, planning, project notes, or topic grouping.
- A `Book` is for a more deliberately ordered long-form structure, such as chapters, sections, drafts, or a manuscript-like collection.

The type can be changed later from `Edit`, and the type filter can show only notebooks, only books, or both.

`Archive` changes the collection status to archived. Archived notebooks/books are hidden from the default `Active` list, but the collection, ordering, headings, and linked note entries remain in the database. Source notes are not deleted. Use the status filter `All` to show archived collections, then use `Restore` to return an archived notebook/book to the active list.

`Delete` removes the notebook/book collection and its collection rows. It does not delete the source notes on disk or the note records in `lp_notes`.

### View a Single Note

Once the user clicks on a note the Note View screen is shown : 

The note view header shows the filename, breadcrumb navigation, and controls:

- `View as`: Text, Markdown, Hex, Sample, or Metadata.
- `Edit`.
- `Open Folder`.
- Color dot and color selector.
- `Rename`.
- Area selector.
- `Assign Area`, which changes the saved note metadata without moving the file.
- `Move File`, which moves the markdown file to the selected Area's default folder.
- `Convert to HOWTO`.
- `Delete this file`, which moves the file to the notes `deleted` folder and removes the DB row.

The note view also includes project assignment and a links drawer for note links.

View modes:

| Mode | Behavior |
| --- | --- |
| Text | Shows the note body as plain text. |
| Markdown | Renders markdown, including LifePIM `[img]...[/img]` tags. |
| Hex | Shows a hex/ascii dump. |
| Sample | Shows the first and last configured number of lines. |
| Metadata | Shows database metadata from `lp_notes`. |

#### Image sizing in Markdown

Images normally render at their natural size and shrink when necessary to stay
inside the note. The **Browse image** button asks whether each selected image
should instead fit the full width of the note.

Use an HTML image tag without the `fit-to-screen` class for natural size:

```html
<img src="00-META/08-Attachments/photo.jpg" alt="Photo">
```

Add `class="fit-to-screen"` to expand the image to the full note width:

```html
<img src="00-META/08-Attachments/photo.jpg" alt="Photo" class="fit-to-screen">
```

To switch between the two methods, add or remove only the
`class="fit-to-screen"` text. To request a particular width, use the `width`
attribute; the image will still shrink on a narrower screen:

```html
<img src="00-META/08-Attachments/photo.jpg" alt="Photo" width="400">
```

Standard Markdown images such as `![Photo](photo.jpg)`, LifePIM
`[img]photo.jpg[/img]` tags, and Obsidian `![[photo.jpg]]` embeds use natural
size and remain capped at the note width.

### New Note from Webpage

Choose **Add Note → From Webpage**, paste an HTTP/HTTPS URL, choose a method, and click **Fetch Page**.
Local websites (including localhost and NAS addresses) are supported.

- **Auto** tries Reader / Article Extract, then Rendered Page, then Web Archive, stopping after the first success.
- **Reader / Article Extract** extracts readable Markdown without launching a browser.
- **Rendered Page** runs JavaScript in a temporary headless Chromium session, then extracts readable Markdown.
- **Web Archive** uses SingleFile to preserve a standalone HTML snapshot and also creates Markdown. If readable extraction fails, the Markdown explains that the archive is available.

Recipe pages with published schema.org Recipe data retain their ingredients and ordered method steps, including steps hidden behind a “Read more” presentation. This works with any extraction method and does not depend on website-specific selectors. Separate article text, such as cooking tips, is retained when the article extractor returns it.

An explicit method selection runs only that method. The fetch status and failure message identify the selected method. Some sites refuse automated Chromium requests with HTTP 401/403 even when Reader or Web Archive works; that refusal is reported without silently changing methods.

While fetching, the page shows an indeterminate progress bar and elapsed seconds, and disables the fetch controls until a response arrives. The browser tab's own loading spinner does not track this background request. The fetch script has a versioned URL so a new deployment does not reuse an older cached script. If the server returns an unexpected HTML response or stops responding, the page shows an error and restores the controls.

Web Archive waits for document loading rather than an idle network, and uses normal Chromium processes on Windows. Navigation and capture have separate time limits within the overall 75-second process limit. Embedded frames and automatic scrolling to load deferred images are omitted to avoid hanging on advertising or continuously loading resources; the preview reports this limitation. Article image preservation for the Markdown note remains a separate save step.

The preview uses the existing Notes Markdown editor. Edit the title and content, then press **Save**.
Typing or leaving the editor field does not save a webpage preview. **Cancel** discards it without creating a Note, Place, or final files.
Previews expire after one hour or an application restart; keep the preview open until saved.

Set **Admin → Settings → General → Default Area** before saving. That Area must have an enabled default Notes folder in its Folders panel.
Webpage notes use this general default even when another Area is selected in the sidebar. Missing configuration produces an error and leaves the preview available for retry.

Saved filenames use `web_snip_<site>_<descriptive_title>_<yyyymmdd>.md`; repeated clips use `_02`, `_03`, etc.
The Markdown contains a readable Source/Captured footer and remains a normal file without application YAML front matter.
Extracted article images are downloaded where practical into a sibling `<note_stem>.assets` directory and referenced relatively.
Tracking pixels and small images are skipped, and failed image downloads retain the original reference with a warning.
Downloads have size, count, and time limits.

Web Archive also writes `<note_stem>.archive.html` beside the note, linked from the Markdown.
Archives opened through Notes use a browser sandbox so archived scripts cannot run with LifePIM's origin.
The standalone archive file remains usable directly from disk.

Save creates or reuses an Internet Place (`lp_places.place_type = url`) for the supplied URL and adds an existing generic `lp_links` Note-to-Place relationship.
URL comparison preserves query parameters and path case, while ignoring hostname case, fragments and a trailing slash.
Existing Place titles are retained unless blank. Capture provenance is stored in the normal note row's `capture_metadata` JSON column.
The Note, Place, and relationship are saved in one SQLite transaction; failed saves remove newly created files and retain the preview for retry.

Reader dependencies are in the root `requirements.txt`. Optional rendering setup:

```powershell
.venv/Scripts/python.exe -m pip install playwright
.venv/Scripts/python.exe -m playwright install chromium
```

For archiving, install the official [SingleFile CLI](https://github.com/gildas-lormeau/single-file-cli).
Put its standalone executable on PATH or beside the virtual environment's Python executable (Windows: `.venv/Scripts/single-file.exe`).
An npm installation is also supported; Windows shims are resolved to the Node entry point without passing URLs through a shell.
SingleFile can use the Playwright Chromium installation or discover system Chrome.
Missing optional support is reported only when requested, and does not prevent ordinary Notes or Reader extraction from working.

Automated coverage uses local HTML and mocked failures. To also run the actual Chromium and browser UI tests:

```powershell
$env:LIFEPIM_TEST_BROWSER = '1'
.venv/Scripts/python.exe -m unittest discover -s tests -p test_notes_webclip.py
```

### Add Notes

New notes can be created from the Notes UI. The app writes a new `.md` file into the selected area's default notes folder and inserts a matching row into `lp_notes`.

The selected area normally needs a default folder configured in `lp_area_folders`. The new note picker uses `/notes/api/new-note-options` to find the default folder and any additional enabled folders for the selected area. If area folder mapping is not in use, the user notes root can be used as a fallback.

New note creation writes the markdown body only, populates `lp_notes.path`, `lp_notes.folder_id`, `lp_notes.area`, `lp_notes.color`, and file size/date metadata, then opens the new note.

### Edit Notes

Open a note and click `Edit`.

Saving a note updates the markdown file on disk. The app also updates the note metadata in `lp_notes`, including:

- `size`
- `date_modified`
- `rec_extract_date`
- database-backed fields such as title, color, area, important, and source note id

This means edits made through LifePIM keep the database metadata current.

### Linking to Other Notes

When editing a note, type `[[` and start typing a note name to open the note-link popup. Select a note from the popup to insert a relative path wiki link.

LifePIM writes the link into the `.md` file like this:

```markdown
[[42-4-misc/_HOWTO__SQL.md]]
```

This format is preferred for new note links because it works in both LifePIM and Obsidian, and the printed note still shows the target folder and filename. In LifePIM, the renderer resolves relative `.md` wiki links to the matching note record and opens the note view. In Obsidian, the same link opens the markdown file directly.

Older LifePIM links such as `[[Some Note|note:1234]]` still render in LifePIM, but they are not preferred for new notes because the `note:1234` suffix is LifePIM-specific.

### Converting Notes to HOWTOs

Open a note and click `Convert to HOWTO`.

The app asks for confirmation before converting. If confirmed, LifePIM:

- reads the note's markdown file from disk
- creates a new row in `lp_howto`
- uses the note filename without `.md` as the HOWTO title
- copies the note's saved `lp_notes.area` into `lp_howto.area_id`
- stores the original note markdown in `lp_howto.markdown_full_content`
- stores the original note file path in `lp_howto.source_filepath`
- removes the note row from `lp_notes`
- opens the new HOWTO view

The conversion does not immediately parse the note into HOWTO parts, tools, steps, or linked child HOWTOs. The new HOWTO is created with:

```text
parse_status = NOT_PARSED
parse_message = Converted from Note. Open and Preview to parse.
```

This is deliberate. Notes are free-form markdown, while HOWTOs are structured blueprints. Automatically parsing an arbitrary note during conversion could create incorrect catalog records or fail on content that was never written as a blueprint.

After conversion, open the HOWTO editor, click `Preview`, review the parsed summary/outcome/parts/tools/steps and diagnostics, then click `Save and Apply` when the markdown is ready to become structured HOW data.

Conversion is a reclassification, not a file delete. The markdown content is preserved in the HOWTO record, and the source file path is retained for traceability.

### Import Folder

Use:

```text
Notes tab -> Import Folder
```

Use this when adding another notes folder without deleting existing notes.

`Import Folder` is append-only:

- imports `.md` files recursively
- creates rows in `lp_notes`
- leaves existing notes alone
- leaves existing links alone
- does not deduplicate by path

Do not import the same folder twice unless duplicate rows are acceptable.


### Useful Related Buttons

```text
Notes -> Full Sync
```

From the unfiltered Notes root, run an authoritative recursive folder sync and return to the current Notes list.

```text
Notes -> filtered Area/Folder/Templates -> Sync
```

Sync only the folders represented by the current filter and return to the current Notes list.

```text
Admin -> Settings -> Notes -> Sync notes
```

Run the same full Notes sync from settings.

```text
Notes -> select Area -> Folders panel -> Sync
```

Sync just that mapped area folder.

```text
Admin -> Settings -> Notes -> Rebuild note search index
```

Refresh cached note content search. Folder sync indexes scanned files, but rebuild is useful after broader external content changes.

Use `Import Folder` only when append-only import behavior is acceptable. Use folder sync or Full Sync for normal ongoing refresh.

<!-- Older notes below describe the pre-folder-index sync path and are retained only as implementation background. -->

### Historical Sync Notes

Before the folder index, external note changes were normally refreshed via:

```
    Admin -> Settings -> Notes -> Sync notes
```

That sync will recursively scan .md files, update metadata, and add new files. 

Note that this only counts “missing on disk” notes; it does not delete those stale lp_notes rows. So Explorer deletion can leave dead note entries in LifePIM. 


#### Useful related buttons:

```
    Admin -> Settings -> Notes -> Sync notes
```
Refresh metadata and add new markdown files.

```
    Notes -> select Area -> Folders panel -> Sync
```
Sync just that mapped area folder.

```
    Admin -> Settings -> Notes -> Rebuild note search index
```
Refresh cached note content search. Sync already indexes scanned files, but rebuild is useful after broader external changes.


## Historical Sync Notes

Before the folder index, sync was the main way to catch up after markdown files were added or edited outside LifePIM.

Full notes sync:

```text
Settings -> Notes -> Sync notes
```

Area/folder sync:

```text
Notes -> select area -> Folders panel -> Sync
```

Sync is idempotent:

- scans `.md` files recursively
- inserts new files into `lp_notes`
- updates existing rows by full file path
- refreshes `size`, `date_modified`, and `folder_id`
- preserves existing `lp_notes.area`
- fills blank `lp_notes.area` from the deepest matching enabled area folder mapping
- counts missing-on-disk rows but does not delete them
- ignores duplicate database rows after the first matching full path

Use the current Folder Sync and Full Sync controls above for normal ongoing refresh. Use `Import Folder` only when append-only import behavior is acceptable.

## Migrate

Use migration when changing the notes source to an existing notes folder, such as moving from a local mirror to the live NAS folder.

Example live notes root:

```text
N:\duncan\LifePIM_Data\DATA\notes
```

Run:

```text
Admin -> Migration -> Migrate notes source
```

Steps:

1. Back up the SQLite database.
2. Open `Admin -> Migration`.
3. Enter the new notes root.
4. Leave `Area` blank unless every imported note should get one explicit area value.
5. Tick `Delete existing notes and note links before importing this folder`.
6. Click `Migrate notes source`.

Migration pre-scans the target folder before deleting anything. If the folder does not exist or contains no markdown files, migration stops.

Migration deletes:

- all rows in `lp_notes`
- links where `lp_links.src_type` is `note` or `notes`
- links where `lp_links.dst_type` is `note` or `notes`

Migration does not delete markdown files on disk.

Migration also updates area/folder mapping paths for the notes source:

- rewrites matching `lp_area_folders.path_prefix` values from the old notes root to the new notes root

This moves area/sidebar filtering away from old mirror paths such as:

```text
E:\BK_fangorn\user\duncan\LifePIM_Data\DATA\notes
```

to the selected source, for example:

```text
N:\duncan\LifePIM_Data\DATA\notes
```

Links are ID-based. For notes, links point at `lp_notes.id`, so replacing the notes table creates new note IDs. Note links must be recreated after migration.

## Folders

Folders are how Notes connect markdown files to areas and the left-hand area/sidebar tabs.

There are three related concepts:

- `lp_notes.path`
  - The real folder containing the markdown file.
- `dim_folder`
  - A normalized folder cache. Each imported note gets a `folder_id` pointing here.
- `lp_area_folders`
  - Area folder rules. These decide which folders belong to which area/sidebar tab.

When a note is imported or created, LifePIM stores the actual selected notes path and assigns `folder_id`. For notes, the import keeps the selected source path. It does not rewrite `N:\...` back to `E:\BK_fangorn\...`.

Area filtering works by matching a note folder against enabled `lp_area_folders.path_prefix` values. More specific folder prefixes should win over broad parent folders.

Example:

```text
N:\duncan\LifePIM_Data\DATA\notes\10-Pers\13-Family
```

should map more specifically than:

```text
N:\duncan\LifePIM_Data\DATA\notes\10-Pers
```

The Folders panel behavior is documented in the `Folders Panel` section above. In short, it shows saved `lp_area_folders` rules plus detected folders derived from `lp_notes.path`. Detected rows let you view or sync folders already represented by the selected area, but they are not saved area-folder rules until you add an explicit rule.

If folder/area mapping looks wrong after changing source, run `Migrate notes source` rather than plain `Import Folder`, because migration rewrites the mapping prefixes from the old root to the new root.

## Areas

Notes currently have two area concepts:

- `lp_notes.area`
  - A stored text column on the note row.
  - It is set when a new note is created from a selected area, when folder import/sync has a selected `area`, or when note area materialization fills a blank value from folder mappings.
  - It can still be blank for old migrated/imported notes until materialization or sync has run.
  - It is displayed in the Notes table as `Area`.
- derived area
  - A runtime value calculated from the note folder.
  - It is useful as diagnostic information and as an input to materialization.
  - It is not the normal list/sidebar filter path because calculating it for every row on every click is too slow.

The derived area can be calculated by joining:

```text
lp_notes.folder_id -> dim_folder.folder_id -> dim_folder.folder_path
```

then finding the enabled `lp_area_folders` row whose `path_prefix` is the best prefix match for that folder:

```sql
SELECT pf.area_id
FROM lp_area_folders pf
WHERE pf.is_enabled = 1
  AND pf.folder_role IN ('default','include','archive','output')
  AND lower(dim_folder.folder_path) LIKE lower(pf.path_prefix) || '%'
ORDER BY
  LENGTH(pf.path_prefix) DESC,
  CASE pf.folder_role
    WHEN 'default' THEN 0
    WHEN 'include' THEN 1
    WHEN 'output' THEN 2
    WHEN 'archive' THEN 3
    ELSE 9
  END,
  pf.sort_order,
  pf.path_prefix
LIMIT 1;
```

Example:

```text
lp_notes.path:
N:\duncan\LifePIM_Data\DATA\notes\40-Dev\42-HOWTO

dim_folder.folder_path:
N:\duncan\LifePIM_Data\DATA\notes\40-Dev\42-HOWTO

lp_area_folders:
area_id        path_prefix
area/dev          N:\duncan\LifePIM_Data\DATA\notes\40-Dev
area/dev/lifepim  N:\duncan\LifePIM_Data\DATA\notes\40-Dev\42-HOWTO

derived_area:
area/dev/lifepim
```

The more specific path wins because the mapping is sorted by longest `path_prefix` first. This calculation should happen during sync/materialization, not during every list browse.

### Sidebar Filtering

The left sidebar is defined in `src/common/config.py` as `SIDE_TABS`. Each entry has an `id`, for example:

```python
{ 'id': 'area/dev/lifepim', 'label': 'LifePIM' }
```

The layout turns the selected sidebar entry into a URL query parameter:

```text
/notes?area=area/dev/lifepim
```

For Notes, that `area` value is used as a metadata filter. The Notes list filters by `lp_notes.area`, not by deriving folder mappings for every row during browsing.

This is deliberate. The older folder-derived query was correct but too slow for interactive list/table/card browsing. Area folder mappings are now materialized into `lp_notes.area` during sync and by the note area materialization maintenance action.

Parent sidebar entries such as `fun` expand to the active areas in that group, such as `fun/games` and `fun/food`. Leaf entries filter by each note's saved area value, so a broad placeholder folder on `fun/sport` does not make Sport show every note under the shared `50-Fun` root after materialization.

`Unmapped` is special. It shows notes whose saved `lp_notes.area` is blank.

### Mapping Sources

The current Notes list/create flow uses:

- `lp_areas`
  - Area metadata: `area_id`, `tab`, `group_name`, `area_name`, status, tags.
- `lp_area_folders`
  - The area-to-folder rules used by note area materialization, derived area display, sync fallback metadata, and new-note default folders.
  - These can be adjusted in the Notes UI when a selected sidebar area has an `lp_areas` row. The `Folders` panel can add, remove, enable/disable, and set default folders.

The external CSV location is configured in `src/common/config.py`:

```python
area_mappings_csv = r"E:\BK_fangorn\user\duncan\LifePIM_Data\configuration\area_folders.csv"
```

That CSV expects at least:

```text
path_prefix, tab, grp
```

and can also contain:

```text
area, tags, confidence, priority, is_primary, is_enabled, notes
```

Rebuild from scratch with:

```bat
cd src
..\.venv\Scripts\python.exe init_database.py
```

`init_database.py` imports area/folder rows into `lp_areas` and `lp_area_folders` from the configured CSV through `common.areas.import_area_mappings_csv()`.

Area folders are managed from the Notes folder panel for each selected area. Blank note area metadata is repaired from Settings > Notes > `Materialize note areas`.

### Historical Folder Mapping ETL

The original folder mapping work existed to map hard-drive folders to the left-hand-side Areas. That was needed because the old folder list was just disk paths; LifePIM needed a rule layer saying which path belonged under Health, Design, Dev, and so on.

That intent has been completed in the current model:

- The Area definitions are in `lp_areas`.
- The folder-prefix rules are in `lp_area_folders`.
- Notes use `lp_notes.area` for fast Area filtering.
- `dim_folder` remains as a folder cache and `folder_id` target for file-backed records.

`src/etl_folder_mapping.py` now only maintains `dim_folder` and backfills `folder_id`. It no longer creates or rebuilds Area membership. Re-running it is only useful when the folder cache itself is stale, for example after refreshing `all_folders.csv` or bulk-loading file-backed rows without folder IDs.

For future Area mapping changes, prefer the Notes folder panel. Use the configured `area_mappings_csv` only for bulk bootstrap or a deliberate re-import after backing up the database. After adding or changing folder rules, run `Materialize note areas` only if existing notes have blank or stale `lp_notes.area` values.

### Why the Area Column Can Be Empty

The `Area` column in the Notes table is the stored `lp_notes.area` value. For old imported or migrated notes this can be blank because the old import path often relied on folder-derived filtering.

Blank areas should be fixed by materializing folder mappings into `lp_notes.area`, not by restoring expensive per-request folder joins.

### Materialized Area Metadata

Treat folder-derived area as a sync/materialization input for file-backed Notes.

The fast browsing design is:

1. Store area membership on the note row in `lp_notes.area`.
2. Use `lp_area_folders.path_prefix` to fill blank note area values during sync/materialization.
3. Filter List/Table/Grid/Preview by indexed `lp_notes.area`.
4. Read note files only during sync/indexing or when opening one note.

Settings > Notes includes `Materialize note areas`. This fills blank note area metadata from saved area-folder mappings without reading note files.

On Notes access, LifePIM also runs this materialization once per database connection/user so a deploy can repair older blank-area rows without waiting for a full disk sync.

### Materialized Note Color Metadata

Note color is stored on each row in `lp_notes.color`. List, Table, Grid, and Preview views use that saved value; they do not read the markdown file while filtering or paging.

Blank or unrecognized colors display as the default yellow. This is expected for old imported rows where the markdown file has `color:` or `colour:` front matter but the database row was never backfilled.

Settings > Notes includes `Refresh note colors`. This is a gentle maintenance action: it reads markdown front matter once for blank-color note rows, validates the color with the same display parser, and updates only `lp_notes.color`. Existing non-blank colors are left alone by default.

Settings > Notes also includes note display settings, full notes sync, note area materialization, and note content search index rebuild. Source migration is intentionally in Admin > Migration because it can replace note rows and note links.

### Notes Path Aliases

New notes can be created in the correct `N:\...` folder and have `lp_notes.area` populated, while still showing no derived area if the note's `folder_id` points at an alias path. One observed example:

```text
lp_notes.path:       N:\duncan\LifePIM_Data\DATA\notes\10-Pers\12-Health
lp_notes.area:    pers/health
dim_folder row:      E:\BK_fangorn\user\duncan\LifePIM_Data\DATA\notes\10-Pers\12-Health
lp_area_folders:  N:\duncan\LifePIM_Data\DATA\notes\10-Pers\12-Health
derived_area:     None
```

This happens when folder-id backfill applies `PATH_ALIASES` to Notes and stores the alias path in `dim_folder`, while the area folder rules use the live `N:\...` path. Derived-area matching then compares `E:\...` to `N:\...` and fails.

For Notes, `folder_id` now preserves the same live path stored in `lp_notes.path`, and Notes area filtering/derived-area lookup prefers `lp_notes.path` before falling back to `dim_folder.folder_path`. This lets existing stale rows still match the correct area while future note updates stop rewriting the folder to the alias path.

## Operational Notes

Do not use `tests/LOAD_TESTING.py` as the normal Notes deployment/import path. It was a bulk test loader and should be phased out of deployment.

The UI import and migration forms do not read `FOLDER_NOTES` from `tests/LOAD_TESTING.py`. The folder is supplied by the UI form.

If you later reload mapping CSVs from disk and those CSVs still contain old paths such as `E:\BK_fangorn`, the old paths can come back. Update the CSVs too if the NAS path is now the permanent source of truth.


## Future Note Functions

The following are ideas/backlog items, not current shipped Notes controls:

- Find in current note.
- Find selected text across LifePIM.
- Search selected text in Wikipedia or Google.
- Extract URLs from a note.
- Extract email addresses from a note.
- Jump to line.
- Jump to heading.

Current implemented search is the normal LifePIM search flow plus the note content search index maintained from Settings > Notes.
