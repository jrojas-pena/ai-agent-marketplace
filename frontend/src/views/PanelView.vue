<script setup>
import { computed, onMounted, ref } from "vue";
import { api } from "@/api";
import { sesion } from "@/sesion";

const panel = ref(null);
const historial = ref([]);
const error = ref("");
const mensaje = ref("");
const ocupado = ref(false);
const nuevaClave = ref("");
const clave = ref("");
const propuesta = ref({ nombre: "", descripcion: "", precio: null, categoria: "", endpoint: "", modelo: "simulado/eco-1" });
const manual = ref({ agente_id: null, prompt: "" });
const tarea = ref({ agente_id: null, prompt: "", tipo: "intervalo", valor: 60 });
const destino = ref({ email: "", importe: 500 });
const publicados = computed(() => panel.value?.agentes.filter((agente) => agente.estado === "aprobado") ?? []);
const usd = (centavos) => new Intl.NumberFormat("es-CO", { style: "currency", currency: "USD" }).format(centavos / 100);
let reintento;

function publicar(ruta, cuerpo, headers) {
  return api(ruta, { metodo: "POST", cuerpo, headers });
}

async function cargar() {
  const [datos, invocaciones] = await Promise.all([api("/marketplace"), api("/ejecuciones")]);
  panel.value = datos;
  historial.value = invocaciones.ejecuciones;
}

async function operar(accion, exito) {
  if (ocupado.value) return;
  error.value = "";
  mensaje.value = "";
  ocupado.value = true;
  try {
    await accion();
    mensaje.value = exito ?? "";
  } catch (e) {
    error.value = e.message;
  } finally {
    ocupado.value = false;
  }
}

async function cambiar(ruta, cuerpo, exito) {
  await operar(async () => {
    const respuesta = await publicar(ruta, cuerpo);
    await cargar();
    if (respuesta.correo_enviado === false) {
      throw new Error("La cuenta quedó activa. El usuario puede generar su clave en el panel porque el correo falló.");
    }
  }, exito);
}

async function generarClave() {
  await operar(async () => {
    nuevaClave.value = (await publicar("/credencial")).clave;
    clave.value = nuevaClave.value;
  }, "Clave generada.");
}

async function ejecutarManual() {
  await operar(async () => {
    const cuerpo = { ...manual.value };
    const datos = JSON.stringify(cuerpo);
    if (reintento?.datos !== datos) reintento = { datos, id: crypto.randomUUID() };
    await publicar("/ejecuciones", cuerpo, {
      Authorization: `Bearer ${clave.value.trim()}`,
      "Idempotency-Key": reintento.id,
    });
    reintento = undefined;
    await cargar();
  }, "Ejecución registrada.");
}

onMounted(() => operar(cargar));
</script>

