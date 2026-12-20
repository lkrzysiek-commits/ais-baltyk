# Strefy regulacyjne / Regulatory zones (data/regzones)

Dane warstw „Strefy i trasa” na mapie (`regzones.js`, teksty w `i18n/`). **Tylko informacyjnie – nie zastępują
oficjalnych map, publikacji nautycznych ani przepisów. / For information only – not a substitute for official
charts, nautical publications or regulations.**

## Struktura / Structure

| Plik | Opis |
|---|---|
| `index.json` | Manifest regionów: dla każdej warstwy lista plików z etapem, zasięgiem (`extent` = W,S,E,N) i statusem `ok`/`empty`. Mapa wczytuje plik tylko gdy warstwa jest włączona i zasięg jest w widoku albo na trasie. |
| `catalog.json` | Katalog wszystkich ECA i obszarów specjalnych IMO (daty, status „od [data]”, etap, czy jest geometria). |
| `garbage_rules.json` | Tabela MARPOL zał. V: kategoria → poza / w obszarze specjalnym → zasada, min. odległość, warunki (PL/EN). |
| `stage1/*.geojson` | Etap 1 – Bałtyk i Morze Północne (46–68°N, 20°W–31°E). Generowane przez `tools/build_regzones.py`. |
| `stage1/bwm_north_sea_circ56.geojson` | Pusty – do uzupełnienia (BWM.2/Circ.56). |
| `stage2/eca.geojson`, `stage2/special_areas.geojson`, `stage2/loadlines.geojson` | Etap 2 – Europa: ECA Morza Śródziemnego; obszary specjalne Morza Śródziemnego i Czarnego (zał. I, V); linie ładunkowe 35°W–45°E, 25–82°N (bez obszaru Etapu 1). `tools/build_regzones_areas.py`. |
| `stage3/special_areas.geojson` | Etap 3 – świat: Morze Czerwone, Zatoki, Zatoka Adeńska, Antarktyka (zał. I, II, V), obszar Omanu, wody płd. Afryki Płd., Szersze Karaiby. `tools/build_regzones_areas.py`. |
| `stage2/eca_atlantic.geojson` | Etap 2 – ECA Morza Norweskiego i Płn.-Wsch. Atlantyku. `tools/build_regzones_eca.py`. |
| `stage3/eca.geojson` | Etap 3 – ECA Ameryki Płn. (Pacyfik, Atlantyk z Zatoką Meksykańską, Hawaje), ECA Karaibów USA, ECA Arktyki kanadyjskiej. `tools/build_regzones_eca.py`. |
| `sources/eca_appendix_vii.json` | Wszystkie punkty tych ECA przepisane z tekstów urzędowych (numer punktu, szerokość, długość w stopniach dziesiętnych) ze wskazaniem źródła. |
| `stage3/loadlines.geojson` | Pusty – opis braków w `metadata.todo_*` i w `index.json` (`missing_*`). |
| `stage2/tiles/*.geojson`, `stage3/tiles/*.geojson` | Warstwy D i E dla całego świata w kaflach 15°×15° (bez obszaru Etapu 1), ładowane od powiększenia 4 (`minzoom`) albo wzdłuż trasy. `tools/build_regzones_tiles.py`. |

Pola cech: `id`, `layer`, `rule`, `style`, `annex` (B), `pollutants` i `in_effect` (A), `seasons` (C), `band` (E),
`from` (data, od której obszar zacznie obowiązywać – mapa pokaże „od [data]”), `sources`, `calc` (nieprzycięty
wielokąt dla planera) oraz pary dwujęzyczne `name_pl/name_en`, `type_*`, `legal_basis_*`, `boundary_*`,
`requirements_*`, `effective_*`, `warn_*`, `uncertain_*`, `geometry_note_*`.

Generowanie Etapu 1:

