# Peregrinos: cifras oficiales de la Oficina del Peregrino

- **Fuente:** Oficina del Peregrino (SAMI Catedral de Santiago), panel estadístico público
  <https://oficinadelperegrino.com/estadisticas-nueva/>, leído el 14-12-2026. Los años 2023-2025 están cerrados;
  la Oficina revisa las cifras a posteriori (diferencias de unas pocas unidades).
- **Qué cuentan:** compostelas, es decir, peregrinos que piden el certificado (≥ 100 km a pie o a caballo,
  ≥ 200 km en bicicleta). Quien no lo pide, o recorre menos, no aparece: son una **cota inferior** del tráfico real.
- **Condiciones de uso:** el aviso legal del portal (<https://oficinadelperegrino.com/aviso-legal/>) no concede
  licencia abierta y reserva la reproducción y comunicación pública. Aquí se guardan solo los agregados mínimos que
  usa el modelo (totales por ruta, por mes y los lugares de inicio dentro de Galicia), con cita. **Pendiente:** pedir
  autorización a la Oficina antes de un uso comercial (ver `docs/auditoria.md`).

| Fichero | Contenido |
|---|---|
| `rutas.csv` | Compostelas por camino, 2023-2025 (visual «% Peregrinos por Camino»). |
| `inicios_galicia_2025.csv` | Lugares de inicio situados **dentro de Galicia** sobre cada ruta, 2025 (visual «% Peregrinos por Procedencia»). `nombre_osm` sirve para situarlos con los lugares de OpenStreetMap. |
| `meses.csv` | Compostelas por mes de llegada, 2023-2025 (pestaña «Mes»). En 2023 y 2024 la suma de meses es 713 y 350 menor que el total anual. |

**Asignación a rutas (decisión del modelo, no de la fuente):** los lugares de inicio fuera de Galicia no se asignan a
una ruta, porque la tabla de procedencias no dice qué camino siguió cada uno (asignar todos los inicios portugueses al
Portugués central supera su total oficial en unos 17.500). En su lugar, para cada ruta: *entrada por la frontera de
Galicia = total oficial de la ruta − inicios oficiales dentro de Galicia en esa ruta*.
