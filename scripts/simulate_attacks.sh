#!/usr/bin/env bash
set -euo pipefail

CONTAINER_NAME="victim-app"
TMP_EXEC_FILE="/tmp/falco_lab_tmp_exec_$$.sh"

usage() {
  cat <<'EOF'
Uso: scripts/simulate_attacks.sh <escenario>

Escenarios:
  shell       Shell interactiva en victim-app (CRITICAL)
  sensitive   Acceso a /etc/shadow y /etc/passwd (CRITICAL)
  tmp_exec    Creación de un archivo ejecutable en /tmp (WARNING)
  recon       Ejecución de utilidad de red/reconocimiento (WARNING)
  all         Ejecuta todos los escenarios
  help        Muestra esta ayuda
EOF
}

print_scenario() {
  local scenario="$1"
  local description="$2"
  local rule="$3"
  local severity="$4"

  printf '\n=== Escenario: %s ===\n' "$scenario"
  printf 'Ataque simulado: %s\n' "$description"
  printf 'Regla de Falco esperada: %s\n' "$rule"
  printf 'Severidad esperada: %s\n' "$severity"
}

cleanup() {
  docker exec "$CONTAINER_NAME" rm -f "$TMP_EXEC_FILE" >/dev/null 2>&1 || true
}

check_container() {
  if ! command -v docker >/dev/null 2>&1; then
    printf 'Error: Docker no está disponible.\n' >&2
    exit 1
  fi

  local running
  running="$(docker inspect -f '{{.State.Running}}' "$CONTAINER_NAME" 2>/dev/null || true)"

  if [[ "$running" != "true" ]]; then
    printf 'Error: el contenedor "%s" no está en ejecución.\n' "$CONTAINER_NAME" >&2
    exit 1
  fi
}

run_shell() {
  print_scenario \
    "shell" \
    "Apertura de una shell interactiva con TTY dentro del contenedor." \
    "Interactive Shell in Victim Container" \
    "CRITICAL"

  docker exec -t "$CONTAINER_NAME" sh -c 'echo "Shell interactiva de laboratorio"; sleep 1' < /dev/null
}

run_sensitive() {
  print_scenario \
    "sensitive" \
    "Lectura y tentativa de acceso a /etc/passwd y /etc/shadow dentro del contenedor." \
    "Sensitive File Access in Victim Container" \
    "CRITICAL"

  docker exec "$CONTAINER_NAME" sh -c \
    'cat /etc/passwd >/dev/null 2>&1 || true; cat /etc/shadow >/dev/null 2>&1 || true'
}

run_tmp_exec() {
  print_scenario \
    "tmp_exec" \
    "Creación de un script y asignación de permisos de ejecución en /tmp." \
    "Executable File Created in /tmp in Victim Container" \
    "WARNING"

  docker exec "$CONTAINER_NAME" sh -c '
    file="$1"
    printf "%s\n" "#!/bin/sh" "echo Simulacion segura de Falco" > "$file"
    chmod +x "$file"
  ' sh "$TMP_EXEC_FILE"
}

run_recon() {
  print_scenario \
    "recon" \
    "Ejecución de curl contra el servicio local del contenedor." \
    "Unexpected Network Recon Tool in Victim Container" \
    "WARNING"

  docker exec "$CONTAINER_NAME" sh -c \
    'curl -sS --max-time 3 http://127.0.0.1/ >/dev/null 2>&1 || true'
}

run_all() {
  run_shell
  run_sensitive
  run_tmp_exec
  run_recon
}

if [[ $# -lt 1 ]]; then
  usage >&2
  exit 1
fi

case "$1" in
  help|-h|--help)
    usage
    exit 0
    ;;
  shell|sensitive|tmp_exec|recon|all)
    if [[ $# -ne 1 ]]; then
      printf 'Error: solo se permite un escenario por ejecución.\n' >&2
      usage >&2
      exit 1
    fi
    ;;
  *)
    printf 'Error: escenario desconocido: %s\n' "$1" >&2
    usage >&2
    exit 1
    ;;
esac

check_container
trap cleanup EXIT

case "$1" in
  shell)
    run_shell
    ;;
  sensitive)
    run_sensitive
    ;;
  tmp_exec)
    run_tmp_exec
    ;;
  recon)
    run_recon
    ;;
  all)
    run_all
    ;;
esac
