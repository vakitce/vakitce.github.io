"""Cami Bulucu için gömülü cami veritabanı üretir (V25, 13 Ara 2026).

Girdi : Geofabrik OSM özütü (ör. turkey-latest.osm.pbf, ODbL).
Çıktı : app/assets/data/mosques_tr.bin  (uygulamaya gömülür)
        + isteğe bağlı CSV (ODbL türetilmiş veritabanı paylaşımı için).

Seçim, uygulamanın eski Overpass sorgusuyla birebir aynıdır:
    amenity=place_of_worship + religion=muslim  (node, way, relation)
Way/relation için konum, Overpass'ın `out center` davranışı gibi
sınır kutusunun merkezidir.

Bellek: tek geçişte konum indeksi kurmak yerine üç geçiş yapılır
(1: etiketli nesneler + başvurulan id'ler, 2: ilişki üyesi yollar,
3: gereken düğüm konumları). Türkiye için birkaç yüz MB yeter.

Dosya biçimi (küçük uçlu / little-endian), sürüm 1:
    0   4  sihirli  b"VKCM"
    4   2  sürüm    u16 = 1
    6   2  ayrılmış u16 = 0
    8   4  kayıt    u32 (N)
    12  4  isim     u32 (M)
    16  4  veri tarihi u32 (yyyymmdd)
    20 16  kapsam kutusu i32 x4: minLat, maxLat, minLon, maxLon (1e-5 derece)
    36  N x 12  kayıt: lat i32, lon i32 (1e-5 derece), isim indeksi u32
                (0xFFFFFFFF = isimsiz); kayıtlar enleme göre artan sıralı
    ..  M x (u8 uzunluk + UTF-8 bayt)  isim tablosu (tekilleştirilmiş)

Kullanım:
    python tools/mosque-data/build_mosques.py <girdi.pbf> <yyyymmdd> \
        [--out app/assets/data/mosques_tr.bin] [--csv cikti.csv]
"""

from __future__ import annotations

import argparse
import csv
import struct
import sys
from pathlib import Path

import osmium

MAGIC = b"VKCM"
VERSION = 1
NO_NAME = 0xFFFFFFFF
SCALE = 100_000  # 1e-5 derece ≈ 1,1 m


def _is_mosque(tags) -> bool:
    return (
        tags.get("amenity") == "place_of_worship"
        and tags.get("religion") == "muslim"
    )


def _name(tags) -> str | None:
    for key in ("name", "name:tr"):
        value = tags.get(key)
        if value and value.strip():
            return " ".join(value.split())
    return None