```
git clone --depth 1 --filter=blob:none --sparse https://github.com/nvkelso/natural-earth-vector
git -C natural-earth-vector sparse-checkout set --no-cone /geojson/ne_10m_land.geojson \
    /geojson/ne_10m_minor_islands.geojson /geojson/ne_10m_bathymetry_K_200.geojson
pip install shapely pyproj
python3 tools/build_regzones.py natural-earth-vector          # Etap 1 (~1,5 min)
python3 tools/build_regzones_areas.py natural-earth-vector    # Etapy 2–3: obszary z granic w przepisach (~10 s)
python3 tools/build_regzones_tiles.py natural-earth-vector    # Etapy 2–3: kafle D i E, przepisuje wpisy w index.json (~3 min, 4 rdzenie)
python3 tools/build_regzones_eca.py natural-earth-vector      # ECA z dodatku VII (Ameryka Płn., Karaiby USA, Arktyka, M. Norweskie, Płn.-Wsch. Atlantyk; ~10 s)
```

Etapy 2–3 używają tych samych plików Natural Earth. Koniec granicy Szerszych Karaibów (4,039°N 51,683°W) odczytano
raz z `ne_10m_admin_0_countries.geojson` i wpisano do skryptu.

## Metoda i dokładność

- Granice morskie wyłącznie z tekstu przepisów (współrzędne w `tools/build_regzones.py` obok cytatu). Zamknięcia
  „po wybrzeżu” to punkty pomocnicze na lądzie (skrypt sprawdza, że leżą na lądzie), potem przycięcie linią brzegową.
- Linia brzegowa: Natural Earth 1:10m (domena publiczna), dokładność położenia rzędu 1 km; geometria wyświetlana
  uproszczona o ok. 0,5–0,9 km. Granica w Limfjordzie umowna.
- Odległości od lądu (BWM 50/200 Mm, odpady 3/12/100 Mm): bufor wokół lądu z wyspami w odwzorowaniu LAEA Europe
  (EPSG:3035), błąd odwzorowania <1–2%. Przepisy liczą „najbliższy ląd” od linii podstawowych, mapa – od linii
  brzegowej, więc prawna odległość bywa mniejsza. Łącznie błąd rzędu 1–3 km (strefy 3/12 Mm) i kilku Mm (50/200 Mm).
- Głębokość 200 m: izobata Natural Earth (`ne_10m_bathymetry_K_200`), generalizowana.
- Etapy 2–3, obszary: linia z przepisu (odcinek między punktami, równoleżnik, południk; loksodromy rysowane w
  odwzorowaniu Merkatora) przecina wodę Natural Earth i jest przedłużona do lądu na obu końcach; obszar = część wody
  z punktem kontrolnym w środku. Wieloboki podane listą punktów (Oman, płd. Afryka) = wielobok minus ląd. Geometria
  wyświetlana uproszczona o ok. 1 km; `calc` = obszar poszerzony o ok. 5 km i odcięty na liniach prawnych (porty).
- ECA z dodatku VII (`tools/build_regzones_eca.py`): punkty łączone liniami geodezyjnymi WGS84 (zagęszczenie co 10 km).
  Hawaje i Karaiby USA = wielobok minus ląd. Pacyfik, Atlantyk, Arktyka kanadyjska = woda między linią a brzegiem.
  Morze Norweskie i Płn.-Wsch. Atlantyk = wielobok zamknięty liniami pomocniczymi poprowadzonymi po lądzie (Skandynawia;
  Wielka Brytania, Francja, Hiszpania – skrypt sprawdza, że leżą na lądzie), na morzu tylko granice z przepisu:
  4°W, 5°W i 48°30′N (granica obszaru Morza Północnego), linia Trafalgar–Spartel, punkty 174→51 i 50→23 granicy
  Arktyki kanadyjskiej (dodatek VII, ust. 7.6–7.7). Skrypt sprawdza punkty kontrolne po obu stronach każdej granicy.
  Punkty Ameryki Płn. porównano z OCR rezolucji MEPC.190(60): 242 z 253 zgodne, 11 różnic to błędy OCR (7→1).
