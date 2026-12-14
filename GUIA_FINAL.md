# Guía paso a paso para inicializar SUMAQ

Esta guía inicia el MVP local con Docker Desktop. Los comandos están escritos para PowerShell y se ejecutan en Windows.

## Antes de comenzar

- Instala Docker Desktop y ábrelo.
- Espera hasta que Docker indique que el motor está activo.
- Ten la carpeta del repositorio SIGH-Sumaq_Ing_software1-m3 disponible.
- No compartas el archivo .env: contiene contraseñas y claves locales.

## Paso 1. Abre PowerShell en la carpeta del repositorio

En PowerShell, entra a la carpeta raíz del repositorio. Si PowerShell ya está abierto allí, ejecuta:

```powershell
Set-Location .\mvp_SGH
```


Al terminar, la ruta debe terminar en \mvp_SGH.

## Paso 2. Crea y configura .env

Crea la configuración local solo si todavía no existe:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```


En Notepad, reemplaza los valores de ejemplo:

1. Define POSTGRES_USER y POSTGRES_PASSWORD.
2. En DATABASE_URL, escribe los mismos datos antes de @db:5432/sumaq_hotel. Ejemplo de formato: postgresql+asyncpg://USUARIO:CLAVE@db:5432/sumaq_hotel.
3. Sustituye JWT_SECRET por una clave aleatoria de 32 bytes o más. Puedes generarla en PowerShell y copiar el resultado a .env:
```powershell
$secretBytes = New-Object byte[] 32
$secureRandom = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$secureRandom.GetBytes($secretBytes)
$jwtSecret = [System.BitConverter]::ToString($secretBytes).Replace("-", "").ToLowerInvariant()
$secureRandom.Dispose()
$jwtSecret
```

4. Define SEED_PASSWORD con una contraseña de al menos 8 caracteres. La usarás para entrar con las cuentas iniciales.
5. Para trabajar en la red local, conserva WEB_BIND=0.0.0.0:8083.

Guarda el archivo. No cambies la contraseña de PostgreSQL de un volumen que ya fue inicializado sin seguir la nota de diagnóstico al final.

## Paso 3. Valida la configuración e inicia Docker Compose

Desde mvp_SGH, ejecuta:

```powershell
Set-Location .\infra\docker
docker compose --env-file ..\..\.env config --quiet
docker compose --env-file ..\..\.env up -d --build
```


El primer inicio puede tardar mientras Docker descarga imágenes y construye la API. La API ejecuta las migraciones automáticamente antes de iniciar.

Comprueba que los servicios estén arriba:

```powershell
docker compose --env-file ..\..\.env ps
docker compose --env-file ..\..\.env logs --tail 50 api
```


Espera a que la API termine de iniciar antes de continuar.

## Paso 4. Crea las cuentas iniciales y datos de demostración

Ejecuta una sola vez:

```powershell
docker compose --env-file ..\..\.env exec api python -m scripts.seed
```


El seed crea un hotel de demostración con cuatro cuentas, tipos de habitación, 12 habitaciones, reservas y productos. Todas las cuentas usan el valor de SEED_PASSWORD configurado en el paso 2.

| Perfil | Correo |
|---|---|
| Administración | iris.p@example.org |
| Recepción | recepcion@sumaq.hotel |
| Caja | caja@sumaq.hotel |
| Limpieza | limpieza@sumaq.hotel |

Si la base ya tiene un hotel, el seed indica que ya existe y no reemplaza ni vuelve a cargar sus datos.

## Paso 5. Abre las aplicaciones

En la laptop:

- Web del personal: http://localhost:8083
- Web de reservas de huéspedes: http://localhost:8082

En la web del personal, inicia sesión con el correo del perfil y la contraseña SEED_PASSWORD. La web de huéspedes no necesita iniciar sesión.

Para administrar el catálogo, crea o modifica tipos y habitaciones desde la web del personal. La web pública lee el mismo catálogo de la base de datos y actualiza los resultados y el calendario cada 20 segundos mientras la página está abierta.

## Paso 6. Prueba desde un celular en la misma red Wi-Fi

1. Conecta el celular y la laptop a la misma red Wi-Fi.
2. En la laptop, ejecuta ipconfig y busca la dirección IPv4 del adaptador Wi-Fi activo.
3. En el celular, abre http://DIRECCION-IP-DE-LA-LAPTOP:8082 para la web de reservas. Para la web del personal, usa el puerto 8083.
4. Si Windows bloquea la conexión, permite los puertos TCP 8082 y 8083 en el perfil de red privada del Firewall. No desactives el firewall.

La IP puede cambiar cuando te conectes a otra red o reinicies el router; vuelve a consultarla con ipconfig si deja de abrir.

## Paso 7. Detén y vuelve a iniciar el sistema

Para apagar los contenedores sin borrar habitaciones, reservas ni cuentas:

```powershell
docker compose --env-file ..\..\.env down
```


Para volver a encenderlos, desde la misma carpeta:

```powershell
docker compose --env-file ..\..\.env up -d
```


Los datos permanecen en el volumen pgdata.

### Empezar de cero

Este comando elimina el volumen de PostgreSQL y, por tanto, borra todos los usuarios, habitaciones, reservas y demás datos guardados:

```powershell
docker compose --env-file ..\..\.env down -v
```


Después de eliminarlo, vuelve a iniciar con el Paso 3 y ejecuta otra vez el seed del Paso 4. No ejecutes down -v si necesitas conservar información.

## Diagnóstico rápido

- **Error de Docker API o daemon:** abre Docker Desktop y espera a que el motor esté listo; luego repite el comando.
- **“No configuration file provided”:** confirma que estás en mvp_SGH\infra\docker.
- **No abre la web en la laptop:** revisa docker compose ps; personal usa el puerto 8083, reservas usa 8082.
- **No abre desde el celular:** confirma que ambos dispositivos están en la misma Wi-Fi y revisa la regla del firewall para red privada.
- **La base rechaza las credenciales después de haberla usado antes:** PostgreSQL conserva el usuario y la contraseña del primer inicio del volumen. Restaura esos valores en .env; editar la plantilla no cambia las credenciales ya guardadas.

