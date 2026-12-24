"""Bringing data in: local files, folders and ZIPs go straight to core.readers (ZIPs are read in memory, never
extracted). A Google Drive shared link to a single file is downloaded into a new empty folder; for a Drive folder,
use the Google Drive for desktop folder on this computer, or share a ZIP of it."""

import os
import re
import tempfile
import urllib.error
import urllib.request

MAX_DOWNLOAD = 2 * 1024 ** 3


class IntakeError(ValueError):
    pass


def drive_file_id(link):
    link = link.strip()
    if re.search(r"/drive/(u/\d+/)?folders/", link):
        raise IntakeError("This is a Google Drive folder link. Folders cannot be downloaded without signing in: use "
                          "the folder in Google Drive for desktop (choose it with 'Add folder'), or share a ZIP of it.")
    for pat in (r"/file/d/([A-Za-z0-9_-]{10,})", r"[?&]id=([A-Za-z0-9_-]{10,})", r"/d/([A-Za-z0-9_-]{10,})"):
        m = re.search(pat, link)
        if m:
            return m.group(1)
    raise IntakeError("Not a Google Drive file link. Use 'Share > Copy link' on the file in Drive.")


def download_drive_file(link, dest_dir=None, opener=None):
    """Download a Drive file shared as 'Anyone with the link'. Returns the local path."""
    fid = drive_file_id(link)
    dest_dir = dest_dir or tempfile.mkdtemp(prefix="spectrafind_drive_")
    url = f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    open_ = opener or urllib.request.urlopen
    try:
        with open_(urllib.request.Request(url, headers={"User-Agent": "SpectraFind"}), timeout=120) as r:
            ctype = r.headers.get("Content-Type", "")
            name = _filename(r.headers.get("Content-Disposition", "")) or f"drive_{fid}"
            if "text/html" in ctype:
                raise IntakeError("Google Drive returned a web page instead of the file. Set sharing to 'Anyone with "
                                  "the link', or download the file and add it directly.")
            path = os.path.join(dest_dir, os.path.basename(name))
            size = 0
            with open(path, "wb") as f:
                while chunk := r.read(1 << 20):
                    size += len(chunk)
                    if size > MAX_DOWNLOAD:
                        raise IntakeError("The file is larger than 2 GB.")
                    f.write(chunk)
    except urllib.error.HTTPError as e:
        raise IntakeError(f"Google Drive refused the download (HTTP {e.code}). Check the link's sharing setting.") from e
    except urllib.error.URLError as e:
        raise IntakeError(f"Could not reach Google Drive: {e.reason}") from e
    return path


def _filename(disposition):
    m = re.search(r"filename\*=UTF-8''([^;]+)", disposition) or re.search(r'filename="?([^";]+)"?', disposition)
    if not m:
        return None
    from urllib.parse import unquote
    return re.sub(r"[^\w.\- ()]", "_", unquote(m.group(1)))