- Etapy 2–3, kafle D i E: bufor wokół lądu w odwzorowaniu azymutalnym równoodległościowym ze środkiem w każdym kaflu
  15° (błąd skali <0,5%); ląd uproszczony o ok. 1 km (3 i 12 Mm) lub 5 km (50–200 Mm). Dokładność rzędu 2–5 km.

## Źródła / Sources

| Warstwa | Źródło | Link | Licencja | Zasięg | Status |
|---|---|---|---|---|---|
| wszystkie | Natural Earth 1:10m (ląd, wyspy, batymetria) | https://github.com/nvkelso/natural-earth-vector | domena publiczna | świat | jest |
| A, B | MARPOL – definicje obszarów (Bałtyk, M. Północne, wody NW Europy), tekst za 33 CFR 151.06 | https://www.law.cornell.edu/cfr/text/33/151.06 | tekst urzędowy USA | Etap 1 | jest |
| A, B | MEPC.1/Circ.778/Rev.5 – daty wszystkich ECA i obszarów specjalnych | https://www.register-iri.com/wp-content/uploads/MEPC.1-Circ.778-Rev.5.pdf | dokument IMO (cytowane fakty) | świat (bez geometrii) | jest |
| A | IMO – prawidło 14 (0,10% S) | https://www.imo.org/en/ourwork/environment/pages/sulphur-oxides-(sox)-%E2%80%93-regulation-14.aspx | j.w. | – | jest |
| A | ECA Płn.-Wsch. Atlantyku (MEPC.407(84)) – daty | https://www.dnv.com/news/2026/north-east-atlantic-joins-the-expanding-network-of-ecas/ | artykuł DNV | Etap 2 | daty: jest (do potwierdzenia w rezolucji); geometria: brakuje |
| A | ECA Morza Śródziemnego – MARPOL zał. VI dodatek VII ust. 4, rezolucja MEPC.361(79) | https://wwwcdn.imo.org/localresources/en/OurWork/Environment/Documents/annex/resolution%20MEPC%20361(79).pdf (kopia: https://www.bundeskanzleramt.gv.at/dam/jcr:0b836a09-0902-4a15-b6e4-c9d2d3126a15/61_10_beilage_en_3_6.pdf) | dokument IMO | Etap 2 | jest |
| A | ECA Ameryki Płn. – MEPC.190(60), dodatek VII ust. 1–3 (47+206+45 pkt; tekst punktów za irlandzkim S.I. 383/2011, który powtarza dodatek VII) | https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.190%2860%29.pdf, https://www.irishstatutebook.ie/eli/2011/si/383/made/en/html | dokument IMO; akt urzędowy Irlandii | Etap 3 | jest |
| A | ECA Karaibów USA – MEPC.202(62) (55 pkt; tekst za S.I. 35/2013) | https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.202%2862%29.pdf, https://www.irishstatutebook.ie/eli/2013/si/35/made/en/html | dokument IMO; akt urzędowy Irlandii | Etap 3 | jest |
| A | ECA Arktyki kanadyjskiej i Morza Norweskiego – MEPC.392(82) (179 pkt); Morze Norweskie = zał. II prawidło 13.9.4, MEPC.315(74) (29 pkt) | https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.392(82).pdf, https://wwwcdn.imo.org/localresources/en/KnowledgeCentre/IndexofIMOResolutions/MEPCDocuments/MEPC.315(74).pdf | dokumenty IMO | Etap 2–3 | jest |
| A | ECA Płn.-Wsch. Atlantyku – MEPC.407(84) (157 pkt + odcinki granicy Arktyki kanadyjskiej) | https://ltsa.lrv.lt/public/canonical/1787556830/2290/MEPC.407(84).pdf | dokument IMO (kopia litewskiej administracji morskiej) | Etap 2 | jest; data wymogów SOx (1.09.2028) tylko wg DNV – do potwierdzenia |
| B | Obszary specjalne: Morze Śródziemne, Czarne, Czerwone, Zatoki, Zatoka Adeńska, Antarktyka, obszar Omanu, wody płd. Afryki Płd., Szersze Karaiby – tekst za 33 CFR 151.06 | https://www.law.cornell.edu/cfr/text/33/151.06 | tekst urzędowy USA | Etap 2–3 | jest |
| B | Koniec granicy Szerszych Karaibów („wschodnia granica Gujany Francuskiej”) – granica państw Natural Earth admin-0 | https://github.com/nvkelso/natural-earth-vector | domena publiczna | Etap 3 | jest (do weryfikacji) |
| C | ICLL 1966 zał. II – tekst za 46 CFR 42.30-5 / 42.30-30 / 42.30-35 | https://www.law.cornell.edu/cfr/text/46/42.30-5 | tekst urzędowy USA | Etap 1 | jest |
| C | Strefy Europy: strefy I/II, WNA, letnia, tropikalna, Morze Śródziemne i Czarne – 46 CFR 42.30-5, -15, -25, -30, -35 | https://www.law.cornell.edu/cfr/46/part-42/subpart-42.30 | tekst urzędowy USA | Etap 2 | jest |
| C | Przylądek Toriñana (Cabo Touriñán) 43°02′N 9°18′W | https://en.wikipedia.org/wiki/List_of_extreme_points_of_Spain | CC BY-SA | Etap 2 | jest (do weryfikacji na mapie) |
| C | Przylądek Sicié 43,0461°N 5,8589°E | https://sea-seek.com/en/Cap-Sicie | cytowane fakty | Etap 2 | jest (do weryfikacji na mapie) |
| C | Strefy poza Europą – granice opisane nazwami miejsc bez współrzędnych (lista w `stage3/loadlines.geojson`) | https://www.law.cornell.edu/cfr/46/part-42/subpart-42.30 | tekst urzędowy USA | Etap 3 | brakuje |
| D | Konwencja BWM, prawidło B-4.1 | https://www.imo.org/en/ourwork/environment/pages/bwmconventionandguidelines.aspx | cytowane fakty | – | jest |
| D | D-2 od 8.09.2024, koniec wymiany – Duński Urząd Morski | https://www.dma.dk/guides/guidance-on-exchange-and-treatment-of-ballast-water | cytowane fakty | – | jest |
| D | HELCOM Guide to Alien Species and BWM (2014), s. 22–25 | https://helcom.fi/wp-content/uploads/2019/08/HELCOM-Guide-to-Alien-Species-and-Ballast-Water-Management-in-the-Baltic-Sea.pdf | cytowane fakty | Bałtyk | jest |
| D | BWM.2/Circ.56 – obszary wymiany na Morzu Północnym | https://www.hbh.bremen.de/sixcms/media.php/13/North-Sea-Ballast-Water-Exchange-Areas.pdf | dokument IMO | M. Północne | brakuje |
| E | IMO – Simplified overview of the discharge provisions of the revised MARPOL Annex V | https://wwwcdn.imo.org/localresources/en/OurWork/Environment/Documents/Simplified%20overview%20of%20the%20discharge%20provisions%20of%20the%20revised%20MARPOL%20Annex%20V.pdf | dokument IMO | świat | jest |
| E | ILT (NL) – Summary of restrictions to discharge of garbage | https://english.ilent.nl/topics/developments-legislation-seagoing-vessels/annex-v-marpol | dokument administracji | świat | jest |
| D, E | Kafle odległości od lądu – wyliczone z Natural Earth | https://github.com/nvkelso/natural-earth-vector | domena publiczna | świat | jest |

