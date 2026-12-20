# Strefy regulacyjne (data/regzones)

Dane dla warstw „Strefy i trasa” na mapie (`regzones.js`). **Tylko informacyjnie – nie zastępują
oficjalnych map, publikacji nautycznych ani przepisów.**

Pliki `marpol.geojson`, `loadlines.geojson` i `bwm.geojson` są generowane:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/nvkelso/natural-earth-vector
git -C natural-earth-vector sparse-checkout set --no-cone /geojson/ne_10m_land.geojson \
    /geojson/ne_10m_minor_islands.geojson /geojson/ne_10m_bathymetry_K_200.geojson
pip install shapely pyproj
python3 tools/build_regzones.py natural-earth-vector
```

Każda cecha ma w `properties`: `name`, `type`, `legal_basis`, `requirements`, `effective`, `sources`,
`geometry_note`, opcjonalnie `uncertain`, `warn` (ostrzeżenia planera), `seasons` (linie ładunkowe)
i `calc` (nieprzycięty wielokąt używany przez planer, żeby trasy przy brzegu i w kanałach nie wypadały ze strefy).

## Jak powstała geometria

- Granice morskie wzięto **wyłącznie z tekstu przepisów** (równoleżnik Skaw 57°44,8′N, 62°N/4°W,
  5°W/48°30′N, punkty wód Europy Północno-Zachodniej, granice stref LL I i II). Współrzędne są w
  `tools/build_regzones.py` obok cytatu z przepisu.
- Tam, gdzie przepis mówi „wybrzeże”, wielokąt jest zamknięty punktami pomocniczymi na lądzie
  (skrypt sprawdza, że leżą na lądzie), a następnie przycięty linią brzegową Natural Earth 1:10m
  i uproszczony (~0,5–0,9 km). Granica Limfjordu jest umowna.
- Obszary BWM (B-4.1) są **wyliczone**: odległość od lądu (Natural Earth z wyspami, bufor w EPSG:3035)
  i izobata 200 m z Natural Earth. „Najbliższy ląd” = linia brzegowa; liczony od linii podstawowych
  obszar byłby mniejszy. Dokładność rzędu kilku mil.
- Zakres danych: 46–68°N, 20°W–31°E. Poza nim planer pokazuje „poza zakresem danych”.

## Źródła

| Warstwa | Źródło | Licencja / status |
|---|---|---|
| Wszystkie | [Natural Earth 1:10m](https://github.com/nvkelso/natural-earth-vector) – ląd, małe wyspy, batymetria 200 m | domena publiczna |
| A | MARPOL zał. I, V, VI – definicje obszaru Bałtyku, Morza Północnego, wód NW Europy: tekst za [33 CFR 151.06](https://www.law.cornell.edu/cfr/text/33/151.06) | tekst urzędowy USA (domena publiczna) |
| A | Daty: [MEPC.1/Circ.778/Rev.5 (9.05.2025)](https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf), [IMO: Special Areas](https://www.imo.org/en/ourwork/environment/pages/special-areas-marpol.aspx) | dokument IMO, cytowane fakty |
| A | Limit 0,10% S: [IMO: SOx – prawidło 14](https://www.imo.org/en/ourwork/environment/pages/sulphur-oxides-(sox)-%E2%80%93-regulation-14.aspx) | j.w. |
| B | ICLL 1966 zał. II – tekst za [46 CFR 42.30-5](https://www.law.cornell.edu/cfr/text/46/42.30-5), [42.30-30](https://www.law.cornell.edu/cfr/text/46/42.30-30), [42.30-35](https://www.law.cornell.edu/cfr/text/46/42.30-35) | tekst urzędowy USA (domena publiczna) |
| C | Konwencja BWM 2004, prawidło B-4.1 ([IMO](https://www.imo.org/en/ourwork/environment/pages/bwmconventionandguidelines.aspx)); D-2 od 8.09.2024 i koniec wymiany: [Duński Urząd Morski](https://www.dma.dk/guides/guidance-on-exchange-and-treatment-of-ballast-water) | cytowane fakty |
| C | [HELCOM Guide to Alien Species and Ballast Water Management in the Baltic Sea (2014)](https://helcom.fi/wp-content/uploads/2019/08/HELCOM-Guide-to-Alien-Species-and-Ballast-Water-Management-in-the-Baltic-Sea.pdf), s. 22–25 | cytowane fakty |

## Braki (pliki do uzupełnienia)

- `bwm_north_sea_circ56.geojson` – obszary wymiany na Morzu Północnym z IMO **BWM.2/Circ.56** (2015, aneks 3).
  Plik źródłowy był niedostępny dla tej sesji, a według Duńskiego Urzędu Morskiego od 8.09.2024 wymiana
  na Morzu Północnym nie jest już dozwolona. Uzupełniać tylko współrzędnymi z aneksu 3.
- `marpol_new_ecas.geojson` – nowe ECA: Morze Norweskie (MEPC 83) i Północno-Wschodni Atlantyk
  (MEPC.407(84), wejście w życie 1.09.2027, SOx od 1.09.2028). Współrzędne są w aneksach rezolucji.
- Numery prawideł MARPOL zał. I i IV w opisach podano według najlepszej wiedzy – zaznaczone jako niepewne.
- Sezony linii ładunkowych liczone są według daty UTC w danym punkcie trasy.
