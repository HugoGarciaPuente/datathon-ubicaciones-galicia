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
            "nombre": "Estatística Estrutural de Empresas do sector servizos: marxes por actividade",
            "metodo": "Operación 130, táboa 36179: cifra de negocios, compras, gastos de persoal e excedente bruto "
                      "de explotación das actividades 5520, 5610 e 5630.",
            "limitaciones": "Total estatal de todo o sector: serve de referencia, non describe un negocio do Camiño.",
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
            "nombre": "Índice de actividade de aperturas por sector",
            "organismo": "Estimación propia",
            "licencia": "O mesmo uso que os datos de orixe",
            "atribucion": "Estimación do modelo",
            "fecha_datos": "aperturas 2024-2026",
            "metodo": "Oferta esperada por tramo (gradient boosting Poisson, fóra de mostra por ruta) e regresión "
                      "loxística das aperturas recentes. Validado por ruta e no tempo; publícanse AUC con intervalo e "
                      "comparación con alternativas simples.",
            "limitaciones": "Mide onde se adoitan abrir negocios dese tipo, non se son rendibles. O sinal dano sobre "
                            "todo a oferta existente e a poboación; os peregrinos por si sós predín peor.",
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
            "nombre": "Structural Business Statistics, services sector: margins by activity",
            "metodo": "Operation 130, table 36179: turnover, purchases, staff costs and gross operating surplus of "
                      "activities 5520, 5610 and 5630.",
            "limitaciones": "Spain total for the whole sector: a benchmark, not a description of a business on the "
                            "Way.",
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
            "nombre": "Opening activity index by sector",
            "organismo": "Own estimate",
            "licencia": "Same terms as the source data",
            "atribucion": "Model estimate",
            "fecha_datos": "openings 2024-2026",
            "metodo": "Expected supply per segment (Poisson gradient boosting, out-of-sample by route) and logistic "
                      "regression of recent openings. Validated by route and over time; AUC with intervals and a "
                      "comparison with simple alternatives are published.",
            "limitaciones": "It measures where businesses of that type tend to open, not whether they are profitable. "
                            "The signal comes mostly from existing supply and population; pilgrims alone predict "
                            "worse.",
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
