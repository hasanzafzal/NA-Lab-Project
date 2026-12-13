"""Download and inspect the candidate public OBD + refill dataset.

This does NOT manufacture or populate measured project CSVs. Matching fuel
periods and logging coverage must be inspected from the actual downloaded files.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCE_PAGE = "https://www.kaggle.com/datasets/pedro2025/obd2-panel-opel-2012"
DOWNLOAD_URL = "https://www.kaggle.com/api/v1/datasets/download/pedro2025/obd2-panel-opel-2012"
DEFAULT_FOLDER = ROOT / "data/external/opel_corsa"


def download_archive(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / "source.zip"
    request = urllib.request.Request(DOWNLOAD_URL, headers={"User-Agent": "NA-Lab-Project/1.0"})
    temporary = None
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as output:
                temporary = Path(output.name)
                shutil.copyfileobj(response, output)
        if not zipfile.is_zipfile(temporary):
            raise ValueError("The source returned a page instead of a ZIP. Download it from the dataset page.")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return destination


def inspect_archive(archive, folder):
    """Extract CSVs/docs only; never execute downloaded code or edit collected data."""
    archive = Path(archive)
    folder = Path(folder)
    output = folder / "raw"
    files = []
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            relative = PurePosixPath(entry.filename)
            if relative.is_absolute() or '..' in relative.parts or '\\' in entry.filename:
                raise ValueError(f"Unsafe archive filename: {entry.filename}")
            if entry.is_dir() or relative.suffix.lower() not in {'.csv', '.md', '.txt', '.json'}:
                continue
            # Reject symbolic links. Treat the archive purely as data.
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError(f"Archive contains a symbolic link: {entry.filename}")
            target = output.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with source.open(entry) as src, target.open('wb') as dst:
                shutil.copyfileobj(src, dst)
            info = {"path": str(target.relative_to(folder)), "bytes": target.stat().st_size}
            if relative.suffix.lower() == '.csv':
                with target.open(newline='', encoding='utf-8-sig', errors='replace') as stream:
                    preview = stream.read(65536)
                    try:
                        dialect = csv.Sniffer().sniff(preview, delimiters=',;\t')
                    except csv.Error:
                        dialect = csv.excel
                    stream.seek(0)
                    reader = csv.reader(stream, dialect)
                    info['delimiter'] = dialect.delimiter
                    info['columns'] = next(reader, [])
                    # Inventory schema and row count, without guessing refuel membership.
                    info['rows'] = sum(1 for row in reader if any(field.strip() for field in row))
            files.append(info)
    if not any('columns' in item for item in files):
        raise ValueError("No CSV files were found. The source archive may have changed.")
    digest = hashlib.sha256()
    with archive.open('rb') as source:
        for block in iter(lambda: source.read(1024*1024), b''):
            digest.update(block)
    manifest = {
        "status": "DOWNLOADED_AND_INVENTORIED_NOT_YET_VALIDATED",
        "source_page": SOURCE_PAGE,
        "download_url": DOWNLOAD_URL,
        "archive_sha256": digest.hexdigest(),
        "scope": "Candidate Opel Corsa telemetry plus reported pump-refill history; not the VED vehicle.",
        "conversion_status": "No measured CSVs populated. Verify file definitions, matching interval, units and logging coverage first.",
        "files": files,
    }
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'inventory.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, help='Use a ZIP already downloaded from Kaggle.')
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_FOLDER)
    args = parser.parse_args()
    archive = args.archive or download_archive(args.output_dir)
    manifest = inspect_archive(archive, args.output_dir)
    print('Downloaded/inspected source data. Matching and conversion are not yet validated.')
    for file in manifest['files']:
        if 'columns' in file:
            print(f"\n{file['path']}: {file['rows']} rows")
            print(', '.join(file['columns']))
    print(f"\nInventory: {args.output_dir / 'inventory.json'}")
    print('Existing VED, simulated and collected datasets have not been changed.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, csv.Error, zipfile.BadZipFile, urllib.error.URLError) as error:
        raise SystemExit(f"Download/inspection failed: {error}\n"
                         f"Dataset page: {SOURCE_PAGE}\n"
                         "If needed, use its Download button and rerun with --archive /path/to/file.zip")
