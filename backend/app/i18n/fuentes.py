"""Fichas de las fuentes (`datos/fuentes.json`) en gallego e inglés, por `fuente_id`.

El español es el original que carga el pipeline. Se traducen los campos descriptivos; los nombres de organismos y
las atribuciones que exige cada licencia («Fuente: INE», «Fonte dos datos: Xunta de Galicia») se dejan como los
pide el titular. Las cifras son las mismas que en el original: solo cambia el formato.
"""
from __future__ import annotations

F = dict[str, str]

FUENTES: dict[str, dict[str, F]] = {
    "gl": {
        "oficina-peregrino": {
            "nombre": "Estatísticas de peregrinos (compostelas por ruta, lugar de inicio e mes)",
            "organismo": "Oficina de Acollida ao Peregrino, S.A.M.I. Catedral de Santiago",
            "licencia": "Sen licenza aberta: o aviso legal reserva todos os dereitos. Só se usan totais agregados "
                        "citando a fonte; autorización pendente de solicitar.",
            "fecha_datos": "2023-2025 (ano completo)",
            "metodo": "Transcrición manual do panel público (Power BI, sen descarga). Totais por ruta, por lugar de "
                      "inicio en Galicia e por mes.",
            "limitaciones": "Conta compostelas, non peregrinos: é un mínimo (non inclúe a quen non a pide nin a quen "
                            "camiña cara a fóra de Santiago). A Oficina revisa as cifras á baixa co tempo (2025: "
                            "530.987 anunciados, 530.716 hoxe).",
        },
        "modelo-flujo": {
            "nombre": "Peregrinos que pasan por cada tramo",
            "organismo": "Estimación propia",
            "licencia": "O mesmo uso que os datos de orixe",
            "atribucion": "Estimación do modelo a partir de datos da Oficina do Peregrino",
            "metodo": "Cada lugar de inicio oficial en Galicia suma as súas compostelas aos tramos entre el e "
                      "Santiago (camiño máis curto pola rede da ruta). O resto do total oficial da ruta entra pola "
                      "fronteira galega. As rutas que se xuntan suman os seus fluxos augas abaixo.",
            "limitaciones": "Supón que todos os peregrinos dun inicio percorren o camiño máis curto. Non reparte os "
                            "inicios de fóra de Galicia entre variantes. Algunhas variantes quedan sen fluxo "
                            "asignado. É un mínimo, coma as compostelas.",
        },
        "ine-padron": {
            "nombre": "Cifras oficiais de poboación dos concellos (padrón)",
            "fecha_datos": "1 de xaneiro de 2026",
            "metodo": "Operación 22, táboa 29005, filtro Sexo: Total. Descarga pola API JSON do INE.",
            "limitaciones": "Poboación empadroada, non poboación estacional.",
        },
        "ine-dirce": {
            "nombre": "Directorio Central de Empresas: empresas por concello",
            "fecha_datos": "1 de xaneiro de 2025",
            "metodo": "Operación 52, táboa 4721: total CNAE e rama «comercio, transporte e hostalaría».",
            "limitaciones": "Conta empresas polo seu domicilio, non establecementos. O INE non publica a cifra nalgúns "
                            "concellos pequenos.",
        },
        "ine-adrh": {
            "nombre": "Atlas de Distribución de Renda dos Fogares: renda neta media por persoa",
            "metodo": "Táboa 30824, indicador renda neta media por persoa, por concello e por sección censual.",
            "limitaciones": "Renda das persoas residentes, non de quen visita.",
        },
        "ine-censo-rejilla": {
            "nombre": "Censo de poboación 2021 en grella de 1 km e seccións censuais",
            "fecha_datos": "2021, actualizado co padrón municipal",
            "metodo": "Poboación de cada cela de 1 km escalada pola variación do padrón do seu concello. Poboación a "
                      "2 e 5 km de cada tramo.",
            "limitaciones": "Reparto dentro do concello de 2021.",
        },
        "ine-eoa": {
            "nombre": "Enquisa de Ocupación en Albergues: grao de ocupación por prazas, Galicia",
            "fecha_datos": "novembro de 2023 a outubro de 2026 (mensual)",
            "metodo": "Operación 328, táboa 9667, serie EOT24415 (Galicia, grao de ocupación por prazas). Úsase a "
                      "media de cada mes do ano nos tres últimos anos como ocupación de referencia.",
            "limitaciones": "Media de todos os albergues de Galicia abertos ese mes, non dun punto concreto do Camiño. "
                            "Os meses recentes son provisionais.",
        },
        "ine-etcl": {
            "nombre": "Enquisa Trimestral de Custo Laboral: custo laboral por traballador",
            "fecha_datos": "2025-T3 a 2026-T2 (media de catro trimestres)",
            "metodo": "Operación 303, táboa 6033: servizos de aloxamento, servizos de comidas e bebidas, comercio "
                      "polo miúdo. Total estatal.",
            "limitaciones": "Euros por traballador e mes, incluídos os de tempo parcial (non por equivalente a xornada "
                            "completa). Total estatal, non Galicia.",
        },
        "ine-eee": {
            "nombre": "Estatística Estrutural de Empresas (servizos e comercio): marxes e gastos por actividade",
            "metodo": "Operacións 130 e 256, táboas 36179, 36187, 36194 e 36202: cifra de negocios, compras, gastos de "
                      "persoal, excedente bruto de explotación e desagregación dos servizos exteriores (arrendamentos, "
                      "subministracións, reparacións…) das actividades 55, 56 e 47 e de 5520, 5610 e 5630. Consumos = "
                      "compras − servizos exteriores.",
            "limitaciones": "Total estatal de todo o sector: serve de referencia, non describe un negocio do Camiño.",
        },
        "ine-vte": {
            "nombre": "Medición do número de vivendas turísticas (VTE): vivendas e prazas por concello",
            "fecha_datos": "maio de 2026",
            "metodo": "Operación 410, táboa 39363: vivendas turísticas e prazas anunciadas en plataformas por concello "
                      "galego. Achega poboación flotante non peregrina ao modelo de demanda local.",
            "limitaciones": "Reflicte oferta anunciada en plataformas nun mes de referencia, non ocupación efectiva "
                            "nin peregrinos.",
        },
        "ine-codem-dinamismo": {
            "nombre": "Conxuntura Demográfica de Empresas (CODEM): altas, baixas e crecemento neto municipal",
            "fecha_datos": "2026-T1 a 2026-T3 (media trimestral)",
            "metodo": "Operación 426, táboas 82132 (empresas con asalariados) e 82139 (traballadores autónomos): media "
                      "das taxas trimestrais de altas, baixas e crecemento neto de cada concello.",
            "limitaciones": "Agrupa todos os sectores de actividade dentro de cada concello; en concellos moi pequenos "
                            "as taxas oscilan máis.",
        },
        "ine-codem-supervivencia": {
            "nombre": "Conxuntura Demográfica de Empresas (CODEM): supervivencia por cohortes e sector",
            "fecha_datos": "Cohorte 1 de xaneiro de 2026 (seguimento a 3 trimestres, 2026-T1 a 2026-T3)",
            "metodo": "Operación 426, táboa 82129: porcentaxe de empresas activas da cohorte do 1 de xaneiro de 2026 "
                      "(de 5 e menos anos e total) que seguen activas ao 1.º, 2.º e 3.º trimestre, por provincia galega "
                      "e división CNAE (47 comercio, 55 aloxamento, 56 comidas e bebidas).",
            "limitaciones": "Dato provincial e por división CNAE a 2 díxitos; a serie publicada de 2026 cobre tres "
                            "trimestres (9 meses).",
        },
        "ine-emcr": {
            "nombre": "Estatística de Migracións e Cambios de Residencia (EMCR): saldo migratorio municipal",
            "metodo": "Operación 455, táboa 69767: saldo migratorio total (ambos sexos) por concello, relativizado por "
                      "1.000 habitantes do padrón.",
            "limitaciones": "Reflicte cambios de residencia empadroados no ano de referencia, non poboación estacional.",
        },
        "mivau-serpavi": {
            "nombre": "Sistema Estatal de Referencia do Prezo do Aluguer de Vivenda (SERPAVI)",
            "organismo": "Ministerio de Vivenda e Axenda Urbana",
            "metodo": "Renda mensual e superficie dos contratos de aluguer de vivenda colectiva declarados á Axencia "
                      "Tributaria, por concello: mediana e percentís 25 e 75. €/m² = renda / superficie mediana. "
                      "Concellos con moi poucos contratos: mediana dos da súa provincia e tamaño. Axustado a contrato "
                      "novo coas fianzas da Xunta (cociente por tamaño de concello ou nas sete cidades).",
            "limitaciones": "É aluguer de vivenda, non de locais: o dun local estímase coa relación local/piso do "
                            "Catastro. Os contratos son de 2024 e moitos son antigos; o axuste a contrato novo é unha "
                            "estimación.",
        },
        "mivau-valor-tasado": {
            "nombre": "Valor taxado da vivenda libre por provincia",
            "organismo": "Ministerio de Vivenda e Axenda Urbana",
            "fecha_datos": "2026, 2.º trimestre",
            "metodo": "€/m² da vivenda libre taxada en cada provincia galega, repartido entre concellos en proporción "
                      "ao seu aluguer por m² (SERPAVI) fronte á media provincial ponderada por contratos.",
            "limitaciones": "Só hai dato provincial. As taxacións saen de vivendas hipotecadas, máis novas e urbanas "
                            "ca a media: nos núcleos rurais o prezo real adoita ser menor. Non hai serie oficial de "
                            "prezo de locais por concello.",
        },
        "xunta-fianzas": {
            "nombre": "Fianzas dos alugueiros: contratos asinados en 2024",
            "licencia": "Cita de datos publicados; non se localizou unha licenza aberta",
            "fecha_datos": "2024 (datos de avance)",
            "metodo": "Importe medio por m² dos contratos novos de aluguer de vivenda por tamaño de concello e nas sete "
                      "cidades, transcrito a datos/costes/fianzas_xunta_2024.csv. Úsase o seu cociente con SERPAVI "
                      "para pasar de todos os contratos a un novo.",
            "limitaciones": "Datos de avance de 2024. Só vivenda; non hai desagregación por concello fóra das sete "
                            "cidades.",
        },
        "catastro-estadistica": {
            "nombre": "Estatística catastral urbana por distrito censual e uso",
            "organismo": "Dirección General del Catastro",
            "licencia": "Reprodución autorizada citando a fonte",
            "metodo": "Número de inmobles, superficie media e valor catastral medio por m² de vivenda colectiva e uso "
                      "comercial en cada distrito censual, agregados por concello ponderando pola superficie. "
                      "Relación local/piso = valor do m² comercial / o de vivenda colectiva do mesmo concello (mesma "
                      "ponencia de valores), entre 0,6 e 2,5.",
            "limitaciones": "O valor catastral non é prezo de mercado e as ponencias de cada concello son de anos "
                            "distintos: só se usa o cociente dentro de cada concello. Con menos de 4 locais non hai "
                            "dato e tómase 1.",
        },
        "reat": {
            "nombre": "Rexistro de Empresas e Actividades Turísticas (aloxamentos)",
            "fecha_datos": "1 de novembro de 2026 (e copia de marzo de 2025 para as altas)",
            "metodo": "Albergues turísticos, pensións, hoteis e turismo rural coas súas prazas. Cada aloxamento "
                      "asígnase ao tramo máis próximo a 300 m ou menos.",
            "limitaciones": "Non se publica o nome do titular (minimización RXPD). A copia de marzo de 2025 está "
                            "cortada na última liña. Non inclúe a rede pública de albergues da Xunta se non está "
                            "inscrita.",
        },
        "osm": {
            "nombre": "OpenStreetMap: trazados das rutas, bares, restaurantes, tendas e farmacias",
            "organismo": "Colaboradores de OpenStreetMap (extracto de Geofabrik)",
            "fecha_datos": "29 de novembro de 2026 (e extractos de xaneiro de 2023 e 2024 para as altas)",
            "metodo": "Relacións de ruta do Camiño e puntos con amenity/shop/tourism. Cada negocio asígnase ao tramo "
                      "máis próximo a 300 m ou menos.",
            "limitaciones": "Cobertura desigual: un negocio que ninguén mapeou non existe para o modelo. Unha alta en "
                            "OSM pode ser un negocio antigo mapeado tarde.",
        },
        "feaacs-etapas": {
            "nombre": "Etapas de referencia",
            "licencia": "Tómanse só os nomes dos finais de etapa (feitos)",
            "atribucion": "Etapas segundo a FEAACS",
            "metodo": "Lugares de final de etapa situados en OpenStreetMap; os km mídense sobre o eixe de cada ruta.",
            "limitaciones": "Unha etapa de referencia non é oficial: cada peregrino reparte o seu camiño.",
        },
        "modelo-oportunidad": {
            "nombre": "Modelo espacial e probabilístico (oferta esperada, Huff, Empirical Bayes e apertura)",
            "organismo": "Estimación propia",
            "licencia": "O mesmo uso que os datos de orixe",
            "atribucion": "Estimación do modelo",
            "fecha_datos": "aperturas 2024-2026",
            "metodo": "Comparativa de 4 modelos de oferta esperada (gañador: LightGBM Poisson monotónico, fóra de "
                      "mostra por Camiño) + clasificadores calibrados de apertura con ablación, slices e TreeSHAP local. "
                      "Axustado ao simulador mediante cota gravitatoria de Huff, regularización Empirical Bayes sobre "
                      "completitude OSM, contrafactual de demanda local e simulación Monte Carlo correlacionada (2.500 "
                      "traxectorias).",
            "limitaciones": "O índice mide afinidade de aperturas e o simulador estima rangos e probabilidades a partir "
                            "de datos públicos; non substitúe un plan de empresa nin os datos reais do local.",
        },
        "ref-albergue-xunta": {
            "nombre": "Prezo da rede pública de albergues da Xunta",
            "organismo": "Xunta de Galicia (fontes secundarias)",
            "licencia": "Cita dun feito publicado",
            "atribucion": "Prezo público dos albergues da Xunta",
            "metodo": "10 € por persoa e noite, segundo varias fontes secundarias coincidentes.",
            "limitaciones": "Non se localizou a disposición do DOG que fixa a tarifa.",
        },
        "ref-albergues-cyl": {
            "nombre": "Estudo sobre ocupación de albergues do Camiño Francés 2025",
            "licencia": "Cita dun estudo publicado",
            "metodo": "Gasto medio por noite en albergue: 13,62 € (2024) e 13,00 € (2025); con outros servizos, "
                      "19,75 € e 22,02 €.",
            "limitaciones": "Castela e León, non Galicia; mestura albergues públicos e privados.",
        },
        "ref-gasto-usc": {
            "nombre": "Gasto diario do peregrino",
            "organismo": "Universidade de Santiago de Compostela (fonte secundaria)",
            "licencia": "Cita dun feito publicado",
            "atribucion": "Estudo da USC (2021-2022) citado por Correos",
            "metodo": "Uns 50 € ao día de media; o 61 % do gasto en comida e bebida (Turismo de Galicia, 2017).",
            "limitaciones": "Non se localizou o informe orixinal. Non hai un estudo oficial galego recente coa súa "
                            "mostra publicada.",
        },
        "ref-consello-contas": {
            "nombre": "Auditoría operativa da rede pública de albergues (Xacobeo S.A.)",
            "organismo": "Consello de Contas de Galicia (fontes secundarias)",
            "licencia": "Cita dun feito publicado",
            "atribucion": "Consello de Contas, datos de 2023",
            "metodo": "Ocupación media da rede pública arredor do 20 % e custo de funcionamento duns 18,5 € por noite.",
            "limitaciones": "Cifras tomadas da prensa; non se puido descargar o informe orixinal.",
        },
        "supuesto": {
            "nombre": "Suposto editable",
            "organismo": "Valor por defecto da plataforma, para que a persoa usuaria o cambie",
            "atribucion": "Suposto",
            "metodo": "Valor razoable a partir das referencias citadas; non é un dato.",
            "limitaciones": "Debe substituírse polo dato do propio proxecto (orzamento, aluguer, carta de prezos).",
        },
    },
    "en": {
        "oficina-peregrino": {
            "nombre": "Pilgrim statistics (Compostelas by route, starting point and month)",
            "organismo": "Pilgrim's Reception Office, Holy Apostolic Metropolitan Cathedral of Santiago",
            "licencia": "No open licence: the legal notice reserves all rights. Only aggregated totals are used, "
                        "citing the source; permission still to be requested.",
            "fecha_datos": "2023-2025 (full years)",
            "metodo": "Manual transcription of the public dashboard (Power BI, no download). Totals by route, by "
                      "starting point in Galicia and by month.",
            "limitaciones": "It counts Compostela certificates, not pilgrims, so it is a minimum (it leaves out those "
                            "who do not ask for one and those walking away from Santiago). The Office revises its "
                            "figures downwards over time (2025: 530,987 announced, 530,716 today).",
        },
        "modelo-flujo": {
            "nombre": "Pilgrims passing each segment",
            "organismo": "Own estimate",
            "licencia": "Same terms as the source data",
            "atribucion": "Model estimate based on Pilgrim's Office data",
            "metodo": "Each official starting point in Galicia adds its Compostelas to the segments between it and "
                      "Santiago (shortest path along the route network). The rest of the route's official total "
                      "enters at the Galician border. Routes that merge add up their flows downstream.",
            "limitaciones": "Assumes every pilgrim from a starting point takes the shortest path. Starts outside "
                            "Galicia are not split between variants. Some variants have no flow assigned. Like the "
                            "Compostelas, it is a minimum.",
        },
        "ine-padron": {
            "nombre": "Official population figures by municipality (municipal register)",
            "fecha_datos": "1 January 2026",
            "metodo": "Operation 22, table 29005, filter Sex: Total. Downloaded through the INE JSON API.",
            "limitaciones": "Registered residents, not seasonal population.",
        },
        "ine-dirce": {
            "nombre": "Central Business Register: companies by municipality",
            "fecha_datos": "1 January 2025",
            "metodo": "Operation 52, table 4721: CNAE total and the “trade, transport and hospitality” branch.",
            "limitaciones": "Counts companies by registered address, not premises. INE does not publish the figure for "
                            "some small municipalities.",
        },
        "ine-adrh": {
            "nombre": "Household Income Distribution Atlas: average net income per person",
            "metodo": "Table 30824, average net income per person, by municipality and census section.",
            "limitaciones": "Income of residents, not of visitors.",
        },
        "ine-censo-rejilla": {
            "nombre": "2021 Population Census on a 1 km grid and census sections",
            "fecha_datos": "2021, updated with the municipal register",
            "metodo": "Population of each 1 km cell scaled by the change in its municipality's register. Population "
                      "within 2 and 5 km of each segment.",
            "limitaciones": "Distribution within the municipality as of 2021.",
        },
        "ine-eoa": {
            "nombre": "Hostel Occupancy Survey: bed occupancy rate, Galicia",
            "fecha_datos": "November 2023 to October 2026 (monthly)",
            "metodo": "Operation 328, table 9667, series EOT24415 (Galicia, bed occupancy rate). The average of each "
                      "calendar month over the last three years is used as the reference occupancy.",
            "limitaciones": "Average of all Galician hostels open that month, not of a specific spot on the Way. "
                            "Recent months are provisional.",
        },
        "ine-etcl": {
            "nombre": "Quarterly Labour Cost Survey: labour cost per worker",
            "fecha_datos": "2025-Q3 to 2026-Q2 (average of four quarters)",
            "metodo": "Operation 303, table 6033: accommodation, food and beverage services, retail trade. Spain "
                      "total.",
            "limitaciones": "Euros per worker per month, part-time workers included (not per full-time equivalent). "
                            "Spain total, not Galicia.",
        },
        "ine-eee": {
            "nombre": "Structural Business Statistics (services and retail): margins and costs by activity",
            "metodo": "Operations 130 and 256, tables 36179, 36187, 36194 and 36202: turnover, purchases, staff costs, "
                      "gross operating surplus and breakdown of external services (rent, utilities, repairs…) of "
                      "activities 55, 56 and 47 and of 5520, 5610 and 5630. Cost of goods = purchases − external "
                      "services.",
            "limitaciones": "Spain total for the whole sector: a benchmark, not a description of a business on the "
                            "Way.",
        },
        "ine-vte": {
            "nombre": "Tourist Dwellings Measurement (VTE): dwellings and bed-places by municipality",
            "fecha_datos": "May 2026",
            "metodo": "Operation 410, table 39363: tourist dwellings and bed-places listed on platforms per Galician "
                      "municipality. Feeds non-pilgrim seasonal visitors into the local demand model.",
            "limitaciones": "Measures platform-listed supply in a reference month, not actual occupancy or pilgrims.",
        },
        "ine-codem-dinamismo": {
            "nombre": "Business Demography Trends (CODEM): municipal births, deaths and net growth",
            "fecha_datos": "2026-Q1 to 2026-Q3 (quarterly average)",
            "metodo": "Operation 426, tables 82132 (employer enterprises) and 82139 (self-employed workers): average "
                      "quarterly birth, death and net growth rates per municipality.",
            "limitaciones": "Aggregates all industries within each municipality; rates fluctuate more in very small "
                            "municipalities.",
        },
        "ine-codem-supervivencia": {
            "nombre": "Business Demography Trends (CODEM): cohort survival by province and sector",
            "fecha_datos": "1 January 2026 cohort (3-quarter follow-up, 2026-Q1 to 2026-Q3)",
            "metodo": "Operation 426, table 82129: share of active firms in the 1 January 2026 cohort (aged 5 years or "
                      "less, and all ages) still active after 1, 2 and 3 quarters, by Galician province and NACE "
                      "division (47 retail, 55 accommodation, 56 food and beverage).",
            "limitaciones": "Provincial level and 2-digit NACE division; the published 2026 series covers three "
                            "quarters (9 months).",
        },
        "ine-emcr": {
            "nombre": "Migration and Residential Change Statistics (EMCR): municipal net migration",
            "metodo": "Operation 455, table 69767: total net migration (both sexes) per municipality, scaled per 1,000 "
                      "registered residents.",
            "limitaciones": "Captures registered residential moves in the reference year, not seasonal visitors.",
        },
        "mivau-serpavi": {
            "nombre": "State Rental Price Reference System for housing (SERPAVI)",
            "organismo": "Ministry of Housing and Urban Agenda",
            "metodo": "Monthly rent and floor area of flat leases declared to the Tax Agency, by municipality: median "
                      "and 25th and 75th percentiles. €/m² = rent / median area. Municipalities with very few "
                      "leases: median of those in the same province and size band. Adjusted to a new lease with Xunta "
                      "deposit records (ratio by municipality size or in the seven cities).",
            "limitaciones": "It is residential rent, not commercial: premises are estimated with the Cadastre "
                            "premises/flat ratio. Leases are from 2024 and many are old; the new-lease adjustment is "
                            "an estimate.",
        },
        "mivau-valor-tasado": {
            "nombre": "Appraised value of open-market housing by province",
            "organismo": "Ministry of Housing and Urban Agenda",
            "fecha_datos": "2026, Q2",
            "metodo": "€/m² of appraised open-market housing in each Galician province, shared out among "
                      "municipalities in proportion to their rent per m² (SERPAVI) against the provincial average "
                      "weighted by leases.",
            "limitaciones": "Only provincial data exist. Appraisals come from mortgaged homes, newer and more urban "
                            "than average: in rural areas the real price is often lower. There is no official series "
                            "of commercial premises prices by municipality.",
        },
        "xunta-fianzas": {
            "nombre": "Rental deposits: leases signed in 2024",
            "licencia": "Citation of published data; no open licence was found",
            "fecha_datos": "2024 (preliminary)",
            "metodo": "Average amount per m² of new residential leases by municipality size and in the seven cities, "
                      "transcribed to datos/costes/fianzas_xunta_2024.csv. Its ratio to SERPAVI turns the price of "
                      "all leases into that of a new one.",
            "limitaciones": "Preliminary 2024 data. Housing only; no breakdown by municipality outside the seven "
                            "cities.",
        },
        "catastro-estadistica": {
            "nombre": "Urban cadastral statistics by census district and use",
            "organismo": "Directorate General for the Cadastre",
            "licencia": "Reproduction authorised with attribution",
            "metodo": "Number of properties, average area and average cadastral value per m² of flats and commercial "
                      "premises in each census district, aggregated by municipality weighting by area. "
                      "Premises/flat ratio = value per m² of commercial use / that of flats in the same "
                      "municipality (same valuation), between 0.6 and 2.5.",
            "limitaciones": "Cadastral value is not market price and each municipality was valued in a different "
                            "year: only the ratio within each municipality is used. With fewer than 4 premises there "
                            "is no figure and 1 is used.",
        },
        "reat": {
            "nombre": "Register of Tourism Businesses and Activities (accommodation)",
            "fecha_datos": "1 November 2026 (plus a March 2025 copy for openings)",
            "metodo": "Tourist hostels, guesthouses, hotels and rural tourism with their beds. Each establishment is "
                      "assigned to the nearest segment within 300 m.",
            "limitaciones": "The owner's name is not published (GDPR data minimisation). The March 2025 copy is cut "
                            "off on its last line. The Xunta's public hostel network is missing if it is not "
                            "registered.",
        },
        "osm": {
            "nombre": "OpenStreetMap: route lines, bars, restaurants, shops and pharmacies",
            "organismo": "OpenStreetMap contributors (Geofabrik extract)",
            "fecha_datos": "29 November 2026 (plus January 2023 and 2024 extracts for openings)",
            "metodo": "Camino route relations and points tagged amenity/shop/tourism. Each business is assigned to "
                      "the nearest segment within 300 m.",
            "limitaciones": "Uneven coverage: a business nobody has mapped does not exist for the model. A new entry "
                            "in OSM may be an old business mapped late.",
        },
        "feaacs-etapas": {
            "nombre": "Reference stages",
            "organismo": "Spanish Federation of Associations of Friends of the Camino de Santiago",
            "licencia": "Only the names of stage ends are used (facts)",
            "atribucion": "Stages according to FEAACS",
            "metodo": "Stage-end places located in OpenStreetMap; kilometres are measured along each route's axis.",
            "limitaciones": "A reference stage is not official: every pilgrim splits the walk their own way.",
        },
        "modelo-oportunidad": {
            "nombre": "Spatial and probabilistic model (expected supply, Huff, Empirical Bayes and openings)",
            "organismo": "Own estimate",
            "licencia": "Same terms as the source data",
            "atribucion": "Model estimate",
            "fecha_datos": "openings 2024-2026",
            "metodo": "Benchmark of 4 expected-supply models (winner: monotonic Poisson LightGBM, out-of-sample by "
                      "route) plus calibrated opening classifiers with ablation, slice analysis and local TreeSHAP. "
                      "Coupled to the simulator via Huff gravity share, Empirical Bayes shrinkage on OSM completeness, "
                      "local-demand counterfactual and correlated Monte Carlo simulation (2,500 trajectories).",
            "limitaciones": "The index measures opening affinity and the simulator estimates ranges and probabilities "
                            "from public data; it does not replace a business plan or real premises figures.",
        },
        "ref-albergue-xunta": {
            "nombre": "Price of the Xunta's public hostel network",
            "organismo": "Xunta de Galicia (secondary sources)",
            "licencia": "Citation of a published fact",
            "atribucion": "Public price of Xunta hostels",
            "metodo": "€10 per person per night, according to several matching secondary sources.",
            "limitaciones": "The DOG order setting the fee could not be found.",
        },
        "ref-albergues-cyl": {
            "nombre": "Study on hostel occupancy on the French Way, 2025",
            "organismo": "Regional Government of Castile and León",
            "licencia": "Citation of a published study",
            "metodo": "Average spend per night in a hostel: €13.62 (2024) and €13.00 (2025); with other services, "
                      "€19.75 and €22.02.",
            "limitaciones": "Castile and León, not Galicia; mixes public and private hostels.",
        },
        "ref-gasto-usc": {
            "nombre": "Pilgrims' daily spending",
            "organismo": "University of Santiago de Compostela (secondary source)",
            "licencia": "Citation of a published fact",
            "atribucion": "USC study (2021-2022) cited by Correos",
            "metodo": "About €50 a day on average; 61% of spending on food and drink (Turismo de Galicia, 2017).",
            "limitaciones": "The original report could not be found. There is no recent official Galician study with "
                            "its sample published.",
        },
        "ref-consello-contas": {
            "nombre": "Performance audit of the public hostel network (Xacobeo S.A.)",
            "organismo": "Galician Audit Office (secondary sources)",
            "licencia": "Citation of a published fact",
            "atribucion": "Consello de Contas, 2023 data",
            "metodo": "Average occupancy of the public network around 20% and running cost of about €18.50 per night.",
            "limitaciones": "Figures taken from the press; the original report could not be downloaded.",
        },
        "supuesto": {
            "nombre": "Editable assumption",
            "organismo": "Platform default, for the user to change",
            "atribucion": "Assumption",
            "metodo": "A reasonable value based on the references cited; it is not data.",
            "limitaciones": "Replace it with your own project's figure (budget, rent, price list).",
        },
    },
}
