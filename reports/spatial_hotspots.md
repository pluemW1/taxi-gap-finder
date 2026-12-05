# Spatial hotspots (KDE + DBSCAN)

- KDE over 96 camera locations: pink areas have relatively more pedestrians than taxis.
- DBSCAN (eps 1.5 km, min_samples 2) on the top-20% gap cameras per slot found 10 zone(s):
  - **M1** (morning): 4 cameras, mean gap 1.67 - Silom-Naradhiwas Intersection | Pathum Wan Intersection | Surasak Intersection
  - **M2** (morning): 3 cameras, mean gap 1.62 - Pra Tu Num Intersection | Footbridge near Soi Ratchaprarop 3 on Ratchaprarop Road | Footbridge near Dishongsaram Temple on Phetchaburi Road
  - **M3** (morning): 5 cameras, mean gap 1.41 - Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road | Thewet Intersection | Thewet Intersection
  - **M4** (morning): 3 cameras, mean gap 1.31 - In front of Klang Hospital on Luang Road | In front of bangkokbank Worachak Branch on Worachak Road | In front of Sai Panya School, Krung Kasem Road
  - **M5** (morning): 3 cameras, mean gap 1.17 - Footbridge near Soi Ratchadaphisek 3 on Ratchadaphisek Road | Footbridge near Soi Phetchaburi 38 on Phetchaburi Road | Footbridge near Soi Ratchadaphisek 7 on Ratchadaphisek Road
  - **A1** (afternoon): 3 cameras, mean gap 2.04 - Silom-Naradhiwas Intersection | Pathum Wan Intersection | Surasak Intersection
  - **A4** (afternoon): 3 cameras, mean gap 1.7 - In front of Klang Hospital on Luang Road | In front of bangkokbank Worachak Branch on Worachak Road | In front of Sai Panya School, Krung Kasem Road
  - **A5** (afternoon): 2 cameras, mean gap 1.43 - Pra Tu Num Intersection | Footbridge near Dishongsaram Temple on Phetchaburi Road
  - **A2** (afternoon): 7 cameras, mean gap 1.38 - Near Thanachart Bank Public Company Limited,Branch Bang Khunphrom on Sam Sen Road | Thewet Intersection | Aoo Tong Nok Intersection
  - **A3** (afternoon): 3 cameras, mean gap 1.35 - Ratchada-Sutthisan Intersection | Ratchada-Sutthisan Intersection | Footbridge near Soi Ratchadaphisek 14 on Ratchadaphisek Road

Caveat: 100 camera points only; surfaces between cameras are interpolated, not observed.