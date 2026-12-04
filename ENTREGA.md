# Entrega de fase 1

- **Caso** AI Agent Marketplace.
- **Versión** 0.1.0.
- **Integrante** Juan Diego Rojas.
- **Identificador de empaquetado** `juan-diego-rojas` (provisional).
- **Repositorio del grupo** [AI Agent Marketplace](https://github.com/jrojas-pena/ai-agent-marketplace). Publicación de esta versión pendiente.

## Instalación y datos de prueba

Copie `.env.example` a `.env` y ejecute `docker compose up --build -d --wait`. El [README.md](README.md) incluye las seis cuentas ficticias, las variables y el recorrido de los cinco módulos. Los importes de los formularios y de la API se introducen en centavos de USD.

## Estado de los módulos

| Módulo | Funcionalidad implementada |
|---|---|
| Registro y verificación | Registro pendiente, aprobación manual y automática, clave en Mailpit y crédito de referido de USD 5. |
| Catálogo | Propuestas de desarrolladores, revisión administrativa y visibilidad según estado. |
| Ejecución manual | Clave de API, OpenRouter simulado, control de saldo, historial e idempotencia por clave de reintento. |
| Ejecución programada | Recurrencia y umbral de saldo despachados por el robot C++, con estado persistente. |
| Transferencias | Débito y crédito simultáneos con historial de movimientos. |

## Verificación

Los cinco módulos pasaron las pruebas HTTP de aceptación en una copia limpia con un volumen MySQL nuevo, usando Docker Compose con Podman como motor. Se comprobaron Mailpit, la aprobación concurrente, el historial aislado, los reintentos, la concurrencia de transferencias, ambos disparos programados y el reinicio del robot. También se comprobó que repetir la carga inicial conserva el saldo existente.

## Limitaciones

El simulador, Mailpit y los datos semilla están destinados al entorno local. El robot procesa una tarea por llamada de despacho. Si falla el correo de activación, el usuario puede generar una clave en el panel.
