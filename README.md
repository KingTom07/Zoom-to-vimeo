# Zoom to Vimeo Crawler

Automated pipeline that processes Step8up training recordings: downloads from **Zoom Cloud**, archives to **SharePoint**, uploads to **Vimeo**, then cleans up from Zoom.

## Pipeline Flow

1. **Zoom** - Fetch the latest cloud recording
2. **Download** - Stream the .mp4 to local temp
3. **Rename** - Apply SBC naming (SBC-Jan-13-1, SBC-Jan-13-2, etc.)
4. **SharePoint** - Upload as archive copy
5. **Vimeo** - Upload with metadata
6. **Zoom** - Delete the original recording
7. **Track** - Mark as completed with resumable state

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure credentials

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

You'll need:
- **Zoom**: Server-to-Server OAuth app from [Zoom Marketplace](https://marketplace.zoom.us/) with recording scopes
- **SharePoint**: Azure AD app with `Sites.Read.All` and `Files.ReadWrite.All`
- **Vimeo**: Personal access token from [Vimeo Developer](https://developer.vimeo.com/apps) with `upload`, `edit`, `video_files` scopes (requires Plus/Pro/Business plan)

### 3. Verify connections

```bash
python setup_auth.py
```

## Usage

### GUI

```bash
python run_gui.pyw
```

- Status indicators for Zoom, SharePoint, and Vimeo connections
- "Fetch from Zoom" to check for new recordings
- Double-click SBC names to edit before processing
- "Process Selected" to run the full pipeline

### CLI

```bash
# Process the latest recording
python main.py

# Preview without processing
python main.py --dry-run

# Run on a schedule (every 30 minutes)
python main.py --mode schedule --interval 30
```

### Tests

```bash
python test_pipeline.py
```

## Project Structure

```
├── clients/
│   ├── zoom_client.py          # Zoom API (OAuth, recordings, delete)
│   ├── sharepoint_client.py    # SharePoint (list, download, upload, rename)
│   └── vimeo_client.py         # Vimeo API (upload via PyVimeo)
├── pipeline/
│   ├── processor.py            # Pipeline orchestration
│   └── tracker.py              # State tracking (JSON persistence)
├── templates/
│   └── video_metadata.py       # SBC naming and metadata generation
├── gui/
│   ├── app.py                  # Main Tkinter window
│   ├── processing/             # Background workers
│   └── widgets/                # UI components
├── utils/                      # Logger, retry, cleanup
├── main.py                     # CLI entry point
├── run_gui.pyw                 # GUI launcher
├── setup_auth.py               # Connection verification
└── test_pipeline.py            # Mock test suite
```

## State Tracking

The pipeline tracks progress to avoid re-uploading on failure:

- `partial_sharepoint` - Uploaded to SharePoint, Vimeo pending
- `partial_vimeo` - Uploaded to Vimeo, Zoom deletion pending
- `completed` - Fully done

State is persisted in `data/processed_files.json`.
