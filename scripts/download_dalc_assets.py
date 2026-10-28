"""Optional: Download only original DALC-hosted catalogue images to self-host locally.
Requires outbound internet, and permission to redistribute the source assets.
"""
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.catalog import HOTEL_IMAGES, VENUE_GROUPS

ROOT=Path(__file__).resolve().parents[1]
BASE='https://raw.githubusercontent.com/mansa-s-projects/DALC_OFFICIAL/master/public/images'
asset_files=[f'{cat}/{name}/image1.jpg' for cat,names in VENUE_GROUPS.items() for name in names]
asset_files += [f'{cat}/{name}/image2.jpg' for cat,names in VENUE_GROUPS.items() for name in names]
asset_files += [f'hotels/{name}' for name in set(HOTEL_IMAGES.values())]
asset_files += ['desert-adventures/Aristodesert/image1.png']
success=0
for i,p in enumerate(asset_files,1):
    target=ROOT/'static'/'media'/p
    if target.exists():
        continue
    target.parent.mkdir(parents=True,exist_ok=True)
    req=urllib.request.Request(f'{BASE}/{p}',headers={'User-Agent':'ThePrivilegeOfficeAssetImporter/1.0'})
    try:
        with urllib.request.urlopen(req,timeout=15) as response:
            content=response.read(12_000_000)
        if len(content) < 2000:
            raise RuntimeError("response too short")
        target.write_bytes(content)
        success += 1
    except Exception as exc:
        print(f"[SKIP] {p}: {exc}")
    if i % 20 == 0:
        print(f"Progress {i}/{len(asset_files)}")
print('Downloaded:',success,'to',ROOT/'static'/'media')
print('Set TPO_ASSET_MODE=local to serve local DALC photos. Verify rights before production use.')
