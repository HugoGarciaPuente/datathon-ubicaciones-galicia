# Etapas de referencia

Lugares de final de etapa de la parte gallega de cada ruta, en orden de marcha. Son la convención habitual de la
Federación Española de Asociaciones de Amigos del Camino de Santiago (FEAACS, caminosantiago.org, consultado el
14-12-2026), que es la misma que publica el CNIG en la serie CSANT. Solo se toman los **nombres de los lugares** (hechos);
los **kilómetros se miden sobre el eje de cada ruta** con referenciación lineal en PostGIS, porque los km publicados
no siempre cuadran con la geometría (p. ej. O Pedrouzo → Santiago figura con 30,23 km).

Una etapa de referencia **no es oficial ni obligatoria**: cada peregrino reparte su camino. Sirve para leer el
perfil y para ver dónde se concentra la pernocta.

`nombre_osm` es el nombre con el que se busca el lugar en OpenStreetMap; si hay varios lugares con ese nombre se
toma el más cercano al eje de la ruta, y se descarta si está a más de 3 km.
Cuando el nombre es ambiguo (hay varios lugares homónimos junto a la ruta), `cerca_lat`/`cerca_lon` dan un punto
aproximado y se toma el lugar con ese nombre más cercano a él (p. ej. «Vilanova» de Lourenzá frente a otras Vilanovas
del Camino del Norte).
