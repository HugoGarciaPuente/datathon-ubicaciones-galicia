"""Textos de la API en español, gallego e inglés. Cada clave tiene los tres idiomas y los mismos marcadores
`{nombre}` en los tres: lo comprueba `tests/test_i18n.py`.

Gallego según la norma de la RAG (prazas, custos, aluguer, Camiño). Inglés británico (licence, labour), como el
formato de cifras `en-GB` del frontend.
"""
from __future__ import annotations

T = dict[str, str]

MESES: dict[str, tuple[str, ...]] = {
    "es": ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"),
    "gl": ("xan", "feb", "mar", "abr", "mai", "xuñ", "xul", "ago", "set", "out", "nov", "dec"),
    "en": ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
}

NOMBRES_RUTA: dict[str, T] = {
    "frances": {"es": "Camino Francés", "gl": "Camiño Francés", "en": "French Way"},
    "portugues": {"es": "Camino Portugués", "gl": "Camiño Portugués", "en": "Portuguese Way"},
    "portugues-costa": {"es": "Camino Portugués da Costa", "gl": "Camiño Portugués da Costa",
                        "en": "Portuguese Coastal Way"},
    "norte": {"es": "Camino del Norte", "gl": "Camiño do Norte", "en": "Northern Way"},
    "primitivo": {"es": "Camino Primitivo", "gl": "Camiño Primitivo", "en": "Primitive Way"},
    "ingles": {"es": "Camino Inglés", "gl": "Camiño Inglés", "en": "English Way"},
    "sanabres": {"es": "Vía de la Plata - Sanabrés", "gl": "Vía da Prata - Sanabrés",
                 "en": "Vía de la Plata (Sanabrés Way)"},
    "invierno": {"es": "Camino de Invierno", "gl": "Camiño de Inverno", "en": "Winter Way"},
    "fisterra-muxia": {"es": "Fisterra-Muxía", "gl": "Fisterra-Muxía", "en": "Fisterra-Muxía Way"},
}

# Etiquetas que llegan con los datos cargados (métricas del modelo, lugares del flujo). En español se dejan tal cual.
TRADUCCION_DATOS: dict[str, T] = {
    "Alojamiento": {"gl": "Aloxamento", "en": "Accommodation"},
    "Bar / cafetería": {"gl": "Bar / cafetaría", "en": "Bar / café"},
    "Restaurante": {"gl": "Restaurante", "en": "Restaurant"},
    "Tienda de alimentación": {"gl": "Tenda de alimentación", "en": "Grocery shop"},
    "Score": {"gl": "Puntuación do modelo", "en": "Model score"},
    "Solo peregrinos": {"gl": "Só peregrinos", "en": "Pilgrims only"},
    "Solo población a 2 km": {"gl": "Só poboación a 2 km", "en": "Population within 2 km only"},
    "Solo oferta esperada (λ)": {"gl": "Só oferta esperada (λ)", "en": "Expected supply only (λ)"},
    "Hueco a 5 km": {"gl": "Oco a 5 km", "en": "Gap within 5 km"},
    "Negocios ya en el punto": {"gl": "Negocios xa no punto", "en": "Businesses already at the spot"},
    "Oferta esperada (log λ)": {"gl": "Oferta esperada (log λ)", "en": "Expected supply (log λ)"},
    "Distancia al más cercano (log)": {"gl": "Distancia ao máis próximo (log)", "en": "Distance to the nearest (log)"},
    "Final de etapa": {"gl": "Final de etapa", "en": "Stage end"},
    "Completitud OSM": {"gl": "Completitude OSM", "en": "OSM completeness"},
    "Hueco kernel 1 km": {"gl": "Oco kernel 1 km", "en": "1 km kernel gap"},
    "Entrada en Galicia (resto de la ruta)": {"gl": "Entrada en Galicia (resto da ruta)",
                                              "en": "Entry into Galicia (rest of the route)"},
}

