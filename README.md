# BIMburgo · modelos

Repositorio de los modelos IFC de [BIMburgo](https://eymira.es/bimburgo): un modelo por parcela catastral, con su ficha.

```
municipios/<municipio>/modelos/<RC>/<RC>.ifc
municipios/<municipio>/modelos/<RC>/ficha.json
```

- **Colaborar con Claude:** clona el repositorio y pídele a Claude que modele la parcela. Leerá `CLAUDE.md`, que tiene la guía de modelado.
- **Colaborar sin GitHub:** el formulario «Colabora» del visor abre aquí una pull request por ti.
- Cada pull request se comprueba sola (`scripts/validar.py`). Al aprobarla, se publica en el visor.

---

## Puesta en marcha (solo Giovanni, una vez)

### 1. Cuenta y organización
1. Crea tu cuenta en github.com.
2. Crea una organización gratuita llamada `bimburgo` (menú de tu foto › Your organizations › New organization › Free).
3. Dentro, crea el repositorio `bimburgo` (público o privado) y sube el contenido de esta carpeta.
4. Las tres tareas automáticas están en `_workflows/`. Muévelas a `.github/workflows/` antes de subir (o, en GitHub, Add file › Create new file con el nombre `.github/workflows/validar.yml` y pega el contenido; igual con `publicar.yml` y `ekiwi.yml`). Después borra `_workflows/`.

### 2. Proteger `main`
Settings › Branches › Add rule para `main`:
- Require a pull request before merging (1 aprobación).
- Require status checks to pass: `validar`.

### 3. Secretos (Settings › Secrets and variables › Actions)
| Nombre | Qué es |
|---|---|
| `SFTP_HOST` | Servidor SFTP de one.com (en el panel de one.com, apartado SSH/SFTP) |
| `SFTP_USER` | Usuario SFTP |
| `SFTP_PASS` | Contraseña SFTP |
| `SFTP_RUTA` | Carpeta de BIMburgo en el servidor, p. ej. `/www/bimburgo` |
| `EKIWI_DB_URL` | `postgresql://usuario:clave@host:5432/base` de la réplica de lectura de TMF |
| `EKIWI_SQL` | Consulta de vehículos (ver abajo) |
| `EKIWI_DESTINO` | Ruta completa de `ekiwi.json` en el servidor |

Los secretos se guardan cifrados: nadie, ni los colaboradores, puede leerlos.

### 4. Colaboradores
Settings › Collaborators › Add people, con permiso **Write**. Pueden crear ramas y pull requests; solo tú apruebas.

### 5. Formulario «Colabora»
1. En github.com › Settings › Developer settings › Fine-grained tokens, crea un token solo para el repositorio `bimburgo/bimburgo` con **Contents** y **Pull requests** en «Read and write».
2. Guárdalo en el servidor, fuera de la carpeta pública, en `privado/github.php`:
   ```php
   <?php return ['token' => 'github_pat_…', 'repo' => 'bimburgo/bimburgo', 'rama' => 'main'];
   ```
3. `servidor/colabora_github.php` lo usa para abrir la pull request (ver `INTEGRACION.md`).

### 6. Ekiwi
`EKIWI_SQL` debe devolver solo vehículos, con estas columnas exactas:
`id, tipo, nombre, lat, lon, bateria, en_uso`.
La tarea `Ekiwi cada 30 minutos` la ejecuta y sube `ekiwi.json`. Para probarla: Actions › Ekiwi cada 30 minutos › Run workflow.

GitHub pausa las tareas programadas si el repositorio pasa 60 días sin cambios.
