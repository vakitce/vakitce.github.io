# Vakitçe — Türkiye cami verisi (OpenStreetMap türevi)

Vakitçe uygulamasındaki **Cami Bulucu**, internet olmadan da çalışabilsin diye
bu cami listesini uygulamanın içinde taşır. Bu klasör, uygulamaya gömülen
veritabanının açık kopyasıdır.

| Dosya | İçerik |
|---|---|
| `mosques_tr.csv` | 47.832 cami: `lat`, `lon` (WGS84, 5 ondalık), `name` (boşsa isimsiz) |
| `build_mosques.py` | Veriyi OSM özütünden üreten betik (pyosmium) |
| `ODbL-1.0.txt` | Lisansın tam metni |

## Kaynak ve yöntem

- **Kaynak:** © OpenStreetMap katkıda bulunanlar — <https://www.openstreetmap.org/copyright>
- **Özüt:** Geofabrik `europe/turkey-latest.osm.pbf`, veri tarihi **13 Aralık 2026**
- **Seçim:** `amenity=place_of_worship` ve `religion=muslim` etiketli düğüm, yol ve ilişkiler.
  Yol/ilişkiler için konum, sınır kutusunun merkezidir. Aynı noktadaki mükerrer kayıtlar ayıklanır.
- **Ad:** `name`, yoksa `name:tr`.
- Uygulamadaki ikili dosya (`mosques_tr.bin`) bu CSV ile aynı kayıtları içerir; biçimi betiğin başında anlatılır.

Yeniden üretmek için:

```
pip install osmium
python build_mosques.py turkey-latest.osm.pbf 20261213 --out mosques_tr.bin --csv mosques_tr.csv
```

## Lisans

Bu veritabanı OpenStreetMap verisinden türetilmiştir ve
**Open Database License (ODbL) 1.0** ile sunulur:
<https://opendatacommons.org/licenses/odbl/1-0/> (tam metin: `ODbL-1.0.txt`).
Kullanırken "© OpenStreetMap katkıda bulunanlar" atfını gösterin; bu veriden
türettiğiniz veritabanlarını da ODbL ile paylaşın.

Verideki eksik veya yanlış camileri OpenStreetMap üzerinde düzeltebilirsiniz;
düzeltmeler sonraki sürümlerde Vakitçe'ye de yansır.

---

**English:** Mosques in Türkiye extracted from OpenStreetMap (Geofabrik extract of
13 December 2026; `amenity=place_of_worship` + `religion=muslim`). Used offline by the
Vakitçe app's Mosque Finder. © OpenStreetMap contributors. Available under the
Open Database License (ODbL) 1.0.

İletişim: vakitceapp@gmail.com · <https://vakitce.com>
