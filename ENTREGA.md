# Entrega de fase 1

- **Caso** AI Agent Marketplace.
- **Versión** 0.1.0 (código verificado en el commit `37026ac157a03103daeeeb197943617fa48693ab`).
- **Fecha** 3 de diciembre de 2026.
- **Integrante** Juan Diego Rojas.
- **Identificador de empaquetado** `juan-diego-rojas` (provisional).
- **Repositorio del grupo** [AI Agent Marketplace](https://github.com/jrojas-pena/ai-agent-marketplace).

## Instalación y datos de prueba

Copie `.env.example` a `.env` y ejecute `docker compose up --build -d --wait`. El [README.md](README.md) incluye las seis cuentas ficticias, las variables y el recorrido de los cinco módulos. Los importes de los formularios y de la API se introducen en centavos de USD.

## Cuentas de prueba

Cada cuenta comienza con USD 20. Los correos y las contraseñas de esta tabla corresponden al entorno ficticio configurado con `.env.example`.

| Rol | Correos | Contraseña |
|---|---|---|
| Administrador | admin@plantilla.test | `ADMIN_PASSWORD` (admin123) |
| Administrador | admin2@marketplace.test | `SEED_PASSWORD` (prueba123) |
| Desarrollador | dev1@marketplace.test y dev2@marketplace.test | `SEED_PASSWORD` |
| Empresa | empresa1@marketplace.test y empresa2@marketplace.test | `SEED_PASSWORD` |

## Estado de los módulos

Los cinco módulos están completos según el recorrido de aceptación descrito en el README.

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