## Etapy 2–3 – co zrobiono i czego brakuje

Zrobione: wszystkie ECA (Bałtyk, M. Północne, M. Śródziemne, M. Norweskie, Płn.-Wsch. Atlantyk, Ameryka Płn., Karaiby USA,
Arktyka kanadyjska); wszystkie obszary specjalne z MEPC.1/Circ.778/Rev.5; linie ładunkowe Europy; warstwy D i E dla całego
świata (kafle).

Brakuje (pliki puste lub opis w `metadata.missing_*`):
- A: data wymogów SOx w ECA Płn.-Wsch. Atlantyku (1.09.2028) – nie ma jej w tekście MEPC.407(84), podana za DNV.
  Zamknięcie tej ECA od strony lądu (Wielka Brytania, Francja, Hiszpania) to linie pomocnicze – do weryfikacji na mapie.
- C: strefy poza Europą – zał. II ICLL opisuje je m.in. nazwami miejsc bez współrzędnych (Cape Tres Puntas, Valparaíso,
  Santos, Cape Grim, Port Darwin, Hong Kong, Wakkanai i inne – lista w `stage3/loadlines.geojson`). Potrzebne pozycje
  z oficjalnych publikacji (Sailing Directions, mapy morskie).
- D: BWM.2/Circ.56 (historyczne obszary wymiany na Morzu Północnym) – plik ze współrzędnymi niedostępny.
- Do weryfikacji: Ras si Ane (33 CFR podaje 12°8,5′N i 12°28,5′N – użyto 12°28,5′N), punkt Kanału Sueskiego
  „32°32′62″E” (literówka w źródle – użyto 32°33′02″E), Morze Azowskie w obszarze Morza Czarnego, granice Morza
  Śródziemnego dla linii ładunkowych (przyjęto granice obszaru specjalnego), data zał. II w Antarktyce.

