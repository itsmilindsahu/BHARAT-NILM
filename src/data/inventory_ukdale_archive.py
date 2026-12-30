"""Inspect UK-DALE ZIP structure and labels without extracting data files."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile


CHANNEL_RE = re.compile(r"^house_(?P<house>[1-5])/channel_(?P<channel>[1-9][0-9]*)\.dat$")


def inventory_archive(archive_path: Path) -> dict:
    if not archive_path.is_file():
        raise FileNotFoundError(archive_path)
    house_records: dict[str, dict] = {}
    with ZipFile(archive_path) as archive:
        names = archive.namelist()
        for house_number in range(1, 6):
            house = f"house_{house_number}"
            prefix = house + "/"
            house_names = [name for name in names if name.startswith(prefix)]
            labels_name = prefix + "labels.dat"
            if labels_name not in names:
                raise ValueError(f"missing {labels_name}")
            labels: list[dict[str, str | int]] = []
            with archive.open(labels_name) as labels_file:
                for line_number, raw in enumerate(labels_file, start=1):
                    text = raw.decode("utf-8").strip()
                    if not text:
                        continue
                    parts = text.split(maxsplit=1)
                    if len(parts) != 2 or not parts[0].isdigit():
                        raise ValueError(f"invalid label row {labels_name}:{line_number}: {text!r}")
                    labels.append({"channel": int(parts[0]), "label": parts[1]})
            channel_files = sorted(
                int(match.group("channel"))
                for name in house_names
                if (match := CHANNEL_RE.match(name)) is not None
            )
            house_records[house] = {
                "archive_members": len(house_names),
                "channel_files": channel_files,
                "labels": labels,
                "has_one_second_mains_dat": prefix + "mains.dat" in names,
                "mains_dat_bytes": next(
                    (item.file_size for item in archive.infolist() if item.filename == prefix + "mains.dat"),
                    None,
                ),
            }
        return {
            "dataset": "UK-DALE-2017 disaggregated archive",
            "archive_name": archive_path.name,
            "archive_bytes": archive_path.stat().st_size,
            "archive_members": len(names),
            "uncompressed_member_bytes": sum(item.file_size for item in archive.infolist()),
            "house_count": len(house_records),
            "houses": house_records,
            "data_read": False,
            "extracted": False,
            "research_metrics": False,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config_path = args.config.resolve()
    root = config_path.parents[1]
    config = json.loads(config_path.read_text(encoding="utf-8"))
    archive = (root / config["archive_path"]).resolve()
    output = (root / config["output_path"]).resolve()
    result = inventory_archive(archive)
    result["config"] = str(config_path.relative_to(root))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
