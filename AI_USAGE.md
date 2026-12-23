# Uso de IA

Este archivo registra el uso de inteligencia artificial durante el desarrollo del proyecto: la finalidad de cada uso y el prompt literal utilizado.

## 1. Estructura inicial del proyecto (2026-12-22)

**Finalidad:** Crear la estructura base del laboratorio, el `.gitignore`, el stack de Docker Compose con Falco, Falcosidekick, Falcosidekick UI, Redis y un contenedor víctima, y documentar los volúmenes y permisos de Falco.

**Prompt:**

```text
Crea la estructura inicial de un proyecto llamado "falco-runtime-security-lab" orientado a seguridad en runtime para contenedores con Falco y Falcosidekick.

1. Crea estas carpetas:
   - .github/workflows/
   - falco/rules/
   - scripts/
   - docs/screenshots/
2. Crea un archivo .gitignore adecuado para Docker, Python y archivos temporales.
3. Crea un docker-compose.yml que levante:
   - Un contenedor víctima ligero basado en Alpine o Nginx (por ejemplo, nginx:alpine con curl instalado o manteniendo un proceso activo) llamado "victim-app".
   - Falco (usando la imagen oficial falcosecurity/falco) configurado para usar el driver modern_ebpf, montando ./falco/rules/custom_rules.yaml en modo solo lectura y enviando alertas por HTTP a falcosidekick.
   - Falcosidekick (falcosecurity/falcosidekick) conectado con Falcosidekick UI (falcosecurity/falcosidekick-ui) y Redis si lo requiere la UI, exponiendo el puerto 2802 en localhost para ver las alertas en el navegador.
4. Asegúrate de documentar con comentarios breves los volúmenes y permisos privilegiados necesarios para Falco.
```

## 2. Configuración de Falco y reglas personalizadas (2026-12-22)

**Finalidad:** Configurar Falco con motor modern_ebpf, salida JSON y envío de alertas por HTTP a Falcosidekick, y crear reglas personalizadas de detección de intrusiones para el contenedor víctima con listas y macros reutilizables.

**Prompt:**

```text
Ahora configura Falco y crea las reglas personalizadas de detección de intrusiones.

1. Crea falco/falco.yaml (o ajusta el mínimo necesario para que Falco cargue custom_rules.yaml, active json_output y envíe eventos por http_output a http://falcosidekick:2801/).
2. Crea falco/rules/custom_rules.yaml con 4 reglas personalizadas claras, bien comentadas y con macros/listas reutilizables para reducir falsos positivos:
   - Shell interactiva abierta en el contenedor víctima (CRITICAL).
   - Lectura o intento de acceso a archivos sensibles como /etc/shadow o /etc/passwd (CRITICAL).
   - Descarga o creación de un archivo ejecutable en /tmp (WARNING).
   - Ejecución de utilidades de red/reconocimiento inesperadas (ej. curl, wget, nc) dentro del contenedor víctima (WARNING).
3. Añade un campo output descriptivo en cada regla que incluya el nombre del contenedor, el usuario, el proceso y el archivo o comando implicado.
4. Si tienes acceso a Docker o a la imagen de Falco, valida la sintaxis de custom_rules.yaml con "falco --validate". Si no puedes ejecutarlo aquí, revísalo manualmente buscando errores de YAML o macros inexistentes.
```

## 3. Script de simulación de ataques (2026-12-22)

**Finalidad:** Crear un script Bash que simule de forma controlada y segura los escenarios de ataque detectados por las reglas personalizadas de Falco sobre el contenedor `victim-app`.

**Prompt:**

```text
Crea un script en Bash en scripts/simulate_attacks.sh que permita simular de forma controlada y segura los ataques que detectan nuestras reglas de Falco sobre el contenedor "victim-app".

Requisitos:
- Debe aceptar argumentos: shell, sensitive, tmp_exec, recon, all y help.
- Cada escenario debe imprimir qué ataque está simulando, qué regla de Falco debería dispararse y qué severidad se espera.
- Usa "set -euo pipefail", comprueba que el contenedor "victim-app" está corriendo antes de ejecutar nada y limpia los archivos temporales que cree en /tmp.
- Dale permisos de ejecución al archivo (chmod +x scripts/simulate_attacks.sh).
```

## 4. Workflow de validación en GitHub Actions (2026-12-22)

**Finalidad:** Añadir un workflow de integración continua que valide las reglas personalizadas de Falco, la sintaxis del script de simulación y la configuración de Docker Compose en cada push y pull request a la rama principal.

**Prompt:**

```text
Crea un workflow de GitHub Actions en .github/workflows/validate-rules.yml para validar automáticamente las reglas de Falco y la sintaxis de los scripts en cada push y pull request a la rama main.

El workflow debe incluir dos pasos/jobs:
1. Validar falco/rules/custom_rules.yaml usando el contenedor oficial falcosecurity/falco (con el flag -V / --validate).
2. Validar scripts/simulate_attacks.sh usando shellcheck (y/o bash -n).
3. Comprobar que docker-compose.yml tiene sintaxis válida con "docker compose config --quiet".

Usa versiones estables de actions/checkout y mantén el archivo limpio y comentado.
```

