import re
from datetime import datetime
from config import settings


def build_sbc_name(file_info: dict, episode_number: int) -> str:
    """
    Build the SBC name from the file's date and a continuous episode number.

    Format: SBC-Jan-13-1, SBC-Jan-13-2, SBC-Feb-03-3, etc.

    The date is extracted from the filename first, falling back to the
    created datetime (from Zoom or SharePoint).
    """
    raw_name = file_info["name"]
    name_no_ext = raw_name.rsplit(".", 1)[0]

    dt = _extract_date_object(name_no_ext, file_info.get("created_datetime", file_info.get("date", "")))

    month_abbr = dt.strftime("%b")   # Jan, Feb, Mar, etc.
    day = dt.strftime("%d")          # 01, 02, ..., 31

    return f"SBC-{month_abbr}-{day}-{episode_number}"


def build_video_metadata(file_info: dict, sbc_name: str = None) -> dict:
    """
    Build Vimeo video title and description.

    If sbc_name is provided, it's used as the title.
    Otherwise falls back to cleaning the filename.
    """
    if sbc_name:
        title = sbc_name
    else:
        raw_name = file_info["name"]
        name_no_ext = raw_name.rsplit(".", 1)[0]
        title = _clean_filename(name_no_ext)

    date_str = _extract_date_str(
        file_info["name"].rsplit(".", 1)[0],
        file_info.get("created_datetime", file_info.get("date", ""))
    )

    description = settings.VIMEO_DESCRIPTION_TEMPLATE.format(
        filename=title,
        date=date_str,
    )

    # Vimeo title limit is 128 characters
    if len(title) > 128:
        title = title[:125] + "..."

    return {
        "title": title,
        "description": description,
    }


def _clean_filename(name: str) -> str:
    """Clean up a raw filename for display."""
    clean = re.sub(r"[_\-]+", " ", name)
    clean = re.sub(r"\s+", " ", clean).strip()
    clean = re.sub(r"^GMT\d{8}\s*\d{6}\s*", "", clean).strip()
    if len(clean) < 3:
        clean = name
    return clean


def _extract_date_object(name: str, created_datetime: str) -> datetime:
    """Extract a datetime from the filename or fallback to created date."""
    # Pattern: YYYYMMDD or YYYY-MM-DD
    match = re.search(r"(\d{4})[-]?(\d{2})[-]?(\d{2})", name)
    if match:
        try:
            return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            pass

    # Fallback to created datetime (from Zoom or SharePoint)
    if created_datetime:
        try:
            return datetime.fromisoformat(created_datetime.replace("Z", "+00:00"))
        except ValueError:
            pass

    return datetime.now()


def _extract_date_str(name: str, created_datetime: str) -> str:
    """Extract and format a date as a human-readable string."""
    dt = _extract_date_object(name, created_datetime)
    return dt.strftime("%B %d, %Y")
