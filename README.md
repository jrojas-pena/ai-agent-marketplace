# AI Agent Marketplace

Fase 1 del proyecto de Seguridad en Software. La aplicación usa Vue, Flask, MySQL 8.4, un robot C++ y los servicios de prueba Mailpit y OpenRouter simulado.

## Instalación

1. Instale Docker con Compose v2. Use una copia nueva del código para la revisión.
2. Copie `.env.example` a `.env` con `cp .env.example .env` en Linux o macOS, o `Copy-Item .env.example .env` en PowerShell. Mantenga `CASO=marketplace` y deje vacía `EXTERNAL_API_BASE_URL` para usar el simulador.
3. Ejecute `docker compose up --build -d --wait`. Compose crea el volumen, inicializa MySQL y ejecuta la carga inicial antes de arrancar Flask.
4. Abra la [aplicación](http://localhost:8080) y [Mailpit](http://localhost:8025). Consulte `docker compose ps -a` y `docker compose logs seed backend worker` para revisar el arranque. El servicio `seed` debe finalizar con código 0.

Para detener el entorno, use `docker compose down`. Para repetir el ensayo con una base vacía sin borrar otra instalación, use un nombre de proyecto nuevo mediante `-p marketplace-ensayo` y detenga antes cualquier instancia que ocupe los mismos puertos.

## Cuentas ficticias

| Rol | Correos | Contraseña de prueba |
|---|---|---|
| Administrador | `admin@plantilla.test` | `ADMIN_PASSWORD` en `.env` (`admin123` en la plantilla) |
| Administrador | `admin2@marketplace.test` | `SEED_PASSWORD` (`prueba123`) |
| Desarrollador | `dev1@marketplace.test`, `dev2@marketplace.test` | `SEED_PASSWORD` |
| Empresa | `empresa1@marketplace.test`, `empresa2@marketplace.test` | `SEED_PASSWORD` |

Cada cuenta semilla comienza con USD 20 y un código de referido. Genere su primera clave de API en el panel. La carga inicial conserva el saldo y las credenciales existentes cuando se vuelve a ejecutar.

## Recorrido de aceptación

1. **Registro y referidos.** Copie el código de `dev1` y registre una empresa ficticia con ese código. Antes de aprobarla, confirme que el inicio de sesión devuelve un error. Apruebe desde el panel de administración. Para ensayar la vía automática, registre otra cuenta válida y espere hasta un minuto. Tras cada aprobación, compruebe la clave en Mailpit y el abono de USD 5 en el panel de `dev1`. El registro exige un perfil completo.
2. **Catálogo.** Con `dev1`, proponga un agente de 125 centavos, con modelo `simulado/eco-1` y URL de prueba `https://marketplace.test/demo`. Con una empresa, compruebe que la propuesta queda oculta hasta que un administrador la publique. Repita con una segunda propuesta y rechácela. Se guarda la URL de prueba como metadato. La ejecución invoca OpenRouter a través de la URL configurada en el servidor.
3. **Ejecución manual.** Envíe USD 5 a la empresa recién aprobada desde cualquier cuenta semilla. Ingrese con la empresa, seleccione el agente, pegue la clave de Mailpit y ejecute un prompt. Compruebe el resultado, la fecha, el cargo único de USD 1,25 y el saldo. Ingrese con otra cuenta y compruebe su propio historial. Para el caso de error del simulador, publique un agente con un modelo desconocido y confirme que la respuesta fallida deja el saldo intacto.
4. **Programación.** Con `empresa2`, programe una recurrencia de 10 segundos. Con `empresa1`, programe un umbral superior a su saldo actual por 200 centavos. Envíele USD 5 y pulse **Actualizar** para observar el disparo. La condición se ejecuta cuando el saldo supera estrictamente el umbral. Queda desarmada tras el éxito y se rearma cuando un débito deja el saldo en el umbral o por debajo. Un fallo reintenta tras 10 segundos y una recurrencia exitosa calcula el próximo vencimiento desde su finalización. Los vencimientos, el rearme, los cobros y el historial se guardan en MySQL. `docker compose restart worker` permite comprobar que el reinicio no repite un disparo confirmado.
5. **Transferencias.** Envíe 500 centavos de USD a una cuenta activa. Verifique un débito de USD 5 y un crédito de USD 5. Pruebe un importe cero o un importe superior al saldo. Use cuentas sin recurrencias durante la comparación de saldos.

## API y transacciones

La invocación manual recibe `POST /api/ejecuciones`, `Authorization: Bearer <clave>` y un JSON con `agente_id` y `prompt`. Reuse `Idempotency-Key` con los mismos datos al reintentar una solicitud cuyo resultado se desconoce. La API devuelve la ejecución existente si ya se confirmó. El simulador puede recibir una nueva llamada cuando se interrumpe la operación antes de confirmar el resultado.

El saldo se guarda en centavos enteros de USD. Una activación concede el bono dentro de su transacción. Las transferencias bloquean las dos billeteras por orden de identificador y registran ambos movimientos en la misma transacción. El despacho comparte la lógica de cargo e historial de la ejecución manual. MySQL guarda la huella de la clave y las contraseñas con scrypt para las cuentas nuevas. Las contraseñas existentes de la plantilla se actualizan después de un ingreso válido.

## Límites de la fase

El entorno está diseñado para datos ficticios y el simulador local. El robot despacha una tarea por ciclo y cada llamada al modelo puede demorar tareas posteriores. Si falla el correo tras una aprobación, la cuenta activa puede reemplazar su clave desde el panel. El panel muestra los últimos 100 movimientos y las últimas 100 ejecuciones. La API de historial permite consultar ejecuciones anteriores con `?antes=<id>`.

Consulte [ENTREGA.md](ENTREGA.md) para el estado de verificación y [GUIA_AUDITOR.md](GUIA_AUDITOR.md) para las instrucciones del curso.