def collect(pbf: str):
    mosques: list[tuple[float, float, str | None]] = []
    way_mosques: dict[int, tuple[list[int], str | None]] = {}
    rel_mosques: dict[int, tuple[list[int], str | None]] = {}
    needed_ways = osmium.IdTracker()
    needed_nodes = osmium.IdTracker()

    # 1. geçiş: etiketli düğümler doğrudan; yol/ilişkilerin başvuruları.
    fp = osmium.FileProcessor(pbf).with_filter(
        osmium.filter.TagFilter(("amenity", "place_of_worship"))
    )
    for obj in fp:
        if not _is_mosque(obj.tags):
            continue
        name = _name(obj.tags)
        if obj.is_node():
            mosques.append((obj.location.lat, obj.location.lon, name))
        elif obj.is_way():
            refs = [n.ref for n in obj.nodes]
            way_mosques[obj.id] = (refs, name)
            for r in refs:
                needed_nodes.add_node(r)
        elif obj.is_relation():
            ways = [m.ref for m in obj.members if m.type == "w"]
            rel_mosques[obj.id] = (ways, name)
            for w in ways:
                needed_ways.add_way(w)
    print(
        f"1. geçiş: {len(mosques)} düğüm, {len(way_mosques)} yol, "
        f"{len(rel_mosques)} ilişki",
        file=sys.stderr,
    )

    # 2. geçiş: ilişki üyesi yolların düğüm listeleri.
    rel_way_nodes: dict[int, list[int]] = {}
    if rel_mosques:
        fp = osmium.FileProcessor(pbf, osmium.osm.WAY).with_filter(
            needed_ways.id_filter()
        )
        for way in fp:
            refs = [n.ref for n in way.nodes]
            rel_way_nodes[way.id] = refs
            for r in refs:
                needed_nodes.add_node(r)

    # 3. geçiş: gereken düğüm konumları.
    coords: dict[int, tuple[float, float]] = {}
    fp = osmium.FileProcessor(pbf, osmium.osm.NODE).with_filter(
        needed_nodes.id_filter()
    )
    for node in fp:
        if node.location.valid():
            coords[node.id] = (node.location.lat, node.location.lon)

    def bbox_center(node_ids):
        pts = [coords[n] for n in node_ids if n in coords]
        if not pts:
            return None
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        return ((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)

    missing = 0
    for refs, name in way_mosques.values():
        c = bbox_center(refs)
        if c is None:
            missing += 1
            continue
        mosques.append((c[0], c[1], name))
    for ways, name in rel_mosques.values():
        node_ids = [n for w in ways for n in rel_way_nodes.get(w, [])]
        c = bbox_center(node_ids)
        if c is None:
            missing += 1
            continue
        mosques.append((c[0], c[1], name))
    print(f"konumu çözülemeyen: {missing}", file=sys.stderr)
    return mosques


def _truncate_utf8(text: str, limit: int = 255) -> bytes:
    data = text.encode("utf-8")
    if len(data) <= limit:
        return data
    return data[:limit].decode("utf-8", errors="ignore").encode("utf-8")


def write_bin(mosques, out: Path, date: int) -> None:
    # Aynı noktada mükerrer (düğüm + bina gibi) kayıtları ayıkla.
    seen = set()
    rows = []
    for lat, lon, name in mosques:
        key = (round(lat * SCALE), round(lon * SCALE))
        if key in seen:
            continue
        seen.add(key)
        rows.append((key[0], key[1], name))
    rows.sort(key=lambda r: (r[0], r[1]))

    names: dict[str, int] = {}
    name_list: list[bytes] = []
    records = bytearray()
    for lat_e5, lon_e5, name in rows:
        if name is None:
            idx = NO_NAME
        else:
            idx = names.get(name)
            if idx is None:
                idx = len(name_list)
                names[name] = idx
                name_list.append(_truncate_utf8(name))
        records += struct.pack("<iiI", lat_e5, lon_e5, idx)

    lats = [r[0] for r in rows]
    lons = [r[1] for r in rows]
    header = MAGIC + struct.pack(
        "<HHIII4i",
        VERSION,
        0,
        len(rows),
        len(name_list),
        date,
        min(lats),
        max(lats),
        min(lons),
        max(lons),
    )
    table = bytearray()
    for b in name_list:
        table += struct.pack("<B", len(b)) + b

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(header + records + table)
    named = sum(1 for r in rows if r[2] is not None)
    print(
        f"yazıldı: {out} — {len(rows)} cami ({named} isimli), "
        f"{len(name_list)} benzersiz isim, {out.stat().st_size:,} bayt",
        file=sys.stderr,
    )
    return rows


def write_csv(rows, path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["lat", "lon", "name"])
        for lat_e5, lon_e5, name in rows:
            w.writerow([lat_e5 / SCALE, lon_e5 / SCALE, name or ""])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("date", type=int, help="veri tarihi, yyyymmdd")
    ap.add_argument("--out", default="app/assets/data/mosques_tr.bin")
    ap.add_argument("--csv")
    args = ap.parse_args()
    if not (20000101 <= args.date <= 21001231):
        ap.error("tarih yyyymmdd olmalı")
    mosques = collect(args.pbf)
    rows = write_bin(mosques, Path(args.out), args.date)
    if args.csv:
        write_csv(rows, Path(args.csv))


if __name__ == "__main__":
    main()