<template>
  <div class="col-xl-10">
    <div class="d-flex flex-wrap justify-content-between gap-2 align-items-center">
      <h1 class="h3 mb-0">Panel de AI Agent Marketplace</h1>
      <button class="btn btn-outline-secondary btn-sm" :disabled="ocupado" @click="operar(cargar)">Actualizar</button>
    </div>
    <p class="text-secondary mt-2">{{ sesion.usuario?.nombre }} · {{ sesion.usuario?.rol }}</p>
    <div v-if="mensaje || error" class="sticky-top alert mt-3" :class="error ? 'alert-danger' : 'alert-success'" role="status">
      {{ error || mensaje }}
    </div>

    <template v-if="panel">
      <section class="border rounded p-3 mb-4">
        <h2 class="h5">Mi cuenta</h2>
        <p>Saldo disponible <strong>{{ usd(panel.billetera.saldo) }}</strong> · Referido <code>{{ panel.billetera.codigo }}</code></p>
        <button type="button" class="btn btn-outline-dark btn-sm" :disabled="ocupado" @click="generarClave">Generar y reemplazar clave de API</button>
        <p v-if="nuevaClave" class="mt-2 mb-0">Guarda la clave <code class="text-break">{{ nuevaClave }}</code></p>
      </section>

      <section v-if="sesion.usuario?.rol === 'admin'" class="mb-4">
        <h2 class="h5">Solicitudes de cuenta</h2>
        <p v-if="!panel.pendientes.length">No hay cuentas pendientes.</p>
        <ul class="list-group">
          <li v-for="cuenta in panel.pendientes" :key="cuenta.id" class="list-group-item d-flex flex-wrap gap-2 align-items-center">
            <span class="me-auto">{{ cuenta.nombre }} · {{ cuenta.email }} · {{ cuenta.rol }}</span>
            <button class="btn btn-outline-success btn-sm" :disabled="ocupado" @click="cambiar('/cuentas/' + cuenta.id + '/revision', { decision: 'aprobar' }, 'Cuenta activada.')">Aprobar</button>
            <button class="btn btn-outline-danger btn-sm" :disabled="ocupado" @click="cambiar('/cuentas/' + cuenta.id + '/revision', { decision: 'rechazar' }, 'Cuenta rechazada.')">Rechazar</button>
          </li>
        </ul>
      </section>

      <section v-if="sesion.usuario?.rol === 'desarrollador'" class="border rounded p-3 mb-4">
        <h2 class="h5">Proponer agente</h2>
        <form class="row g-2" @submit.prevent="cambiar('/agentes', propuesta, 'Propuesta enviada a revisión.')">
          <label class="col-md-6">Nombre<input v-model="propuesta.nombre" class="form-control" required maxlength="120"></label>
          <label class="col-md-6">Categoría<input v-model="propuesta.categoria" class="form-control" required maxlength="100"></label>
          <label class="col-12">Descripción<textarea v-model="propuesta.descripcion" class="form-control" required maxlength="4000"></textarea></label>
          <label class="col-md-6">Precio en centavos de USD<input v-model.number="propuesta.precio" type="number" min="1" class="form-control" required></label>
          <label class="col-md-6">Modelo<input v-model="propuesta.modelo" class="form-control" required maxlength="160"></label>
          <label class="col-12">Endpoint de prueba<input v-model="propuesta.endpoint" type="url" class="form-control" required maxlength="500"></label>
          <div><button class="btn btn-dark btn-sm" :disabled="ocupado">Enviar propuesta</button></div>
        </form>
      </section>

      <section class="mb-4">
        <h2 class="h5">Catálogo y propuestas</h2>
        <p v-if="!panel.agentes.length">El catálogo está vacío.</p>
        <ul class="list-group">
          <li v-for="agente in panel.agentes" :key="agente.id" class="list-group-item">
            <strong>{{ agente.nombre }}</strong> · {{ agente.categoria }} · {{ usd(agente.precio) }} · {{ agente.estado }}
            <p class="mb-1">{{ agente.descripcion }}</p>
            <p class="small mb-1 text-break">{{ agente.modelo }} · {{ agente.endpoint }}</p>
            <div v-if="sesion.usuario?.rol === 'admin' && agente.estado === 'pendiente'" class="d-flex gap-2">
              <button class="btn btn-outline-success btn-sm" :disabled="ocupado" @click="cambiar('/agentes/' + agente.id + '/revision', { decision: 'aprobado' }, 'Agente publicado.')">Aprobar</button>
              <button class="btn btn-outline-danger btn-sm" :disabled="ocupado" @click="cambiar('/agentes/' + agente.id + '/revision', { decision: 'rechazado' }, 'Propuesta rechazada.')">Rechazar</button>
            </div>
          </li>
        </ul>
      </section>

      <div class="row g-3 mb-4">
        <section class="col-md-6">
          <form class="border rounded p-3 h-100 d-grid gap-2" @submit.prevent="ejecutarManual">
            <h2 class="h5">Ejecutar agente</h2>
            <label>Agente<select v-model.number="manual.agente_id" class="form-select" required>
              <option :value="null" disabled>Seleccionar</option>
              <option v-for="agente in publicados" :key="agente.id" :value="agente.id">{{ agente.nombre }}</option>
            </select></label>
            <label>Prompt<textarea v-model="manual.prompt" class="form-control" required maxlength="8000"></textarea></label>
            <label>Clave de API<input v-model="clave" type="password" class="form-control" required autocomplete="off"></label>
            <button class="btn btn-dark btn-sm" :disabled="ocupado || !publicados.length">Ejecutar</button>
          </form>
        </section>
        <section class="col-md-6">
          <form class="border rounded p-3 h-100 d-grid gap-2" @submit.prevent="cambiar('/programaciones', { agente_id: tarea.agente_id, prompt: tarea.prompt, [tarea.tipo]: tarea.valor }, 'Programación guardada.')">
            <h2 class="h5">Programar ejecución</h2>
            <label>Agente<select v-model.number="tarea.agente_id" class="form-select" required>
              <option :value="null" disabled>Seleccionar</option>
              <option v-for="agente in publicados" :key="agente.id" :value="agente.id">{{ agente.nombre }}</option>
            </select></label>
            <label>Prompt<textarea v-model="tarea.prompt" class="form-control" required maxlength="8000"></textarea></label>
            <label>Activación<select v-model="tarea.tipo" class="form-select">
              <option value="intervalo">Intervalo en segundos</option><option value="umbral">Umbral de saldo en centavos de USD</option>
            </select></label>
            <label>{{ tarea.tipo === "intervalo" ? "Segundos" : "Centavos de USD" }}
              <input v-model.number="tarea.valor" type="number" :min="tarea.tipo === 'intervalo' ? 1 : 0" class="form-control" required>
            </label>
            <button class="btn btn-dark btn-sm" :disabled="ocupado || !publicados.length">Programar</button>
          </form>
        </section>
      </div>

      <section class="mb-4">
        <h2 class="h5">Programaciones</h2>
        <p v-if="!panel.programaciones.length">Aún no tienes programaciones.</p>
        <ul>
          <li v-for="item in panel.programaciones" :key="item.id">
            #{{ item.id }} · Agente {{ item.agente_id }} ·
            {{ item.intervalo ? `cada ${item.intervalo} s` : `saldo superior a ${usd(item.umbral)} · ${item.armada ? 'armada' : 'en espera de rearme'}` }}
          </li>
        </ul>
      </section>

      <section class="border rounded p-3 mb-4">
        <h2 class="h5">Transferir crédito</h2>
        <form class="row g-2 align-items-end" @submit.prevent="cambiar('/transferencias', destino, 'Transferencia registrada.')">
          <label class="col-md-5">Correo de destino<input v-model="destino.email" type="email" class="form-control" required></label>
          <label class="col-md-4">Importe en centavos de USD<input v-model.number="destino.importe" type="number" min="1" class="form-control" required></label>
          <div class="col-md-3"><button class="btn btn-dark" :disabled="ocupado">Transferir</button></div>
        </form>
      </section>

      <section class="mb-4">
        <h2 class="h5">Historial de ejecuciones</h2>
        <p v-if="!historial.length">Aún no tienes ejecuciones.</p>
        <ul class="list-group">
          <li v-for="item in historial" :key="item.id" class="list-group-item">
            {{ item.agente_nombre }} · {{ usd(item.costo) }} · {{ item.fecha }}
            <span v-if="item.programacion_id"> · Programación #{{ item.programacion_id }}</span>
            <div class="text-break">{{ item.resultado }}</div>
          </li>
        </ul>
      </section>

      <section class="mb-4">
        <h2 class="h5">Movimientos</h2>
        <p v-if="!panel.movimientos.length">Aún no tienes movimientos.</p>
        <ul class="list-group">
          <li v-for="(item, indice) in panel.movimientos" :key="indice" class="list-group-item">
            {{ item.concepto }} · {{ usd(item.importe) }} · {{ item.fecha }}
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
