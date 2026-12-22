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
