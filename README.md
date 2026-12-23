# Falco Runtime Security Lab

**Laboratorio de seguridad en runtime para contenedores con Falco, eBPF y Falcosidekick.**

[![Falco](https://img.shields.io/badge/Falco-0.45.2-00A1E4)](https://falco.org/)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-v2-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![GitHub Actions](https://github.com/mgonzc29/falco-shift-right-lab/actions/workflows/validate-rules.yml/badge.svg)](https://github.com/mgonzc29/falco-shift-right-lab/actions/workflows/validate-rules.yml)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Este repositorio despliega un entorno reproducible con Docker Compose para detectar comportamiento anómalo dentro de un contenedor `victim-app` mediante Falco con el motor `modern_ebpf`. Las alertas se centralizan en Falcosidekick, se visualizan en Falcosidekick UI y pueden reenviarse opcionalmente a Discord y a un respondedor automático que pausa o detiene el contenedor comprometido.

## Características

- Detección en runtime basada en eBPF sin modificar la aplicación victim-app.
- Cuatro reglas personalizadas para shells interactivas, acceso a archivos sensibles, ejecución desde `/tmp` y herramientas de reconocimiento de red.
- Pipeline de alertas con Falco, Falcosidekick, Falcosidekick UI y Redis.
- Salida opcional a Discord mediante `DISCORD_WEBHOOKURL` desde `.env`.
- Respuesta automática opcional ante alertas `CRITICAL` sobre `victim-app` con `scripts/responder.py`.
- Validación continua de reglas, scripts y Docker Compose en GitHub Actions.

## Arquitectura

```mermaid
flowchart LR
    V["victim-app<br/>nginx:alpine"] -->|Syscalls y eventos| F["Falco 0.45.2<br/>modern_ebpf"]
    F -->|HTTP JSON<br/>http://falcosidekick:2801/| K["Falcosidekick 2.35.0"]
    K --> U["Falcosidekick UI<br/>http://localhost:2802"]
    U --> R[("Redis<br/>redis-stack-server")]
    K -->|Webhook HTTPS| D["Discord"]
    K -.->|Solo perfil auto-response<br/>http://responder:5000/webhook| A["responder.py<br/>POST /webhook"]
    A -.->|CRITICAL + victim-app<br/>pause o stop| V
```

- `victim-app`: contenedor nginx:alpine con `curl` instalado para simular actividad sospechosa.
- `falco`: imagen falcosecurity/falco:0.45.2 con motor `modern_ebpf`, salida JSON, envío HTTP a Falcosidekick y `rule_matching: all` para que las reglas personalizadas no queden ocultas por reglas por defecto que coincidan en el mismo evento.
- `falcosidekick`: imagen falcosecurity/falcosidekick:2.35.0; reenvía alertas a la UI, a Discord y, si se activa el override, al respondedor.
- `falcosidekick-ui` y `redis`: interfaz web en http://localhost:2802 y almacenamiento de alertas.
- `responder`: servicio opcional del perfil `auto-response`; recibe alertas en `POST /webhook` y actúa sobre `victim-app` a través del socket de Docker.

## Requisitos previos

- Linux o WSL2 con soporte de eBPF y `tracefs` disponible en `/sys/kernel/tracing`.
- Docker Engine en ejecución y Docker Compose v2 (`docker compose version`).
- Permisos para montar `/var/run/docker.sock`, `/proc`, `/etc` y `/sys/kernel/tracing` en los contenedores del laboratorio.
- Bash para ejecutar `scripts/simulate_attacks.sh`.

> Falco se ejecuta con `privileged: true` y los servicios montan el socket de Docker. Es configuración de laboratorio; en producción debe aplicarse el principio de mínimo privilegio.

## Despliegue rápido

### 1. Clonar el repositorio

```bash
git clone https://github.com/mgonzc29/falco-shift-right-lab.git
cd falco-shift-right-lab
```

### 2. Configurar alertas opcionales en Discord

Copia la plantilla y añade tu webhook real en `.env`. El archivo `.env` está ignorado por Git gracias a `.gitignore`; no subas secretos al repositorio.

```bash
cp .env.example .env
```

Edita `.env` y completa la variable:

```dotenv
DISCORD_WEBHOOKURL=https://discord.com/api/webhooks/tu-webhook
# DRY_RUN=true
```

Si no configuras Discord, deja `DISCORD_WEBHOOKURL=` vacío o no crees `.env`; el entorno base funciona igualmente. Falcosidekick enviará a Discord alertas de prioridad `warning` o superior según `DISCORD_MINIMUMPRIORITY: "warning"` en `docker-compose.yml`.

### 3. Levantar el entorno base

```bash
docker compose up -d
docker compose ps
```

Abre la interfaz de Falcosidekick UI en http://localhost:2802. Credenciales de laboratorio: usuario `admin` y contraseña `admin`.

Para seguir las alertas en tiempo real:

```bash
docker compose logs -f falco falcosidekick
```

El servicio `responder` no se inicia con el entorno base porque pertenece al perfil opcional `auto-response`.

### 4. Ejecutar los escenarios de prueba

Con `victim-app` en ejecución, lanza un escenario concreto o todos los escenarios:

```bash
./scripts/simulate_attacks.sh shell
./scripts/simulate_attacks.sh sensitive
./scripts/simulate_attacks.sh tmp_exec
./scripts/simulate_attacks.sh recon
./scripts/simulate_attacks.sh all
```

El script comprueba que `victim-app` esté corriendo, muestra el ataque simulado, la regla esperada y la severidad, y limpia los archivos temporales que crea en `/tmp`. Para ver la ayuda:

```bash
./scripts/simulate_attacks.sh help
```

### 5. Activar la respuesta automática opcional

El override `docker-compose.auto-response.yml` configura Falcosidekick para reenviar únicamente alertas `critical` a `http://responder:5000/webhook`. El respondedor solo actúa cuando la prioridad es `CRITICAL` y el contenedor afectado es `victim-app`.

Modo seguro con `DRY_RUN=true`: registra la acción que se ejecutaría sin pausar ni detener el contenedor.

```bash
DRY_RUN=true docker compose \
  -f docker-compose.yml \
  -f docker-compose.auto-response.yml \
  --profile auto-response up -d
```

También puedes descomentar `DRY_RUN=true` en `.env` y ejecutar el mismo comando sin la variable en línea. Prueba con un escenario `CRITICAL` y revisa los logs:

```bash
./scripts/simulate_attacks.sh shell
docker compose logs -f responder
```

Con `DRY_RUN=true`, la respuesta del endpoint debe ser `{"status": "dry-run", ...}` y `victim-app` debe seguir en ejecución.

Para activar la respuesta real por defecto (`pause`, pausa `victim-app` ante una alerta `CRITICAL`):

```bash
DRY_RUN=false docker compose \
  -f docker-compose.yml \
  -f docker-compose.auto-response.yml \
  --profile auto-response up -d
```

Tras ejecutar `./scripts/simulate_attacks.sh shell` o `./scripts/simulate_attacks.sh sensitive`, comprueba y reanuda el contenedor:

```bash
docker inspect -f '{{.State.Paused}}' victim-app
docker unpause victim-app
```

Para usar `stop` en lugar de `pause`:

```bash
DRY_RUN=false RESPONDER_ACTION=stop docker compose \
  -f docker-compose.yml \
  -f docker-compose.auto-response.yml \
  --profile auto-response up -d
docker start victim-app
```

Con el respondedor activo no ejecutes `./scripts/simulate_attacks.sh all` sin reanudar `victim-app`: el primer escenario `CRITICAL` pausará el contenedor y los escenarios siguientes no podrán ejecutarse hasta reanudarlo.

## Escenarios de prueba

| Argumento del script | Ataque simulado | Regla de Falco disparada | Severidad |
| --- | --- | --- | --- |
| `shell` | Apertura de una shell interactiva con TTY dentro de `victim-app`. | `Interactive Shell in Victim Container` | `CRITICAL` |
| `sensitive` | Lectura o intento de acceso a `/etc/passwd` y `/etc/shadow` dentro del contenedor. | `Sensitive File Access in Victim Container` | `CRITICAL` |
| `tmp_exec` | Creación de un script y asignación de permisos de ejecución en `/tmp`. | `Executable File Created in /tmp in Victim Container` | `WARNING` |
| `recon` | Ejecución de `curl` contra el servicio local `http://127.0.0.1/` dentro del contenedor. | `Unexpected Network Recon Tool in Victim Container` | `WARNING` |
| `all` | Ejecuta secuencialmente `shell`, `sensitive`, `tmp_exec` y `recon`. | Todas las reglas anteriores | `CRITICAL` y `WARNING` |
| `help` | Muestra la ayuda y los escenarios disponibles. | No aplica | No aplica |

## Integración continua y diseño de reglas

### GitHub Actions

El workflow `.github/workflows/validate-rules.yml` se ejecuta en cada `push` y `pull_request` dirigido a la rama `main`, con permisos mínimos de lectura (`contents: read`). Incluye dos jobs:

1. `validate-falco-rules`: ejecuta `falcosecurity/falco:0.45.2` con `--validate /tmp/custom_rules.yaml` sobre `falco/rules/custom_rules.yaml`, usando la misma versión de Falco que `docker-compose.yml`, y comprueba que los `output` de las reglas personalizadas sean ASCII para que Falcosidekick UI no los rechace.
2. `validate-scripts-and-compose`: valida la sintaxis de `scripts/simulate_attacks.sh` con `bash -n`, aplica `shellcheck` y comprueba `docker-compose.yml` con `docker compose config --quiet`.

El CI realiza validación estática: no levanta Falco con eBPF en los runners de GitHub Actions.

### Reglas personalizadas y reducción de falsos positivos

Falco se ejecuta con `rule_matching: all` en `falco/falco.yaml` para que una regla por defecto como `Terminal shell in container` no impida que se evalúe `Interactive Shell in Victim Container` sobre el mismo evento. Como contrapartida, una shell puede generar tanto la alerta por defecto (`Notice`) como la personalizada (`CRITICAL`).

Las reglas de `falco/rules/custom_rules.yaml` están acotadas al contenedor víctima mediante listas y macros reutilizables:

- `lab_victim_containers` limita la detección a `victim-app` y `lab_is_victim_container` excluye el host.
- `lab_shell_binaries` y `lab_interactive_shell` exigen un proceso shell con TTY (`proc.tty != 0`), reduciendo ruido de procesos no interactivos.
- `lab_sensitive_files` cubre archivos sensibles concretos y `lab_trusted_sensitive_access` permite únicamente la lectura legítima de `/etc/passwd` por `nginx`, `apk`, `curl`, `wget` y procesos `runc`.
- `lab_tmp_executable_creation` detecta escrituras ejecutables, cambios de permisos con bits de ejecución y descargas mediante `curl` o `wget` en `/tmp`.
- `lab_network_recon_binaries` concentra utilidades de red y reconocimiento para detectar actividad sospechosa sin reglas genéricas sobre cualquier proceso.

Cada regla incluye un `output` descriptivo con contenedor, usuario, proceso, comando y archivo implicado, además de etiquetas MITRE ATT&CK cuando corresponde.

## Capturas y evidencias

### Alertas en Falcosidekick UI

![Alertas en Falcosidekick UI](docs/screenshots/falcosidekick-ui.png)

### Notificaciones en Discord

![Notificaciones en Discord](docs/screenshots/discord-alertas.png)

## Limpieza del entorno

Detén y elimina los contenedores, redes y volúmenes del entorno base, incluido el volumen de Redis:

```bash
docker compose down -v
```

Si activaste el perfil `auto-response`, usa también el override para limpiar el respondedor:

```bash
docker compose \
  -f docker-compose.yml \
  -f docker-compose.auto-response.yml \
  --profile auto-response down -v
```

## Uso ético y alcance

Este proyecto tiene fines exclusivamente educativos y de laboratorio en entornos controlados. No ejecutes los escenarios de simulación ni técnicas de respuesta automática contra sistemas sin autorización explícita. Los permisos privilegiados de Falco y el montaje de `/var/run/docker.sock` son necesarios para el laboratorio, pero no deben trasladarse a producción sin aplicar controles de mínimo privilegio y aislamiento adecuados.

El registro de uso de IA durante el desarrollo se documenta en [`AI_USAGE.md`](AI_USAGE.md).
