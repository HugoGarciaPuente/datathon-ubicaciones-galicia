# Resumen de skills y conectores

Qué skills y conectores han mejorado de verdad el proyecto, de más a menos impacto, y qué cambió gracias a cada uno.
El registro completo de búsquedas e instalaciones está en [`skills-log.md`](skills-log.md).

## Las que más pesaron

1. **Conector del INE (MCP).** Es la base de que ninguna cifra oficial sea inventada. Con él salen:
   - la población, las empresas y la renta de cada municipio;
   - la ocupación de albergues;
   - las proporciones de costes del sector.

   Cada cifra lleva su operación, su tabla y sus filtros citados. También dejó ver que la serie de viajeros en
   albergues (EOA) no sirve para tendencias, porque cambió lo que mide.
2. **`dataviz`.**
   - Su validador de paletas comprueba el daltonismo y el contraste en vez de fiarse del ojo, y obliga a validar el
     modo oscuro por separado.
   - De ahí salen la forma de «énfasis» del gráfico de estacionalidad (2025 destacado y los años anteriores
     apagados), la tabla alternativa de cada gráfico y el tooltip.
3. **`anthropic-skills:xlsx`.** El Excel lleva fórmulas vivas, no números copiados. Recalculado con LibreOffice,
   cuadra con la web (55.620 € frente a 56.000 €). Su script de recálculo no funciona en Windows; se usa
   LibreOffice directamente.
4. **`web-design-guidelines` y `accessibility`.** La auditoría encontró fallos reales:
   - el foco no se movía al cambiar de pantalla;
   - algunas pantallas no tenían un título h1;
   - los avisos que cambian no se anunciaban al lector de pantalla;
   - los controles del mapa estaban en inglés;
   - no se respetaba la preferencia de movimiento reducido.
5. **`anthropic-skills:deep-research`.** Sirvió para buscar las fuentes y sus licencias: la Oficina del Peregrino,
   el registro de alojamientos de la Xunta (REAT), OpenStreetMap y OpenFreeMap. Así la página de Fuentes indica qué
   se puede usar y con qué condiciones.

## Útiles en tareas concretas

6. **`kpi-dashboard-design`.** Marcó la estructura de la portada: pocas cifras, cada una con su contexto (variación
   desde 2023, cuota de la temporada), y del resumen al detalle.
7. **`data-quality-frameworks`.** Dio el método de la auditoría de datos: comprobar que los totales cuadran y que
   los márgenes están en rangos plausibles por sector. Con eso aparecieron el albergue que salía igual en todas
   partes y los bares sin tope de capacidad.
8. **`scikit-learn`.** Hizo que el modelo se validara de forma honesta: separando por ruta y en el tiempo, y
   comparado con alternativas simples, en lugar de una división aleatoria que habría inflado el acierto.
9. **`i18n-expert`.** Sirvió para la traducción a gallego e inglés:
   - que las claves coincidan en los tres idiomas;
   - que números y fechas sigan el formato de cada idioma;
   - que los errores de la API salgan traducidos.
10. **`docker-compose-patterns` y `multi-stage-dockerfile`.** Dejaron una imagen única con usuario sin privilegios y
    healthcheck, y una base de datos sin puertos abiertos. Es lo que hizo posible el enlace público.

## Las que menos aportaron

- **`find-skills`:** útil para descubrir `kpi-dashboard-design` y `data-quality-frameworks`, pero en precios de
  inmuebles y series temporales no encontró nada fiable.
- **Registro de conectores MCP:** no había nada de peregrinos ni de turismo, solo meteorología. No se conectó
  ninguno.
- **`anthropic-skills:pdf`, `fastapi` y `postgis`:** correctas pero rutinarias; apoyaron lo que ya se iba a hacer
  más que cambiarlo.

## Fuera de las skills

La herramienta que más errores evitó fue el **navegador integrado**. Mirar cada pantalla en móvil, en modo oscuro y
en los tres idiomas destapó:
- la navegación cortada a 1280 px;
- la portada en blanco por la caché del navegador;
- la barra de scroll de las pestañas de «Analizar».