TEXTOS: dict[str, T] = {
    # ------------------------------------------------------------------ comunes
    "comun.mas_de_10_anios": {"es": "más de 10 años", "gl": "máis de 10 anos", "en": "more than 10 years"},
    "comun.n_meses": {"es": "{n} meses", "gl": "{n} meses", "en": "{n} months"},
    "comun.rango": {"es": "{a} a {b}", "gl": "{a} a {b}", "en": "{a} to {b}"},
    "comun.tramo": {"es": "tramo {id}", "gl": "tramo {id}", "en": "segment {id}"},

    # ------------------------------------------------------------------ sectores
    "sector.albergue": {"es": "Albergue", "gl": "Albergue", "en": "Pilgrim hostel"},
    "sector.bar": {"es": "Bar o cafetería", "gl": "Bar ou cafetaría", "en": "Bar or café"},
    "sector.restaurante": {"es": "Restaurante", "gl": "Restaurante", "en": "Restaurant"},
    "sector.tienda": {"es": "Tienda de alimentación", "gl": "Tenda de alimentación", "en": "Grocery shop"},
    "sector.un.albergue": {"es": "un albergue", "gl": "un albergue", "en": "a pilgrim hostel"},
    "sector.un.bar": {"es": "un bar", "gl": "un bar", "en": "a bar"},
    "sector.un.restaurante": {"es": "un restaurante", "gl": "un restaurante", "en": "a restaurant"},
    "sector.un.tienda": {"es": "una tienda de alimentación", "gl": "unha tenda de alimentación",
                         "en": "a grocery shop"},
    "sector.unidad.albergue": {"es": "plaza-noche", "gl": "praza-noite", "en": "bed-night"},
    "sector.unidad.otro": {"es": "cliente", "gl": "cliente", "en": "customer"},

    # ------------------------------------------------------------------ supuestos: etiquetas y notas
    "sup.peregrinos_anuales": {"es": "Peregrinos que pasan al año", "gl": "Peregrinos que pasan ao ano",
                               "en": "Pilgrims passing per year"},
    "sup.peregrinos_anuales.nota": {
        "es": "Compostelas de 2025 de los inicios oficiales que quedan aguas arriba de este punto. Es un mínimo: "
              "no cuenta a quien no pide la compostela.",
        "gl": "Compostelas de 2025 dos inicios oficiais que quedan augas arriba deste punto. É un mínimo: "
              "non conta a quen non pide a compostela.",
        "en": "2025 Compostela certificates from the official starting points upstream of this spot. It is a "
              "minimum: walkers who do not ask for the Compostela are not counted."},
    "sup.reparto_mensual": {"es": "Reparto de los peregrinos por mes", "gl": "Reparto dos peregrinos por mes",
                            "en": "Pilgrims by month"},
    "sup.reparto_mensual.nota": {"es": "Compostelas entregadas cada mes de 2025.",
                                 "gl": "Compostelas entregadas cada mes de 2025.",
                                 "en": "Compostela certificates issued each month in 2025."},
    "sup.plazas": {"es": "Plazas", "gl": "Prazas", "en": "Beds"},
    "sup.ocupacion_mensual": {"es": "Ocupación de referencia por mes", "gl": "Ocupación de referencia por mes",
                              "en": "Reference occupancy by month"},
    "sup.ocupacion_mensual.nota": {
        "es": "Media de los albergues de Galicia en ese mes (INE, últimos tres años).",
        "gl": "Media dos albergues de Galicia nese mes (INE, últimos tres anos).",
        "en": "Average of Galician hostels in that month (INE, last three years)."},
    "sup.empleados.nota.modelo": {
        "es": "Lo justo para atender unos {demanda} clientes en un día abierto medio, a {cap} por persona (en medias "
              "jornadas, entre {minimo} y {max}). En los meses fuertes se queda corto; si contratas para la temporada, "
              "cámbialo.",
        "gl": "O xusto para atender uns {demanda} clientes nun día aberto medio, a {cap} por persoa (en medias "
              "xornadas, entre {minimo} e {max}). Nos meses fortes queda curto; se contratas para a tempada, "
              "cámbiao.",
        "en": "Just enough to serve about {demanda} customers on an average open day, at {cap} per person (in half "
              "shifts, between {minimo} and {max}). It falls short in the busy months; if you hire for the season, "
              "change it."},
    "sup.capacidad_persona_dia": {
        "es": "Clientes al día por persona", "gl": "Clientes ao día por persoa", "en": "Customers a day per person"},
    "sup.capacidad_persona_dia.nota.bar": {
        "es": "Lo que puede atender cada persona en un día de mucho trabajo. Pasado ese tope, la demanda se pierde.",
        "gl": "O que pode atender cada persoa nun día de moito traballo. Pasado ese tope, a demanda pérdese.",
        "en": "What each person can serve on a busy day. Beyond that cap, the demand is lost."},
    "sup.capacidad_persona_dia.nota.restaurante": {
        "es": "Cubiertos al día que puede servir cada persona (sala y cocina). Pasado ese tope, la demanda se pierde.",
        "gl": "Cubertos ao día que pode servir cada persoa (sala e cociña). Pasado ese tope, a demanda pérdese.",
        "en": "Covers a day each person can serve (floor and kitchen). Beyond that cap, the demand is lost."},
    "sup.capacidad_persona_dia.nota.tienda": {
        "es": "Tickets de caja al día que puede despachar cada persona. Pasado ese tope, la demanda se pierde.",
        "gl": "Tickets de caixa ao día que pode despachar cada persoa. Pasado ese tope, a demanda pérdese.",
        "en": "Till receipts a day each person can handle. Beyond that cap, the demand is lost."},
    "sup.factor_ocupacion.nota.modelo": {
        "es": "A 5 km hay {plazas} plazas de albergue: pasan {por_plaza} peregrinos al año por plaza (contando las "
              "tuyas), frente a {ref} de media en Galicia. Por eso la ocupación se estima en {f} veces la media del "
              "INE (entre 0,5 y 1,6).",
        "gl": "A 5 km hai {plazas} prazas de albergue: pasan {por_plaza} peregrinos ao ano por praza (contando as "
              "túas), fronte a {ref} de media en Galicia. Por iso a ocupación estímase en {f} veces a media do "
              "INE (entre 0,5 e 1,6).",
        "en": "There are {plazas} hostel beds within 5 km: {por_plaza} pilgrims a year pass per bed (counting "
              "yours), against {ref} on average in Galicia. So occupancy is estimated at {f} times the INE "
              "average (between 0.5 and 1.6)."},
    "sup.factor_ocupacion.nota.etapa": {
        "es": "A 5 km hay {plazas} plazas ({por_plaza} peregrinos/plaza frente a {ref} de media en Galicia) y el "
              "efecto de cercanía a final de etapa ajusta la pernocta ({etapa}×): ocupación estimada de {f}× la media "
              "del INE.",
        "gl": "A 5 km hai {plazas} prazas ({por_plaza} peregrinos/praza fronte a {ref} de media en Galicia) e o efecto "
              "de proximidade a final de etapa axusta a pernoita ({etapa}×): ocupación estimada de {f}× a media do INE.",
        "en": "Within 5 km there are {plazas} beds ({por_plaza} pilgrims/bed vs {ref} Galician average) and proximity "
              "to a stage end adjusts overnight stays ({etapa}×): estimated occupancy is {f}× the INE average."},
    "sup.factor_ocupacion": {"es": "Ocupación frente a la media gallega", "gl": "Ocupación fronte á media galega",
                             "en": "Occupancy against the Galician average"},
    "sup.factor_ocupacion.nota": {
        "es": "1 = como la media de Galicia; 1,5 = un 50 % más llena. Un albergue en final de etapa suele superar "
              "la media.",
        "gl": "1 = como a media de Galicia; 1,5 = un 50 % máis chea. Un albergue en final de etapa adoita superar "
              "a media.",
        "en": "1 = the Galician average; 1.5 = 50% fuller. A hostel at the end of a stage usually beats the "
              "average."},
    "sup.captura_pct": {"es": "Peregrinos que entran", "gl": "Peregrinos que entran", "en": "Pilgrims who stop"},
    # la captura del sector se reparte entre los negocios a 1 km o menos y el nuevo: ninguno, uno o varios
    "sup.captura_pct.nota.0": {
        "es": "Supone que el {pct} de los peregrinos compra en {articulo} al pasar. No hay otro a 1 km o menos: "
              "esa clientela sería toda del nuevo.",
        "gl": "Supón que o {pct} dos peregrinos compra en {articulo} ao pasar. Non hai outro a 1 km ou menos: esa "
              "clientela sería toda do novo.",
        "en": "Assumes {pct} of pilgrims buy something at {articulo} as they pass. There is no other within 1 km, "
              "so all those customers would go to the new one."},
    "sup.captura_pct.nota.1": {
        "es": "Supone que el {pct} de los peregrinos compra en {articulo} al pasar y que se reparten entre el que ya "
              "hay a 1 km o menos y el nuevo.",
        "gl": "Supón que o {pct} dos peregrinos compra en {articulo} ao pasar e que se reparten entre o que xa hai "
              "a 1 km ou menos e o novo.",
        "en": "Assumes {pct} of pilgrims buy something at {articulo} as they pass, shared between the one already "
              "within 1 km and the new one."},
    "sup.captura_pct.nota.n": {
        "es": "Supone que el {pct} de los peregrinos compra en {articulo} al pasar y que se reparten entre los {n} "
              "que ya hay a 1 km o menos y el nuevo.",
        "gl": "Supón que o {pct} dos peregrinos compra en {articulo} ao pasar e que se reparten entre os {n} que xa "
              "hai a 1 km ou menos e o novo.",
        "en": "Assumes {pct} of pilgrims buy something at {articulo} as they pass, shared between the {n} already "
              "within 1 km and the new one."},
    "sup.captura_pct.nota.huff": {
        "es": "Cuota estimada para {articulo} según la distancia a los locales cercanos ({n} registrados a 1 km), la "
              "cercanía a final de etapa y la oferta habitual en tramos parecidos.",
        "gl": "Cota estimada para {articulo} segundo a distancia aos locais próximos ({n} rexistrados a 1 km), a "
              "proximidade a final de etapa e a oferta habitual en tramos parecidos.",
        "en": "Estimated share for {articulo} based on distance to nearby competitors ({n} mapped within 1 km), "
              "proximity to a stage end and typical supply in similar stretches."},
    "sup.clientes_locales_dia": {"es": "Clientes locales al día", "gl": "Clientes locais ao día",
                                 "en": "Local customers per day"},
    "sup.clientes_locales_dia.nota": {
        "es": "Vecinos y visitantes que no son peregrinos. Depende del pueblo: cámbialo.",
        "gl": "Veciñanza e visitantes que non son peregrinos. Depende da vila: cámbiao.",
        "en": "Residents and visitors who are not pilgrims. It depends on the village: change it."},
    "sup.clientes_locales_dia.nota.modelo": {
        "es": "Estimación de clientela local y turística según la población, la renta, los edificios y las viviendas "
              "turísticas de la zona (INE). Si conoces el movimiento real de la calle, cámbialo.",
        "gl": "Estimación de clientela local e turística segundo a poboación, a renda, os edificios e as vivendas "
              "turísticas da zona (INE). Se coñeces o movemento real da rúa, cámbiao.",
        "en": "Estimate of local and non-pilgrim tourist demand from population, income, buildings and tourist "
              "dwellings around the spot (INE). If you know the street's real footfall, change it."},
    "sup.ticket_medio": {"es": "Ticket medio", "gl": "Tique medio", "en": "Average spend"},
    "sup.ticket_medio.albergue": {"es": "Precio por plaza", "gl": "Prezo por praza", "en": "Price per bed"},
    "sup.ticket_medio.nota.albergue": {
        "es": "Precio por plaza y noche. Referencias: 10 € en la red pública de la Xunta; 13-22 € de gasto por noche "
              "en albergues del Camino Francés en Castilla y León (2025).",
        "gl": "Prezo por praza e noite. Referencias: 10 € na rede pública da Xunta; 13-22 € de gasto por noite en "
              "albergues do Camiño Francés en Castela e León (2025).",
        "en": "Price per bed per night. References: €10 in the Xunta's public network; €13-22 spent per night in "
              "French Way hostels in Castile and León (2025)."},
    "sup.ticket_medio.nota.bar": {
        "es": "Gasto por visita. Referencia: unos 50 € al día por peregrino, el 61 % en comida y bebida.",
        "gl": "Gasto por visita. Referencia: uns 50 € ao día por peregrino, o 61 % en comida e bebida.",
        "en": "Spend per visit. Reference: about €50 a day per pilgrim, 61% of it on food and drink."},
    "sup.ticket_medio.nota.restaurante": {
        "es": "Gasto por comensal (menú del peregrino y carta).",
        "gl": "Gasto por comensal (menú do peregrino e carta).",
        "en": "Spend per diner (pilgrim menu and à la carte)."},
    "sup.ticket_medio.nota.tienda": {
        "es": "Compra media (agua, fruta, avituallamiento).",
        "gl": "Compra media (auga, froita, avituallamento).",
        "en": "Average basket (water, fruit, snacks for the walk)."},
    "sup.meses_abiertos": {"es": "Meses abiertos", "gl": "Meses abertos", "en": "Months open"},
    "sup.meses_abiertos.nota.albergue": {"es": "Muchos albergues privados cierran en invierno.",
                                         "gl": "Moitos albergues privados pechan no inverno.",
                                         "en": "Many private hostels close in winter."},
    "sup.coste_variable_pct": {"es": "Coste variable", "gl": "Custo variable", "en": "Variable cost"},
    "sup.coste_variable_pct.nota": {"es": "Mercancía, materias primas, lavandería, comisiones de reserva.",
                                    "gl": "Mercadoría, materias primas, lavandaría, comisións de reserva.",
                                    "en": "Stock, raw materials, laundry, booking commissions."},
    "sup.empleados": {"es": "Personas trabajando (incluido el titular)",
                      "gl": "Persoas traballando (incluída a persoa titular)",
                      "en": "People working (owner included)"},
    "sup.coste_empleado_mes": {"es": "Coste por persona y mes", "gl": "Custo por persoa e mes",
                               "en": "Cost per person per month"},
    "sup.coste_empleado_mes.nota": {
        "es": "Coste laboral medio del sector en España (salario y cotizaciones), media de los cuatro últimos "
              "trimestres. Incluye contratos a tiempo parcial.",
        "gl": "Custo laboral medio do sector en España (salario e cotizacións), media dos catro últimos "
              "trimestres. Inclúe contratos a tempo parcial.",
        "en": "Average labour cost for the sector in Spain (wages and social security), mean of the last four "
              "quarters. Includes part-time contracts."},
    "sup.otros_fijos_mes": {"es": "Otros costes fijos", "gl": "Outros custos fixos", "en": "Other fixed costs"},
    "sup.otros_fijos_mes.nota": {"es": "Suministros, seguros, gestoría, licencias, mantenimiento.",
                                 "gl": "Subministracións, seguros, xestoría, licenzas, mantemento.",
                                 "en": "Utilities, insurance, accountant, licences, maintenance."},
    "sup.inversion_inicial": {"es": "Inversión inicial", "gl": "Investimento inicial", "en": "Initial investment"},
    "sup.inversion_inicial.nota": {"es": "Obra, equipamiento, licencias y fondo de maniobra (sin la compra del local).",
                                   "gl": "Obra, equipamento, licenzas e fondo de manobra (sen a compra do local).",
                                   "en": "Building work, equipment, licences and working capital (not buying the premises)."},
    "sup.coste_variable_pct.nota.ine": {
        "es": "Media en España (INE, 2024): compras de mercancía y materias primas sobre las ventas, {ambito}.",
        "gl": "Media en España (INE, 2024): compras de mercadoría e materias primas sobre as vendas, {ambito}.",
        "en": "Average in Spain (INE, 2024): purchases of stock and raw materials over sales, {ambito}."},
    "sup.otros_fijos_mes.nota.ine": {
        "es": "Como referencia, {ambito} estos gastos suponen de media el {pct} de las ventas (INE, 2024).",
        "gl": "Como referencia, {ambito} estes gastos supoñen de media o {pct} das vendas (INE, 2024).",
        "en": "For reference, {ambito} these costs average {pct} of sales (INE, 2024)."},
    "gasto.ambito.55": {"es": "en los alojamientos turísticos", "gl": "nos aloxamentos turísticos",
                        "en": "in tourist accommodation"},
    "gasto.ambito.56": {"es": "en bares y restaurantes", "gl": "en bares e restaurantes", "en": "in bars and restaurants"},
    "gasto.ambito.47": {"es": "en el comercio minorista", "gl": "no comercio miñorista", "en": "in retail"},
    "sup.superficie_m2": {"es": "Superficie del local", "gl": "Superficie do local", "en": "Floor area"},
    "sup.superficie_m2.nota": {"es": "Superficie habitual de un local así: pon la del local que estés mirando.",
                               "gl": "Superficie habitual dun local así: pon a do local que esteas a mirar.",
                               "en": "A typical size for this kind of premises: enter the one you are looking at."},
    "sup.superficie_m2.nota.albergue": {
        "es": "{m2} m² por plaza: dormitorios, baños, cocina y zonas comunes. Cambia con las plazas.",
        "gl": "{m2} m² por praza: dormitorios, baños, cociña e zonas comúns. Cambia coas prazas.",
        "en": "{m2} m² per bed: dormitories, bathrooms, kitchen and common areas. Follows the number of beds."},
    "sup.local_en_propiedad": {"es": "Local en alquiler o comprado", "gl": "Local alugado ou mercado",
                               "en": "Premises rented or bought"},
    "regimen.0": {"es": "Alquiler", "gl": "Aluguer", "en": "Rent"},
    "regimen.1": {"es": "Compra", "gl": "Compra", "en": "Buy"},
    "sup.local_en_propiedad.nota": {
        "es": "Si lo compras, no pagas alquiler y el precio de compra se suma a la inversión inicial.",
        "gl": "Se o mercas, non pagas aluguer e o prezo de compra súmase ao investimento inicial.",
        "en": "If you buy, there is no rent and the purchase price is added to the initial investment."},
    "sup.precio_alquiler_m2": {"es": "Alquiler por m²", "gl": "Aluguer por m²", "en": "Rent per m²"},
    "sup.precio_alquiler_m2.nota.local": {
        "es": "{municipio}: {base} €/m² al mes por una vivienda con contrato nuevo (SERPAVI 2024 ajustado con las "
              "fianzas de la Xunta), por {rel} porque un local vale más o menos que un piso del mismo municipio "
              "(Catastro). Según el inmueble, de {p25} a {p75} €/m².",
        "gl": "{municipio}: {base} €/m² ao mes por unha vivenda con contrato novo (SERPAVI 2024 axustado coas "
              "fianzas da Xunta), por {rel} porque un local vale máis ou menos ca un piso do mesmo concello "
              "(Catastro). Segundo o inmoble, de {p25} a {p75} €/m².",
        "en": "{municipio}: €{base}/m² a month for a home on a new lease (SERPAVI 2024 adjusted with Xunta deposit "
              "records), times {rel} because premises are worth more or less than a flat in the same municipality "
              "(Cadastre). Depending on the property, €{p25} to €{p75}/m²."},
    "sup.precio_alquiler_m2.nota.vivienda": {
        "es": "{municipio}: alquiler de vivienda con contrato nuevo (SERPAVI 2024 ajustado con las fianzas de la "
              "Xunta). Según el inmueble, de {p25} a {p75} €/m². Un contrato para uso turístico suele costar más.",
        "gl": "{municipio}: aluguer de vivenda con contrato novo (SERPAVI 2024 axustado coas fianzas da Xunta). "
              "Segundo o inmoble, de {p25} a {p75} €/m². Un contrato para uso turístico adoita custar máis.",
        "en": "{municipio}: residential rent on a new lease (SERPAVI 2024 adjusted with Xunta deposit records). "
              "Depending on the property, €{p25} to €{p75}/m². A lease for tourist use usually costs more."},
    "sup.inmueble.sustituto": {
        "es": "{municipio} tiene muy pocos contratos: es la mediana de los municipios de su provincia y tamaño.",
        "gl": "{municipio} ten moi poucos contratos: é a mediana dos concellos da súa provincia e tamaño.",
        "en": "{municipio} has very few leases: this is the median of municipalities of its province and size."},
    "sup.alquiler_mes": {"es": "Alquiler", "gl": "Aluguer", "en": "Rent"},
    "sup.alquiler_mes.nota": {"es": "Superficie por alquiler por m².", "gl": "Superficie por aluguer por m².",
                              "en": "Floor area times rent per m²."},
    "sup.alquiler_mes.nota.ine": {"es": "Como referencia, {ambito} el alquiler supone de media el {pct} de las "
                                        "ventas (INE, 2024).",
                                  "gl": "Como referencia, {ambito} o aluguer supón de media o {pct} das vendas "
                                        "(INE, 2024).",
                                  "en": "For reference, {ambito} rent averages {pct} of sales (INE, 2024)."},
    "sup.alquiler_mes.nota.compra": {"es": "Con el local en propiedad no hay alquiler.",
                                     "gl": "Co local en propiedade non hai aluguer.",
                                     "en": "With the premises owned there is no rent."},
    "sup.precio_compra_m2": {"es": "Precio de compra por m²", "gl": "Prezo de compra por m²",
                             "en": "Purchase price per m²"},
    "sup.precio_compra_m2.nota.local": {
        "es": "Valor tasado de la vivienda libre en la provincia (Ministerio de Vivienda), repartido según el "
              "alquiler de {municipio} y por {rel} por ser local (Catastro). De {c25} a {c75} €/m². En pueblos "
              "pequeños el precio real suele ser menor: el valor tasado sale de viviendas hipotecadas.",
        "gl": "Valor taxado da vivenda libre na provincia (Ministerio de Vivenda), repartido segundo o aluguer de "
              "{municipio} e por {rel} por ser local (Catastro). De {c25} a {c75} €/m². En vilas pequenas o prezo "
              "real adoita ser menor: o valor taxado sae de vivendas hipotecadas.",
        "en": "Appraised value of open-market housing in the province (Ministry of Housing), shared out by the rent "
              "level of {municipio} and times {rel} for premises (Cadastre). €{c25} to €{c75}/m². In small villages "
              "the real price is often lower: appraisals come from mortgaged homes."},
    "sup.precio_compra_m2.nota.vivienda": {
        "es": "Valor tasado de la vivienda libre en la provincia (Ministerio de Vivienda), repartido según el "
              "alquiler de {municipio}. De {c25} a {c75} €/m². En pueblos pequeños el precio real suele ser menor: "
              "el valor tasado sale de viviendas hipotecadas.",
        "gl": "Valor taxado da vivenda libre na provincia (Ministerio de Vivenda), repartido segundo o aluguer de "
              "{municipio}. De {c25} a {c75} €/m². En vilas pequenas o prezo real adoita ser menor: o valor taxado "
              "sae de vivendas hipotecadas.",
        "en": "Appraised value of open-market housing in the province (Ministry of Housing), shared out by the rent "
              "level of {municipio}. €{c25} to €{c75}/m². In small villages the real price is often lower: "
              "appraisals come from mortgaged homes."},
    "sup.compra_local": {"es": "Compra del local", "gl": "Compra do local", "en": "Buying the premises"},
    "sup.compra_local.nota.alquiler": {"es": "Solo cuenta si compras el local.",
                                       "gl": "Só conta se mercas o local.",
                                       "en": "Only counts if you buy the premises."},
    "sup.compra_local.nota.compra": {"es": "Superficie por precio de compra por m². Se suma a la inversión inicial.",
                                     "gl": "Superficie por prezo de compra por m². Súmase ao investimento inicial.",
                                     "en": "Floor area times purchase price per m². Added to the initial investment."},

    # ------------------------------------------------------------------ unidades (la clave es el código estable)
    "unidad.peregrinos": {"es": "peregrinos", "gl": "peregrinos", "en": "pilgrims"},
    "unidad.proporción": {"es": "proporción", "gl": "proporción", "en": "share"},
    "unidad.plazas": {"es": "plazas", "gl": "prazas", "en": "beds"},
    "unidad.proporción de plazas": {"es": "proporción de plazas", "gl": "proporción de prazas",
                                    "en": "share of beds"},
    "unidad.veces": {"es": "veces", "gl": "veces", "en": "times"},
    "unidad.proporción de los que pasan": {"es": "proporción de los que pasan", "gl": "proporción dos que pasan",
                                           "en": "share of those passing"},
    "unidad.clientes/día": {"es": "clientes/día", "gl": "clientes/día", "en": "customers/day"},
    "unidad.clientes/día por persona": {"es": "clientes/día", "gl": "clientes/día", "en": "customers/day"},
    "unidad.€": {"es": "€", "gl": "€", "en": "€"},
    "unidad.mes": {"es": "mes", "gl": "mes", "en": "month"},
    "unidad.proporción de las ventas": {"es": "proporción de las ventas", "gl": "proporción das vendas",
                                        "en": "share of sales"},
    "unidad.personas": {"es": "personas", "gl": "persoas", "en": "people"},
    "unidad.€/mes": {"es": "€/mes", "gl": "€/mes", "en": "€/month"},
    "unidad.m²": {"es": "m²", "gl": "m²", "en": "m²"},
    "unidad.€/m²": {"es": "€/m²", "gl": "€/m²", "en": "€/m²"},
    "unidad.€/m²/mes": {"es": "€/m²/mes", "gl": "€/m²/mes", "en": "€/m²/month"},
    "unidad.régimen": {"es": "0 alquilar · 1 comprar", "gl": "0 alugar · 1 mercar", "en": "0 rent · 1 buy"},

    # ------------------------------------------------------------------ sensibilidad
    "sens.ticket_medio": {"es": "Ticket medio", "gl": "Tique medio", "en": "Average spend"},
    "sens.ticket_medio.albergue": {"es": "Precio por plaza", "gl": "Prezo por praza", "en": "Price per bed"},
    "sens.coste_variable_pct": {"es": "Coste variable (% de ventas)", "gl": "Custo variable (% das vendas)",
                                "en": "Variable cost (% of sales)"},
    "sens.personal": {"es": "Coste de personal", "gl": "Custo de persoal", "en": "Staff cost"},
    "sens.alquiler_mes": {"es": "Alquiler", "gl": "Aluguer", "en": "Rent"},
    "sens.otros_fijos_mes": {"es": "Otros costes fijos", "gl": "Outros custos fixos", "en": "Other fixed costs"},
    "sens.ocupacion": {"es": "Ocupación", "gl": "Ocupación", "en": "Occupancy"},
    "sens.peregrinos_anuales": {"es": "Peregrinos que pasan", "gl": "Peregrinos que pasan", "en": "Pilgrims passing"},
    "sens.peregrinos_captados": {"es": "Peregrinos captados (pasan × captura)",
                                 "gl": "Peregrinos captados (pasan × captación)",
                                 "en": "Pilgrims won (passing × capture rate)"},
    "sens.clientes_locales_dia": {"es": "Clientes locales", "gl": "Clientes locais", "en": "Local customers"},

    # ------------------------------------------------------------------ avisos del análisis
    "aviso.sin_flujo": {
        "es": "Este tramo es una variante sin flujo de peregrinos asignado: la demanda peregrina es cero en el "
              "modelo, no necesariamente en la realidad.",
        "gl": "Este tramo é unha variante sen fluxo de peregrinos asignado: a demanda peregrina é cero no modelo, "
              "non necesariamente na realidade.",
        "en": "This segment is a variant with no pilgrim flow assigned: pilgrim demand is zero in the model, not "
              "necessarily in reality."},
    "aviso.limitado": {
        "es": "En algún mes la ocupación supuesta necesitaría más peregrinos de los que pasan: se ha limitado.",
        "gl": "Nalgún mes a ocupación suposta necesitaría máis peregrinos dos que pasan: limitouse.",
        "en": "In some months the assumed occupancy would need more pilgrims than pass by, so it has been capped."},
    "aviso.ni_lleno": {
        "es": "Ni con el albergue lleno todos los meses abiertos se cubrirían los costes: revisa precio, plazas o "
              "costes.",
        "gl": "Nin co albergue cheo todos os meses abertos se cubrirían os custos: revisa prezo, prazas ou custos.",
        "en": "Even with the hostel full every month it is open, costs would not be covered: check the price, beds "
              "or costs."},
    "aviso.pernoctan": {
        "es": "El albergue alojaría al {pct} de los peregrinos que pasan. Fuera de un final de etapa es mucho.",
        "gl": "O albergue aloxaría o {pct} dos peregrinos que pasan. Fóra dun final de etapa é moito.",
        "en": "The hostel would house {pct} of the pilgrims passing by. Away from the end of a stage, that is a "
              "lot."},
    "aviso.por_defecto": {
        "es": "Siguen con el valor por defecto: {lista}. Sustitúyelos por los de tu proyecto.",
        "gl": "Seguen co valor por defecto: {lista}. Substitúeos polos do teu proxecto.",
        "en": "Still at their default value: {lista}. Replace them with your project's figures."},
    "aviso.capacidad": {
        "es": "En {meses} meses llegan más clientes de los que puede atender tu equipo (unos {tope} al día): el "
              "cálculo se queda en ese tope. Con más personas venderías más, pero también costaría más.",
        "gl": "En {meses} meses chegan máis clientes dos que pode atender o teu equipo (uns {tope} ao día): o "
              "cálculo queda nese tope. Con máis persoas venderías máis, pero tamén custaría máis.",
        "en": "In {meses} months more customers arrive than your team can serve (about {tope} a day): the "
              "calculation stops at that cap. More staff would sell more, but would also cost more."},
    "aviso.alquiler_bajo": {
        "es": "El alquiler estimado es el {peso} de las ventas y {ambito} la media es el {media}: con esa media "
              "pagarías unos {referencia} al mes. Los locales en la calle del Camino pueden costar más que la "
              "vivienda del municipio; si tienes un precio real, ponlo.",
        "gl": "O aluguer estimado é o {peso} das vendas e {ambito} a media é o {media}: con esa media pagarías "
              "uns {referencia} ao mes. Os locais na rúa do Camiño poden custar máis ca a vivenda do concello; se "
              "tes un prezo real, ponno.",
        "en": "The estimated rent is {peso} of sales and {ambito} the average is {media}: at that average you would "
              "pay about {referencia} a month. Premises on the Way's main street may cost more than housing in the "
              "municipality; if you have a real price, enter it."},
    "aviso.coste_parcial": {
        "es": "El coste por persona es la media nacional del sector e incluye tiempo parcial: a jornada completa "
              "suele ser mayor.",
        "gl": "O custo por persoa é a media estatal do sector e inclúe tempo parcial: a xornada completa adoita ser "
              "maior.",
        "en": "Cost per person is the national average for the sector and includes part-time work: full-time it is "
              "usually higher."},
    "aviso.osm_parcial": {
        "es": "En esta zona rural OpenStreetMap puede no recoger todos los locales abiertos: el cálculo tiene en cuenta "
              "la competencia habitual en tramos parecidos para no inflar las ventas.",
        "gl": "Nesta zona rural OpenStreetMap pode non recoller todos os locais abertos: o cálculo ten en conta a "
              "competencia habitual en tramos parecidos para non inflar as vendas.",
        "en": "In this rural area OpenStreetMap may not list every open business: the estimate accounts for typical "
              "competition in similar stretches so sales are not overstated."},
    "aviso.legal": {
        "es": "Simulación orientativa con datos públicos y supuestos editables. No es asesoramiento financiero ni "
              "sustituye un plan de negocio.",
        "gl": "Simulación orientativa con datos públicos e supostos editables. Non é asesoramento financeiro nin "
              "substitúe un plan de negocio.",
        "en": "An indicative simulation based on public data and editable assumptions. It is not financial advice "
              "and does not replace a business plan."},

    # ------------------------------------------------------------------ notas del mapa
    "mapa.nota.negocios": {"es": "a 300 m o menos del tramo", "gl": "a 300 m ou menos do tramo",
                           "en": "within 300 m of the segment"},
    "mapa.nota.indice": {"es": "percentil 0-100 en el Camino (modelo)", "gl": "percentil 0-100 no Camiño (modelo)",
                         "en": "percentile 0-100 along the Way (model)"},
    "mapa.nota.peregrinos": {"es": "estimación anual (compostelas 2025, mínimo)",
                             "gl": "estimación anual (compostelas 2025, mínimo)",
                             "en": "annual estimate (2025 Compostelas, minimum)"},

    # ------------------------------------------------------------------ errores
    "err.supuesto_desconocido": {"es": "supuesto desconocido: {clave}", "gl": "suposto descoñecido: {clave}",
                                 "en": "unknown assumption: {clave}"},
    "err.dato_oficial": {"es": "«{etiqueta}» es un dato oficial y no se puede cambiar",
                         "gl": "«{etiqueta}» é un dato oficial e non se pode cambiar",
                         "en": "“{etiqueta}” is official data and cannot be changed"},
    "err.numero": {"es": "«{etiqueta}» debe ser un número", "gl": "«{etiqueta}» debe ser un número",
                   "en": "“{etiqueta}” must be a number"},
    "err.entre": {"es": "«{etiqueta}» debe estar entre {min} y {max}",
                  "gl": "«{etiqueta}» debe estar entre {min} e {max}",
                  "en": "“{etiqueta}” must be between {min} and {max}"},
    "err.minimo": {"es": "«{etiqueta}» debe ser mayor o igual que {min}",
                   "gl": "«{etiqueta}» debe ser maior ou igual que {min}",
                   "en": "“{etiqueta}” must be at least {min}"},
    "err.calculado": {"es": "«{etiqueta}» se calcula a partir de otros supuestos", "gl": "«{etiqueta}» calcúlase a partir doutros supostos",
                      "en": "“{etiqueta}” is calculated from other assumptions"},
    "err.entero": {"es": "«{etiqueta}» debe ser un número entero", "gl": "«{etiqueta}» debe ser un número enteiro",
                   "en": "“{etiqueta}” must be a whole number"},
    "err.meses_12": {"es": "«{etiqueta}» necesita 12 valores verdadero/falso",
                     "gl": "«{etiqueta}» necesita 12 valores verdadeiro/falso",
                     "en": "“{etiqueta}” needs 12 true/false values"},
    "err.abrir_un_mes": {"es": "el negocio debe abrir al menos un mes", "gl": "o negocio debe abrir polo menos un mes",
                         "en": "the business must open for at least one month"},
    "err.escenarios": {"es": "los escenarios deben ser pesimista, base y optimista",
                       "gl": "os escenarios deben ser pesimista, base e optimista",
                       "en": "the scenarios must be pesimista, base and optimista"},
    "err.tramo": {"es": "no existe el tramo {id}", "gl": "non existe o tramo {id}", "en": "segment {id} does not exist"},
    "err.municipio": {"es": "no existe el municipio {ine}", "gl": "non existe o concello {ine}",
                      "en": "municipality {ine} does not exist"},
    "err.ruta": {"es": "no existe la ruta «{ruta}»", "gl": "non existe a ruta «{ruta}»",
                 "en": "route “{ruta}” does not exist"},
    "err.lejos": {"es": "ese punto está a más de 3 km del Camino", "gl": "ese punto está a máis de 3 km do Camiño",
                  "en": "that point is more than 3 km from the Way"},
    "err.tramos_distintos": {"es": "los tramos a comparar deben ser distintos",
                             "gl": "os tramos que se comparan deben ser distintos",
                             "en": "the segments to compare must be different"},
    "err.serie": {"es": "falta la serie de coste laboral {serie}: recarga los datos",
                  "gl": "falta a serie de custo laboral {serie}: recarga os datos",
                  "en": "the labour cost series {serie} is missing: reload the data"},
    "err.validacion": {"es": "Algún dato de la petición no es válido.", "gl": "Algún dato da petición non é válido.",
                       "en": "Some data in the request is not valid."},
    "err.bd": {"es": "La base de datos no está disponible. Inténtalo de nuevo en un momento.",
               "gl": "A base de datos non está dispoñible. Téntao de novo nun momento.",
               "en": "The database is not available. Try again in a moment."},
    "err.interno": {"es": "Error interno.", "gl": "Erro interno.", "en": "Internal error."},

    # ------------------------------------------------------------------ origen de cada supuesto
    "origen.oficial": {"es": "Dato oficial", "gl": "Dato oficial", "en": "Official data"},
    "origen.modelo": {"es": "Estimación", "gl": "Estimación", "en": "Estimate"},
    "origen.supuesto": {"es": "Supuesto", "gl": "Suposto", "en": "Assumption"},
    "origen.usuario": {"es": "Tuyo", "gl": "Teu", "en": "Yours"},
    "origen.largo.oficial": {"es": "Dato oficial", "gl": "Dato oficial", "en": "Official data"},
    "origen.largo.modelo": {"es": "Estimación del modelo", "gl": "Estimación do modelo", "en": "Model estimate"},
    "origen.largo.supuesto": {"es": "Supuesto (cámbialo)", "gl": "Suposto (cámbiao)", "en": "Assumption (change it)"},
    "origen.largo.usuario": {"es": "Cambiado por el usuario", "gl": "Cambiado pola persoa usuaria",
                             "en": "Changed by the user"},

    # ------------------------------------------------------------------ escenarios
    "esc.pesimista": {"es": "Pesimista", "gl": "Pesimista", "en": "Pessimistic"},
    "esc.base": {"es": "Base", "gl": "Base", "en": "Base"},
    "esc.optimista": {"es": "Optimista", "gl": "Optimista", "en": "Optimistic"},

    # ------------------------------------------------------------------ informe PDF
    "pdf.titulo": {"es": "Viabilidad de {sector} en {lugar}", "gl": "Viabilidade de {sector} en {lugar}",
                   "en": "Viability of {sector} in {lugar}"},
    "pdf.asunto": {"es": "Informe de viabilidad", "gl": "Informe de viabilidade", "en": "Viability report"},
    "pdf.pie": {"es": "Viabilidad de {sector} en {lugar}. Generado el {fecha}. No es asesoramiento financiero.",
                "gl": "Viabilidade de {sector} en {lugar}. Xerado o {fecha}. Non é asesoramento financeiro.",
                "en": "Viability of {sector} in {lugar}. Generated on {fecha}. Not financial advice."},
    "pdf.pregunta": {"es": "¿Es viable {sector} en {lugar}?", "gl": "É viable {sector} en {lugar}?",
                     "en": "Is {sector} viable in {lugar}?"},
    "pdf.ruta_km": {"es": "{ruta}, km {km} a Santiago", "gl": "{ruta}, km {km} a Santiago",
                    "en": "{ruta}, km {km} to Santiago"},
    "pdf.sin_ruta": {"es": "sin ruta asignada", "gl": "sen ruta asignada", "en": "no route assigned"},
    "pdf.fin_etapa": {"es": "Final de etapa", "gl": "Final de etapa", "en": "Stage end"},
    "pdf.res_anual": {"es": "Resultado anual antes de impuestos", "gl": "Resultado anual antes de impostos",
                      "en": "Annual result before tax"},
    "pdf.meses_recuperar": {"es": "Meses para recuperar la inversión", "gl": "Meses para recuperar o investimento",
                            "en": "Months to recover the investment"},
    "pdf.para_cubrir": {"es": "Para cubrir costes hacen falta", "gl": "Para cubrir custos fan falta",
                        "en": "To cover costs you need"},
    "pdf.clientes_dia": {"es": "{n} clientes al día", "gl": "{n} clientes ao día", "en": "{n} customers a day"},
    "pdf.ocupacion": {"es": "{pct} de ocupación", "gl": "{pct} de ocupación", "en": "{pct} occupancy"},
    "pdf.no_lleno": {"es": "No se alcanza ni con el albergue lleno", "gl": "Non se alcanza nin co albergue cheo",
                     "en": "Not reached even with the hostel full"},
    "pdf.base_resultado": {"es": "Escenario base: {eur}. Del pesimista al optimista.",
                           "gl": "Escenario base: {eur}. Do pesimista ao optimista.",
                           "en": "Base scenario: {eur}. From pessimistic to optimistic."},
    "pdf.del_optimista": {"es": "Del optimista al pesimista, contando desde la apertura.",
                          "gl": "Do optimista ao pesimista, contando desde a apertura.",
                          "en": "From optimistic to pessimistic, counting from opening day."},
    "pdf.base_plazas": {"es": "Escenario base: {n} plazas ocupadas por noche.",
                        "gl": "Escenario base: {n} prazas ocupadas por noite.",
                        "en": "Base scenario: {n} beds occupied per night."},
    "pdf.base_clientes": {"es": "Escenario base: {n} clientes al día.", "gl": "Escenario base: {n} clientes ao día.",
                          "en": "Base scenario: {n} customers a day."},
    "pdf.prob_resumen": {
        "es": "Simulación con incertidumbre real ({n} escenarios): probabilidad de ganar dinero del {prob}, "
              "resultado habitual entre {p10} (año flojo) y {p90} (año bueno), y colchón de caja recomendado para el "
              "invierno de {colchon}.",
        "gl": "Simulación con incerteza real ({n} escenarios): probabilidade de gañar cartos do {prob}, resultado "
              "habitual entre {p10} (ano frouxo) e {p90} (ano bo), e colchón de caixa recomendado para o inverno de "
              "{colchon}.",
        "en": "Simulation with real-world uncertainty ({n} scenarios): {prob} chance of turning a profit, typical "
              "annual result from {p10} (weak year) to {p90} (strong year), and recommended winter cash buffer of "
              "{colchon}."},
    "pdf.el_punto": {"es": "El punto", "gl": "O punto", "en": "The location"},
    "pdf.concepto": {"es": "Concepto", "gl": "Concepto", "en": "Item"},
    "pdf.valor": {"es": "Valor", "gl": "Valor", "en": "Value"},
    "pdf.origen": {"es": "Origen", "gl": "Orixe", "en": "Origin"},
    "pdf.estimacion_minimo": {"es": "Estimación (mínimo)", "gl": "Estimación (mínimo)", "en": "Estimate (minimum)"},
    "pdf.pico": {"es": "Peregrinos al día en el mes de más paso", "gl": "Peregrinos ao día no mes de máis paso",
                 "en": "Pilgrims per day in the busiest month"},
    "pdf.mismo_tipo": {"es": "Negocios del mismo tipo a 1 km o menos", "gl": "Negocios do mesmo tipo a 1 km ou menos",
                       "en": "Businesses of the same type within 1 km"},
    "pdf.plazas_1km": {"es": "Plazas de albergue a 1 km o menos", "gl": "Prazas de albergue a 1 km ou menos",
                       "en": "Hostel beds within 1 km"},
    "pdf.supuestos": {"es": "Supuestos", "gl": "Supostos", "en": "Assumptions"},
    "pdf.supuesto": {"es": "Supuesto", "gl": "Suposto", "en": "Assumption"},
    "pdf.nota": {"es": "Nota", "gl": "Nota", "en": "Note"},
    "pdf.anio_tipo": {"es": "Año tipo, escenario base", "gl": "Ano tipo, escenario base",
                      "en": "Typical year, base scenario"},
    "pdf.anio_tipo.nota": {
        "es": "Resultado de cada mes después de pagar personal, alquiler y otros fijos. En azul, meses con "
              "beneficio; en rojo, con pérdida.",
        "gl": "Resultado de cada mes despois de pagar persoal, aluguer e outros fixos. En azul, meses con "
              "beneficio; en vermello, con perda.",
        "en": "Result for each month after paying staff, rent and other fixed costs. Blue: months in profit; red: "
              "months at a loss."},
    "pdf.ventas": {"es": "Ventas", "gl": "Vendas", "en": "Sales"},
    "pdf.resultado": {"es": "Resultado", "gl": "Resultado", "en": "Result"},
    "pdf.miles": {"es": "Miles de euros.", "gl": "Miles de euros.", "en": "Thousands of euros."},
    "pdf.escenarios": {"es": "Escenarios", "gl": "Escenarios", "en": "Scenarios"},
    "pdf.escenario": {"es": "Escenario", "gl": "Escenario", "en": "Scenario"},
    "pdf.demanda": {"es": "Demanda", "gl": "Demanda", "en": "Demand"},
    "pdf.ticket": {"es": "Ticket", "gl": "Tique", "en": "Spend"},
    "pdf.costes": {"es": "Costes", "gl": "Custos", "en": "Costs"},
    "pdf.recuperacion": {"es": "Recuperación", "gl": "Recuperación", "en": "Payback"},
    "pdf.pesa_mas": {"es": "Qué variable pesa más", "gl": "Que variable pesa máis", "en": "Which variable matters most"},
    "pdf.pesa_mas.nota": {
        "es": "Resultado anual si cada variable sube o baja un {pct} y el resto se queda igual. La línea discontinua "
              "es el escenario base.",
        "gl": "Resultado anual se cada variable sobe ou baixa un {pct} e o resto queda igual. A liña descontinua é "
              "o escenario base.",
        "en": "Annual result if each variable rises or falls by {pct} and the rest stays the same. The dashed line "
              "is the base scenario."},
    "pdf.variable": {"es": "Variable", "gl": "Variable", "en": "Variable"},
    "pdf.si_baja": {"es": "Si baja", "gl": "Se baixa", "en": "If it falls"},
    "pdf.si_sube": {"es": "Si sube", "gl": "Se sobe", "en": "If it rises"},
    "pdf.sector": {"es": "Comparación con el sector", "gl": "Comparación co sector", "en": "Comparison with the sector"},
    "pdf.sector.texto": {
        "es": "Margen del escenario base: {margen} de las ventas. Excedente bruto de explotación medio de la "
              "actividad CNAE {cnae} en España en {periodo}: {ebe} (INE, Estadística Estructural de Empresas).",
        "gl": "Marxe do escenario base: {margen} das vendas. Excedente bruto de explotación medio da actividade "
              "CNAE {cnae} en España en {periodo}: {ebe} (INE, Estatística Estrutural de Empresas).",
        "en": "Base scenario margin: {margen} of sales. Average gross operating surplus of CNAE activity {cnae} in "
              "Spain in {periodo}: {ebe} (INE, Structural Business Statistics)."},
    "pdf.sector.alto": {"es": "Un margen muy por encima del sector pide revisar los supuestos.",
                        "gl": "Unha marxe moi por riba do sector pide revisar os supostos.",
                        "en": "A margin far above the sector's calls for a review of the assumptions."},
    "pdf.sector.negativo": {"es": "Con estos supuestos el negocio no cubre sus costes.",
                            "gl": "Con estes supostos o negocio non cobre os seus custos.",
                            "en": "With these assumptions the business does not cover its costs."},
    "pdf.avisos": {"es": "Avisos", "gl": "Avisos", "en": "Warnings"},
    "pdf.fuentes": {"es": "Fuentes", "gl": "Fontes", "en": "Sources"},
    "pdf.fuente": {"es": "Fuente", "gl": "Fonte", "en": "Source"},
    "pdf.licencia": {"es": "Licencia y atribución", "gl": "Licenza e atribución", "en": "Licence and attribution"},
    "pdf.datos_de": {"es": "Datos de", "gl": "Datos de", "en": "Data as of"},
    "pdf.atribucion": {
        "es": "Mapa base y comercios: © colaboradores de OpenStreetMap (ODbL). Alojamientos: Fonte dos datos: "
              "Xunta de Galicia (CC BY-SA 4.0). Estadísticas: Fuente: INE (CC BY 4.0).",
        "gl": "Mapa base e comercios: © colaboradores de OpenStreetMap (ODbL). Aloxamentos: Fonte dos datos: "
              "Xunta de Galicia (CC BY-SA 4.0). Estatísticas: Fonte: INE (CC BY 4.0).",
        "en": "Base map and shops: © OpenStreetMap contributors (ODbL). Accommodation: Fonte dos datos: Xunta de "
              "Galicia (CC BY-SA 4.0). Statistics: Source: INE (CC BY 4.0)."},

    # ------------------------------------------------------------------ informe XLSX
    "xlsx.hoja.supuestos": {"es": "Supuestos", "gl": "Supostos", "en": "Assumptions"},
    "xlsx.hoja.anio": {"es": "Año tipo", "gl": "Ano tipo", "en": "Typical year"},
    "xlsx.hoja.escenarios": {"es": "Escenarios", "gl": "Escenarios", "en": "Scenarios"},
    "xlsx.hoja.fuentes": {"es": "Fuentes", "gl": "Fontes", "en": "Sources"},
    "xlsx.titulo": {"es": "Viabilidad de {sector} en {lugar} ({municipio})",
                    "gl": "Viabilidade de {sector} en {lugar} ({municipio})",
                    "en": "Viability of {sector} in {lugar} ({municipio})"},
    "xlsx.leyenda": {
        "es": "Celdas en azul: supuestos que puedes cambiar; el resto se recalcula. Fondo amarillo: revísalo primero.",
        "gl": "Celas en azul: supostos que podes cambiar; o resto recalcúlase. Fondo amarelo: revísao primeiro.",
        "en": "Blue cells: assumptions you can change; everything else recalculates. Yellow fill: check it first."},
    "xlsx.unidad": {"es": "Unidad", "gl": "Unidade", "en": "Unit"},
    "xlsx.anio.titulo": {"es": "Año tipo, mes a mes", "gl": "Ano tipo, mes a mes", "en": "Typical year, month by month"},
    "xlsx.anio.nota": {
        "es": "Abierto: 1 = sí, 0 = no (editable). Los meses cerrados no tienen ventas ni personal; alquiler y otros "
              "fijos se pagan todo el año.",
        "gl": "Aberto: 1 = si, 0 = non (editable). Os meses pechados non teñen vendas nin persoal; o aluguer e "
              "outros fixos páganse todo o ano.",
        "en": "Open: 1 = yes, 0 = no (editable). Closed months have no sales or staff; rent and other fixed costs "
              "are paid all year round."},
    "xlsx.col.mes": {"es": "Mes", "gl": "Mes", "en": "Month"},
    "xlsx.col.dias": {"es": "Días", "gl": "Días", "en": "Days"},
    "xlsx.col.reparto": {"es": "Reparto de peregrinos (oficial)", "gl": "Reparto de peregrinos (oficial)",
                         "en": "Pilgrim share (official)"},
    "xlsx.col.abierto": {"es": "Abierto", "gl": "Aberto", "en": "Open"},
    "xlsx.col.pasan": {"es": "Peregrinos que pasan", "gl": "Peregrinos que pasan", "en": "Pilgrims passing"},
    "xlsx.col.ocupacion": {"es": "Ocupación de referencia (INE)", "gl": "Ocupación de referencia (INE)",
                           "en": "Reference occupancy (INE)"},
    "xlsx.col.plazas_noche": {"es": "Plazas-noche vendidas", "gl": "Prazas-noite vendidas", "en": "Bed-nights sold"},
    "xlsx.col.clientes": {"es": "Clientes", "gl": "Clientes", "en": "Customers"},
    "xlsx.col.ventas": {"es": "Ventas", "gl": "Vendas", "en": "Sales"},
    "xlsx.col.coste_variable": {"es": "Coste variable", "gl": "Custo variable", "en": "Variable cost"},
    "xlsx.col.personal": {"es": "Personal", "gl": "Persoal", "en": "Staff"},
    "xlsx.col.fijos": {"es": "Alquiler y otros fijos", "gl": "Aluguer e outros fixos", "en": "Rent and other fixed"},
    "xlsx.col.resultado": {"es": "Resultado", "gl": "Resultado", "en": "Result"},
    "xlsx.anio": {"es": "Año", "gl": "Ano", "en": "Year"},
    "xlsx.margen": {"es": "Margen sobre ventas", "gl": "Marxe sobre vendas", "en": "Margin on sales"},
    "xlsx.dias_abiertos": {"es": "Días abiertos", "gl": "Días abertos", "en": "Days open"},
    "xlsx.plazas_media": {"es": "Plazas ocupadas por noche (media de los días abiertos)",
                          "gl": "Prazas ocupadas por noite (media dos días abertos)",
                          "en": "Beds occupied per night (average of days open)"},
    "xlsx.clientes_media": {"es": "Clientes al día (media de los días abiertos)",
                            "gl": "Clientes ao día (media dos días abertos)",
                            "en": "Customers per day (average of days open)"},
    "xlsx.plazas_equilibrio": {"es": "Plazas ocupadas por noche para cubrir costes",
                               "gl": "Prazas ocupadas por noite para cubrir custos",
                               "en": "Beds occupied per night to cover costs"},
    "xlsx.clientes_equilibrio": {"es": "Clientes al día para cubrir costes", "gl": "Clientes ao día para cubrir custos",
                                 "en": "Customers per day to cover costs"},
    "xlsx.recuperar": {"es": "Meses para recuperar la inversión (aprox.)",
                       "gl": "Meses para recuperar o investimento (aprox.)",
                       "en": "Months to recover the investment (approx.)"},
    "xlsx.no_recupera": {"es": "no se recupera", "gl": "non se recupera", "en": "not recovered"},
    "xlsx.recuperar.nota": {
        "es": "La web cuenta la recuperación mes a mes desde la apertura; aquí es la división simple (inversión "
              "entre resultado mensual medio).",
        "gl": "A web conta a recuperación mes a mes desde a apertura; aquí é a división simple (investimento entre "
              "resultado mensual medio).",
        "en": "The website counts payback month by month from opening day; here it is a simple division "
              "(investment over average monthly result)."},
    "xlsx.esc.titulo": {
        "es": "Escenarios y sensibilidad (calculados por la plataforma con los supuestos de la hoja {hoja})",
        "gl": "Escenarios e sensibilidade (calculados pola plataforma cos supostos da folla {hoja})",
        "en": "Scenarios and sensitivity (calculated by the platform with the assumptions on the {hoja} sheet)"},
    "xlsx.esc.demanda": {"es": "Demanda ×", "gl": "Demanda ×", "en": "Demand ×"},
    "xlsx.esc.ticket": {"es": "Ticket ×", "gl": "Tique ×", "en": "Spend ×"},
    "xlsx.esc.costes": {"es": "Costes ×", "gl": "Custos ×", "en": "Costs ×"},
    "xlsx.esc.meses": {"es": "Meses para recuperar", "gl": "Meses para recuperar", "en": "Months to recover"},
    "xlsx.sens.titulo": {"es": "Sensibilidad: resultado anual al mover cada variable ±{pct}",
                         "gl": "Sensibilidade: resultado anual ao mover cada variable ±{pct}",
                         "en": "Sensitivity: annual result when each variable moves ±{pct}"},
    "xlsx.sens.bajo": {"es": "Resultado con -", "gl": "Resultado con -", "en": "Result at -"},
    "xlsx.sens.alto": {"es": "Resultado con +", "gl": "Resultado con +", "en": "Result at +"},
    "xlsx.sens.amplitud": {"es": "Amplitud", "gl": "Amplitude", "en": "Spread"},
    "xlsx.redondeo": {"es": "Cifras redondeadas a dos cifras significativas: son estimaciones.",
                      "gl": "Cifras redondeadas a dúas cifras significativas: son estimacións.",
                      "en": "Figures rounded to two significant digits: they are estimates."},
    "xlsx.f.nombre": {"es": "Nombre", "gl": "Nome", "en": "Name"},
    "xlsx.f.organismo": {"es": "Organismo", "gl": "Organismo", "en": "Publisher"},
    "xlsx.f.licencia": {"es": "Licencia", "gl": "Licenza", "en": "Licence"},
    "xlsx.f.atribucion": {"es": "Atribución", "gl": "Atribución", "en": "Attribution"},
    "xlsx.f.metodo": {"es": "Método", "gl": "Método", "en": "Method"},
    "xlsx.f.limitaciones": {"es": "Limitaciones", "gl": "Limitacións", "en": "Limitations"},
    "err.limite": {
        "es": "Demasiadas peticiones seguidas. Espera unos segundos e inténtalo de nuevo.",
        "gl": "Demasiadas peticións seguidas. Agarda uns segundos e téntao de novo.",
        "en": "Too many requests in a short time. Please wait a few seconds and try again.",
    },
}
