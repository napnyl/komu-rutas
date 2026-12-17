# Rutas y mapas de Komu

Calles de cada país para calcular rutas en auto y a pie, y mapas para verlas, **sin Internet**, en la app [Komu](https://komu.levantapps.com).

- Los archivos están en [Releases](../../releases), una por región y fecha. Los descarga la app; no hace falta bajarlos a mano.
- Se generan aquí mismo, con la acción **Generar rutas**, a partir de los extractos de [Geofabrik](https://download.geofabrik.de).
- Los mapas se generan con la acción **Generar mapas** (`build_tiles.py`); la app los descarga, firmados, del servidor de Komu.
- Komu comprueba cada archivo con una lista firmada que se publica aparte: un archivo cambiado se rechaza.
- El formato está descrito en `build_routes.py`. El motor de rutas es [Valhalla](https://github.com/valhalla/valhalla) (MIT).

## Datos

© colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright). Los archivos derivan de su base de datos y se ofrecen bajo la misma licencia, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
