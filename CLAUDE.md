# BIMburgo · guía para Claude

Este repositorio guarda los modelos IFC de BIMburgo (eymira.es/bimburgo), un BIM de cada municipio con sus edificios, su urbanización y su subsuelo. Si vas a modelar o a revisar un modelo, sigue esta guía al pie de la letra.

## Cómo se aporta un modelo

1. Crea una rama: `modelo/<municipio>-<referencia catastral>` (p. ej. `modelo/valladolid-6227326UM5162E`).
2. Pon los archivos en `municipios/<municipio>/modelos/<RC>/`:
   - `<RC>.ifc` — el modelo.
   - `ficha.json` — copia `plantilla/ficha.json` y rellénala.
3. Ejecuta `python3 scripts/validar.py` y corrige todo lo que salga en rojo.
4. Abre una pull request contra `main`. Giovanni la revisa; al aprobarla se publica sola.

Nunca subas directamente a `main` ni toques `.github/`.

## Reglas de modelado

### Base y fuentes
- La planta parte siempre de Catastro (contorno, medidas, situación). Solo una medida real puede mandar sobre Catastro.
- Fotos y LiDAR solo completan. Mandan las fotos sobre los planos de proyecto; los planos sirven para ajustar dimensiones, sin fiarse al 100%.
- No inventes detalles: solo lo que sea fiable (fotos, planos, mediciones).
- No uses ni cites modelos de 3D Warehouse.
- Alturas desde Catastro: planta baja 4,00m; plantas de 3,00m, o de 2,85m en edificios desde los años 60. Bajo cubierta cuenta desde 1,50m.
- Las cotas absolutas salen de la cartografía municipal.

### Un IFC por parcela
- Un IFC por referencia catastral. Todo lo de una misma parcela va en el mismo IFC (p. ej. un aparcamiento y sus casetas).
- El modelo se ajusta a su parcela de Catastro. La urbanización no entra en la parcela de un edificio.
- Un proyecto futuro sustituye la referencia catastral completa.

### Estándar IFC
- IFC 4.3 (`IFC4X3_ADD2`) de buildingSMART.
- Georreferenciado: `IfcMapConversion` en EPSG:25830, con la cota sobre el nivel del mar.
- Todo dividido por plantas (`IfcBuildingStorey`).
- Un único forjado por planta (`IfcSlab`), aunque el edificio tenga varias partes.
- Fachadas continuas: el muro de cada planta va del suelo de esa planta al suelo de la siguiente. Si la balconera no coincide con Catastro, el forjado va a la altura de la balconera.
- Ventanas como `IfcWindow` que abren un hueco (`IfcOpeningElement`) en el muro.
- Un arco es un muro con una apertura que incluye el arco, sin geometrías partidas.
- Pilastras como elementos únicos, no partidas en dos.
- Cornisas como vigas (`IfcBeam`).
- Cubiertas en `IfcRoof`/`IfcSlab` de cubierta; forjados intermedios como forjados; fachadas exteriores siempre en la envolvente.
- Árboles como `IfcGeographicElement` (VEGETATION), uno por árbol.
- Sótanos y aparcamientos bajo rasante; el primer forjado bajo una plaza va como cubierta.
- Modelos limpios: sin líneas ni geometrías raras, los menos muros y huecos posibles.

### Edificios que ya no existen
- Llevan siempre año de construcción y de demolición en `ficha.json`, para la línea del tiempo.

## Ficha (`ficha.json`)

- `autor`: nombre, estudio y web (opcional).
- `fuentes`: lista corta (volumen de Catastro, fotografías, LiDAR, planos del AMVA…), sin explicaciones.
- `referencias`: citas como en un artículo científico, si las hay.
- `historia`: solo historia (año, arquitecto, promotor, usos anteriores, anécdotas). Sin describir el edificio ni sus materiales.
- `arquitecto` y `promotor`, si se conocen.
- `desde` / `hasta`: años de existencia (`hasta: null` si sigue en pie).

## Qué no hacer
- No subas archivos de más de 50MB.
- No subas fotos, planos ni documentos con derechos: solo el IFC y la ficha.
- No modifiques modelos de otros autores sin decirlo en la pull request.
