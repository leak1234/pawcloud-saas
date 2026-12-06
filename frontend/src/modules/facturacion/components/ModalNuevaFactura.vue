<template>
  <div v-if="show" class="modal fade show d-block" tabindex="-1" style="background: rgba(0,0,0,0.6);">
    <div class="modal-dialog modal-dialog-centered modal-xl">
      <div class="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
        <div class="modal-header bg-white border-bottom pt-4 px-4 pb-3">
          <h4 class="modal-title fw-bold text-dark">🧾 Nueva Factura / Venta</h4>
          <button type="button" class="btn-close" @click="$emit('close')"></button>
        </div>

        <form @submit.prevent="emitirFactura">
          <div class="modal-body modal-fondo-gris px-4 py-4" style="max-height: 75vh; overflow-y: auto;">
            <div class="bg-white p-4 rounded-3 border mb-3">
              <div v-if="consultasPendientes.length > 0" class="mb-3 p-3 rounded-3 bg-info bg-opacity-10 border border-info-subtle">
                <label class="form-label fw-bold text-primary small mb-1">🩺 Cargar desde Consulta Pendiente de Cobro (Opcional)</label>
                <select class="form-select form-select-sm" v-model="consultaSeleccionadaId" @change="aplicarConsultaPendiente">
                  <option :value="null">-- Seleccionar consulta completada sin cobrar --</option>
                  <option v-for="c in consultasPendientes" :key="c.id" :value="c.id">
                    {{ c.fecha_consulta }} · {{ c.dueno_nombre }} ({{ c.mascota_nombre }}) — {{ c.servicio_nombre || c.motivo }}
                  </option>
                </select>
              </div>
              <h6 class="fw-bold text-primary mb-3">👤 Datos del Comprobante</h6>
              <div class="row g-3">
                <div class="col-md-5">
                  <label class="form-label fw-bold text-secondary small mb-1">Cliente</label>
                  <select class="form-select" v-model="form.dueno_id">
                    <option :value="null">Cliente Mostrador (Venta directa)</option>
                    <option v-for="d in duenos" :key="d.id" :value="d.id">
                      {{ d.nombre_completo }} ({{ d.telefono }})
                    </option>
                  </select>
                </div>
                <div class="col-md-3">
                  <label class="form-label fw-bold text-secondary small mb-1">Método de Pago *</label>
                  <select class="form-select" v-model="form.metodo_pago" required>
                    <option value="Efectivo">💵 Efectivo</option>
                    <option value="QR / Transferencia">📱 QR / Transferencia</option>
                    <option value="Tarjeta">💳 Tarjeta</option>
                    <option value="Mixto">🔄 Mixto</option>
                  </select>
                </div>
                <div class="col-md-4">
                  <label class="form-label fw-bold text-secondary small mb-1">Notas / Referencia</label>
                  <input type="text" class="form-control" v-model="form.notas" maxlength="255" placeholder="Opcional" />
                </div>
              </div>
            </div>

            <div class="bg-white p-4 rounded-3 border mb-3">
              <h6 class="fw-bold text-success mb-3">➕ Agregar Servicio o Producto</h6>
              <div class="row g-2 align-items-end">
                <div class="col-md-2">
                  <label class="form-label fw-bold text-secondary small mb-1">Tipo</label>
                  <select class="form-select" v-model="nuevoItem.tipo_item" @change="limpiarSeleccionItem">
                    <option value="servicio">🏷️ Servicio</option>
                    <option value="producto">📦 Producto</option>
                    <option value="manual">✍️ Manual</option>
                  </select>
                </div>

                <div v-if="nuevoItem.tipo_item === 'servicio'" class="col-md-5">
                  <label class="form-label fw-bold text-secondary small mb-1">Servicio del Tarifario</label>
                  <select class="form-select" v-model="nuevoItem.servicio_id">
                    <option :value="null">Seleccione un servicio...</option>
                    <option v-for="s in servicios" :key="s.id" :value="s.id">
                      {{ s.nombre }} — Bs. {{ Number(s.precio_base || 0).toFixed(2) }}
                    </option>
                  </select>
                </div>

                <div v-else-if="nuevoItem.tipo_item === 'producto'" class="col-md-5">
                  <label class="form-label fw-bold text-secondary small mb-1">Producto en Stock</label>
                  <select class="form-select" v-model="nuevoItem.producto_id">
                    <option :value="null">Seleccione un producto...</option>
                    <option v-for="p in productosDisponibles" :key="p.id" :value="p.id">
                      {{ p.nombre }} (Disp: {{ p.stock_actual }} {{ p.unidad_medida }}) — Bs. {{ Number(p.precio_venta || 0).toFixed(2) }}
                    </option>
                  </select>
                </div>

                <template v-else>
                  <div class="col-md-3">
                    <label class="form-label fw-bold text-secondary small mb-1">Descripción</label>
                    <input type="text" class="form-control" v-model="nuevoItem.descripcion" maxlength="200" placeholder="Concepto" />
                  </div>
                  <div class="col-md-2">
                    <label class="form-label fw-bold text-secondary small mb-1">Precio (Bs.)</label>
                    <input type="number" step="0.01" min="0" class="form-control" v-model.number="nuevoItem.precio_unitario" />
                  </div>
                </template>

                <div class="col-md-2">
                  <label class="form-label fw-bold text-secondary small mb-1">Cantidad</label>
                  <input type="number" min="1" class="form-control" v-model.number="nuevoItem.cantidad" />
                </div>

                <div class="col-md-3">
                  <button type="button" class="btn btn-outline-primary w-100 fw-bold" @click="agregarItem">
                    + Añadir a Factura
                  </button>
                </div>
              </div>
            </div>

            <div class="bg-white rounded-3 border overflow-hidden">
              <div class="table-responsive">
                <table class="table table-hover align-middle mb-0">
                  <thead class="table-light">
                    <tr>
                      <th class="ps-3 py-2">Descripción</th>
                      <th class="py-2 text-center">Tipo</th>
                      <th class="py-2 text-center">Cant.</th>
                      <th class="py-2 text-end">P. Unit.</th>
                      <th class="py-2 text-end">Subtotal</th>
                      <th class="py-2 text-center">Quitar</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-if="form.items.length === 0">
                      <td colspan="6" class="text-center py-4 text-muted">Aún no has agregado ítems a la factura.</td>
                    </tr>
                    <tr v-for="(item, idx) in form.items" :key="idx">
                      <td class="ps-3 fw-bold text-dark">{{ item.descripcion }}</td>
                      <td class="text-center">
                        <span class="badge bg-secondary bg-opacity-10 text-dark border text-capitalize">{{ item.tipo_item }}</span>
                      </td>
                      <td class="text-center fw-bold">{{ item.cantidad }}</td>
                      <td class="text-end">Bs. {{ Number(item.precio_unitario).toFixed(2) }}</td>
                      <td class="text-end fw-bold text-success">Bs. {{ (item.cantidad * item.precio_unitario).toFixed(2) }}</td>
                      <td class="text-center">
                        <button type="button" class="btn btn-sm btn-outline-danger" @click="quitarItem(idx)">✖</button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div class="p-3 bg-light border-top d-flex flex-column flex-md-row justify-content-between align-items-md-center gap-3">
                <div class="d-flex align-items-center gap-2">
                  <label class="fw-bold text-secondary small mb-0">Descuento (Bs.):</label>
                  <input type="number" step="0.01" min="0" :max="subtotalCalculado" class="form-control form-control-sm"
                    style="width: 120px;" v-model.number="form.descuento" />
                </div>
                <div class="text-md-end">
                  <div class="small text-muted">Subtotal: Bs. {{ subtotalCalculado.toFixed(2) }}</div>
                  <div class="fs-4 fw-bold text-success">Total: Bs. {{ totalCalculado.toFixed(2) }}</div>
                </div>
              </div>
            </div>
          </div>

          <div class="modal-footer bg-white border-top px-4 py-3">
            <button type="button" class="btn btn-outline-secondary fw-bold px-4 rounded-pill" @click="$emit('close')">
              Cancelar
            </button>
            <button type="submit" class="btn btn-success fw-bold px-4 shadow-sm rounded-pill"
              :disabled="guardando || form.items.length === 0">
              {{ guardando ? 'Emitiendo...' : 'Emitir Factura' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue';
import Swal from 'sweetalert2';
import { authFetch } from '../../../core/services/api.js';

const props = defineProps({
  show: Boolean,
});

const emit = defineEmits(['close', 'emitida']);
const clinicaId = sessionStorage.getItem('clinica_id');

const duenos = ref([]);
const servicios = ref([]);
const productos = ref([]);
const consultasPendientes = ref([]);
const consultaSeleccionadaId = ref(null);
const guardando = ref(false);

const form = ref({ dueno_id: null, consulta_id: null, metodo_pago: 'Efectivo', notas: '', descuento: 0, items: [] });
const nuevoItem = ref({
  tipo_item: 'servicio',
  servicio_id: null,
  producto_id: null,
  descripcion: '',
  precio_unitario: 0,
  cantidad: 1,
});

const productosDisponibles = computed(() => productos.value.filter((p) => p.stock_actual > 0));

const subtotalCalculado = computed(() =>
  form.value.items.reduce((acc, item) => acc + item.cantidad * item.precio_unitario, 0)
);

const totalCalculado = computed(() =>
  Math.max(0, subtotalCalculado.value - Number(form.value.descuento || 0))
);

const limpiarSeleccionItem = () => {
  nuevoItem.value.servicio_id = null;
  nuevoItem.value.producto_id = null;
  nuevoItem.value.descripcion = '';
  nuevoItem.value.precio_unitario = 0;
  nuevoItem.value.cantidad = 1;
};

const cargarCatalogos = async () => {
  if (!clinicaId) return;
  const [resDuenos, resServicios, resInv, resPend] = await Promise.all([
    authFetch(`/api/clinica/${clinicaId}/duenos`),
    authFetch(`/api/clinica/${clinicaId}/servicios`),
    authFetch(`/api/clinica/${clinicaId}/inventario?vendible=true`),
    authFetch(`/api/clinica/${clinicaId}/facturacion/consultas-pendientes`),
  ]);
  if (resDuenos.ok) duenos.value = await resDuenos.json();
  if (resServicios.ok) servicios.value = await resServicios.json();
  if (resInv.ok) {
    const inv = await resInv.json();
    productos.value = inv.productos || [];
  }
  if (resPend.ok) consultasPendientes.value = await resPend.json();
};

const aplicarConsultaPendiente = () => {
  const c = consultasPendientes.value.find((item) => item.id === consultaSeleccionadaId.value);
  if (!c) {
    form.value.consulta_id = null;
    return;
  }
  form.value.dueno_id = c.dueno_id;
  form.value.consulta_id = c.id;
  if (c.servicio_id) {
    const yaEsta = form.value.items.some((i) => i.tipo_item === 'servicio' && i.servicio_id === c.servicio_id);
    if (!yaEsta) {
      form.value.items.push({
        tipo_item: 'servicio',
        servicio_id: c.servicio_id,
        descripcion: c.servicio_nombre || c.motivo,
        precio_unitario: Number(c.precio_base || 0),
        cantidad: 1,
      });
    }
  }
};

watch(() => props.show, (isOpen) => {
  if (!isOpen) return;
  consultaSeleccionadaId.value = null;
  form.value = { dueno_id: null, consulta_id: null, metodo_pago: 'Efectivo', notas: '', descuento: 0, items: [] };
  nuevoItem.value = {
    tipo_item: 'servicio',
    servicio_id: null,
    producto_id: null,
    descripcion: '',
    precio_unitario: 0,
    cantidad: 1,
  };
  cargarCatalogos();
});

const agregarItem = () => {
  const cant = Number(nuevoItem.value.cantidad || 0);
  if (cant <= 0) {
    Swal.fire('Atención', 'La cantidad debe ser mayor a 0', 'warning');
    return;
  }

  if (nuevoItem.value.tipo_item === 'servicio') {
    const srv = servicios.value.find((s) => s.id === nuevoItem.value.servicio_id);
    if (!srv) {
      Swal.fire('Atención', 'Selecciona un servicio del tarifario', 'warning');
      return;
    }
    form.value.items.push({
      tipo_item: 'servicio',
      servicio_id: srv.id,
      descripcion: srv.nombre,
      precio_unitario: Number(srv.precio_base || 0),
      cantidad: cant,
    });
  } else if (nuevoItem.value.tipo_item === 'producto') {
    const prod = productos.value.find((p) => p.id === nuevoItem.value.producto_id);
    if (!prod) {
      Swal.fire('Atención', 'Selecciona un producto del inventario', 'warning');
      return;
    }
    const yaEnCarrito = form.value.items
      .filter((i) => i.tipo_item === 'producto' && i.producto_id === prod.id)
      .reduce((acc, i) => acc + i.cantidad, 0);
    if (yaEnCarrito + cant > prod.stock_actual) {
      Swal.fire('Stock insuficiente', `Disponible de ${prod.nombre}: ${prod.stock_actual}`, 'warning');
      return;
    }
    form.value.items.push({
      tipo_item: 'producto',
      producto_id: prod.id,
      descripcion: prod.nombre,
      precio_unitario: Number(prod.precio_venta || 0),
      cantidad: cant,
    });
  } else {
    const desc = (nuevoItem.value.descripcion || '').trim();
    const precio = Number(nuevoItem.value.precio_unitario || 0);
    if (!desc || precio < 0) {
      Swal.fire('Atención', 'Ingresa descripción y precio válido', 'warning');
      return;
    }
    form.value.items.push({
      tipo_item: 'manual',
      descripcion: desc,
      precio_unitario: precio,
      cantidad: cant,
    });
  }

  limpiarSeleccionItem();
};

const quitarItem = (idx) => {
  form.value.items.splice(idx, 1);
};

const emitirFactura = async () => {
  if (form.value.items.length === 0) return;
  guardando.value = true;
  try {
    const res = await authFetch(`/api/clinica/${clinicaId}/facturacion`, {
      method: 'POST',
      body: JSON.stringify(form.value),
    });
    const data = await res.json().catch(() => ({}));
    if (res.ok) {
      Swal.fire({
        toast: true,
        position: 'top-end',
        icon: 'success',
        title: data.mensaje || 'Factura emitida',
        showConfirmButton: false,
        timer: 2200,
      });
      emit('emitida');
    } else {
      Swal.fire('Error', data.error || 'No se pudo emitir la factura', 'error');
    }
  } finally {
    guardando.value = false;
  }
};
</script>

<style scoped>
.modal-fondo-gris { background-color: #f4f6f8; }
</style>