## 5. Respuesta automática ante incidentes e integración con Discord (2026-12-22)

**Finalidad:** Añadir un respondedor automático que pausa o detiene `victim-app` ante alertas críticas recibidas desde Falcosidekick, e integrar el envío de alertas a Discord y al propio respondedor mediante variables de entorno y un perfil opcional de Docker Compose.

**Prompt:**

```text
Vamos a añadir dos mejoras: un extra de respuesta automática ante incidentes (SOAR básico) y el envío de alertas en tiempo real a un webhook de Discord.

1. Respuesta automática (responder.py):
   - Crea scripts/responder.py usando solo librería estándar de Python o Flask (el más limpio y ligero) que exponga un endpoint POST /webhook para recibir eventos JSON de Falcosidekick.
   - Cuando reciba una alerta con priority "Critical" (o CRITICAL) cuyo contenedor afectado sea "victim-app", debe registrar el evento en consola/log y detener (o pausar) el contenedor usando el Docker SDK o la API/socket de Docker.
   - Añade un modo "DRY_RUN=true" por variable de entorno para poder probarlo sin parar el contenedor accidentalmente.
   - Crea un Dockerfile mínimo (scripts/Dockerfile.responder) e intégralo de forma opcional en docker-compose.yml bajo un perfil llamado "auto-response".

2. Integración con Discord en Falcosidekick:
   - Configura el servicio falcosidekick en docker-compose.yml para que envíe también las alertas a Discord mediante la variable de entorno DISCORD_WEBHOOKURL (y opcionalmente DISCORD_MINIMUMPRIORITY=warning para evitar ruido).
   - Añade también la configuración de webhook en falcosidekick para reenviar eventos a http://responder:5000/webhook cuando el perfil "auto-response" esté activo.
   - Usa un archivo .env para almacenar DISCORD_WEBHOOKURL de forma segura (sin poner la URL en texto plano dentro de docker-compose.yml).
   - Asegúrate de que ".env" esté incluido en .gitignore y crea un archivo ".env.example" con la variable vacía de plantilla (DISCORD_WEBHOOKURL=).
```

## 6. Documentación del proyecto con README.md (2026-12-22)

**Finalidad:** Redactar un README.md profesional y visual en español que documente la arquitectura, el despliegue, los escenarios de ataque, la respuesta automática, el CI, las reglas personalizadas, las evidencias y las instrucciones de limpieza, verificando que rutas, archivos, variables y comandos coincidan con el repositorio real.

**Prompt:**

```text
Redacta un README.md profesional, claro y visual en español para presentar este repositorio en GitHub como un proyecto técnico de seguridad en runtime para contenedores.

Debe incluir:
1. Título, breve descripción del proyecto y badges útiles (Falco, Docker, GitHub Actions).
2. Diagrama de arquitectura en texto/Mermaid mostrando el flujo completo: victim-app -> Falco (eBPF) -> Falcosidekick -> [Falcosidekick UI, Discord Webhook y opcionalmente responder.py].
3. Requisitos previos (Linux o WSL2 con soporte eBPF, Docker y Docker Compose).
4. Guía rápida de despliegue paso a paso:
   - Configuración opcional de alertas en Discord copiando .env.example a .env y añadiendo DISCORD_WEBHOOKURL (sin subir secretos al repositorio).
   - Levantar el entorno base (docker compose up -d) y abrir Falcosidekick UI en http://localhost:2802.
   - Ejecutar los escenarios de prueba con scripts/simulate_attacks.sh.
   - Activar el modo de respuesta automática opcional usando docker-compose.auto-response.yml y el perfil auto-response (incluyendo el uso de la variable DRY_RUN).
5. Tabla resumen con: Argumento del script | Ataque simulado | Regla de Falco disparada | Severidad.
6. Explicación breve de cómo funciona el CI en GitHub Actions y del diseño de las reglas personalizadas para reducir falsos positivos.
7. Sección de "Capturas y evidencias" enlazando a placeholders claros en docs/screenshots/ (por ejemplo, alertas en Falcosidekick UI y notificaciones en Discord) para que yo añada mis capturas reales.
8. Instrucciones de limpieza (docker compose down -v) y una breve nota de uso ético en entornos controlados.

Revisa que todos los nombres de archivos, rutas, variables de entorno y comandos mencionados en el README coincidan exactamente con los archivos reales del repositorio. 
```

## 7. Corrección de reglas personalizadas y visualización en Falcosidekick UI (2026-12-22)

**Finalidad:** Corregir las reglas personalizadas para que Falcosidekick UI acepte sus alertas, reducir falsos positivos en la detección de acceso a `/etc/passwd` y ajustar la regla de shell interactiva para que se dispare correctamente.