## Terminy do weryfikacji tłumaczenia (PL)

| EN (IMO) | PL użyte na mapie | Status |
|---|---|---|
| International Convention for the Prevention of Pollution from Ships (MARPOL) | Międzynarodowa konwencja o zapobieganiu zanieczyszczaniu morza przez statki (MARPOL) | do weryfikacji |
| Emission Control Area (ECA) | obszar kontroli emisji (ECA) | do weryfikacji |
| Special Area | obszar specjalny | do weryfikacji |
| North West European waters | wody Europy Północno-Zachodniej | do weryfikacji |
| International Convention on Load Lines, 1966 | Międzynarodowa konwencja o liniach ładunkowych, 1966 | do weryfikacji |
| Summer zone / Winter seasonal zone / seasonal area | strefa letnia / zimowa strefa sezonowa / obszar sezonowy | do weryfikacji |
| Summer (S) / Winter (W) / Winter North Atlantic (WNA) load line | linia letnia (S) / zimowa (W) / zimowa północnoatlantycka (WNA) | do weryfikacji |
| BWM Convention (Ballast Water Management) | konwencja BWM (o kontroli i postępowaniu ze statkowymi wodami balastowymi i osadami) | do weryfikacji |
| ballast water exchange / D-1, D-2 standard | wymiana wód balastowych / standard D-1, D-2 | do weryfikacji |
| nearest land | najbliższy ląd | do weryfikacji |
| en route | statek w drodze | do weryfikacji |
| comminuted or ground food waste | odpady żywnościowe rozdrobnione lub zmielone | do weryfikacji |
| cargo residues | pozostałości ładunku | do weryfikacji |
| cleaning agents and additives | środki czyszczące i dodatki | do weryfikacji |
| animal carcasses | zwłoki zwierząt | do weryfikacji |
| harmful to the marine environment (HME) | szkodliwe dla środowiska morskiego (HME) | do weryfikacji |
| exhaust gas cleaning system | płuczka spalin | do weryfikacji |
| adequate reception facilities | odpowiednie urządzenia odbiorcze | do weryfikacji |
| Tropical (T) load line / Tropical zone | linia tropikalna (T) / strefa tropikalna | do weryfikacji |
| Wider Caribbean region | region Szerszych Karaibów | do weryfikacji |
| Gulfs area | obszar Zatok | do weryfikacji |
| Southern South African waters | wody południowej Afryki Południowej | do weryfikacji |
| Oman area of the Arabian Sea | obszar Omanu na Morzu Arabskim | do weryfikacji |
| noxious liquid substances (NLS) | substancje ciekłe szkodliwe (NLS) | do weryfikacji |
