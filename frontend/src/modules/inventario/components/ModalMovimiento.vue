<template>
  <div v-if="show" class="modal fade show d-block" tabindex="-1" style="background: rgba(0,0,0,0.6);">
    <div class="modal-dialog modal-dialog-centered modal-lg">
      <div class="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
        <div class="modal-header bg-white border-bottom pt-4 px-4 pb-3">
          <div>
            <h4 class="modal-title fw-bold text-dark mb-0">
              {{ producto ? `📦 ${producto.nombre}` : '📜 Kardex General de Inventario' }}
            </h4>
            <small v-if="producto" class="text-muted">
              Stock actual: <strong class="text-dark">{{ producto.stock_actual }} {{ producto.unidad_medida }}</strong>
              <span v-if="producto.codigo_sku"> · SKU: {{ producto.codigo_sku }}</span>
            </small>
          </div>
          <button type="button" class="btn-close" @click="$emit('close')"></button>
        </div>

        <div class="modal-body modal-fondo-gris px-4 py-4" style="max-height: 75vh; overflow-y: auto;">
          <ul v-if="producto" class="nav nav-pills mb-3 gap-2">
            <li class="nav-item">
              <button type="button" class="nav-link fw-bold rounded-pill px-4"
                :class="tabActivo === 'movimiento' ? 'active' : 'bg-white text-dark border'"
                @click="tabActivo = 'movimiento'">
                ± Registrar Movimiento
              </button>
            </li>
            <li class="nav-item">
              <button type="button" class="nav-link fw-bold rounded-pill px-4"
                :class="tabActivo === 'historial' ? 'active' : 'bg-white text-dark border'"
                @click="tabActivo = 'historial'">
                📜 Historial ({{ movimientos.length }})
              </button>
            </li>
          </ul>

          <!-- Formulario de Movimiento -->
          <form v-if="producto && tabActivo === 'movimiento'" @submit.prevent="guardarMovimiento"
            class="bg-white p-4 rounded-3 border">
            <div class="row g-3">
              <div class="col-md-4">
                <label class="form-label fw-bold text-secondary small mb-1">Tipo de Movimiento *</label>
                <select class="form-select" v-model="form.tipo" required>
                  <option value="entrada">➕ Entrada (Compra / Reposición)</option>
                  <option value="salida">➖ Salida (Uso / Venta / Merma)</option>
                  <option value="ajuste">⚖️ Ajuste Físico (Conteo exacto)</option>
                </select>
              </div>
              <div class="col-md-4">
                <label class="form-label fw-bold text-secondary small mb-1">
                  {{ form.tipo === 'ajuste' ? 'Nuevo Stock Contado *' : 'Cantidad *' }}
                </label>
                <input type="number" :min="form.tipo === 'ajuste' ? 0 : 1" class="form-control"
                  v-model.number="form.cantidad" required />
              </div>
              <div class="col-md-4 d-flex flex-column justify-content-end">
                <div class="p-2 rounded-3 bg-light border text-center">
                  <small class="text-muted d-block">Stock Resultante</small>
                  <strong class="fs-5" :class="stockResultante < 0 ? 'text-danger' : 'text-primary'">
                    {{ stockResultante }} {{ producto.unidad_medida }}
                  </strong>
                </div>
              </div>
              <div class="col-12">
                <label class="form-label fw-bold text-secondary small mb-1">Motivo / Observación</label>
                <input type="text" class="form-control" v-model="form.motivo" maxlength="200"
                  placeholder="Ej: Compra factura #102, aplicación en consulta, conteo mensual..." />
              </div>
            </div>

            <div class="d-flex justify-content-end gap-2 mt-4">
              <button type="button" class="btn btn-outline-secondary fw-bold px-4 rounded-pill" @click="$emit('close')">
                Cerrar
              </button>
              <button type="submit" class="btn btn-primary fw-bold px-4 rounded-pill shadow-sm"
                :disabled="guardando || stockResultante < 0">
                {{ guardando ? 'Registrando...' : 'Confirmar Movimiento' }}
              </button>
            </div>
          </form>

          <!-- Tabla de Historial / Kardex -->
          <div v-if="!producto || tabActivo === 'historial'" class="bg-white rounded-3 border overflow-hidden">
            <div class="table-responsive">
              <table class="table table-hover align-middle mb-0 small">
                <thead class="table-light">
                  <tr>
                    <th class="ps-3 py-2">Fecha</th>
                    <th v-if="!producto" class="py-2">Producto</th>
                    <th class="py-2">Tipo</th>
                    <th class="py-2 text-center">Cant.</th>
                    <th class="py-2 text-center">Stock</th>
                    <th class="py-2">Usuario</th>
                    <th class="py-2 pe-3">Motivo</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="cargandoHistorial">
                    <td :colspan="producto ? 6 : 7" class="text-center py-4 text-muted">Cargando movimientos...</td>
                  </tr>
                  <tr v-else-if="movimientos.length === 0">
                    <td :colspan="producto ? 6 : 7" class="text-center py-4 text-muted">No hay movimientos registrados.</td>
                  </tr>
                  <tr v-for="m in movimientos" :key="m.id">
                    <td class="ps-3 text-muted text-nowrap">{{ m.fecha }}</td>
                    <td v-if="!producto" class="fw-bold text-dark">{{ m.producto_nombre }}</td>
                    <td>
                      <span class="badge"
                        :class="{
                          'bg-success': m.tipo === 'entrada',
                          'bg-danger': m.tipo === 'salida',
                          'bg-warning text-dark': m.tipo === 'ajuste'
                        }">
                        {{ m.tipo.toUpperCase() }}
                      </span>
                    </td>
                    <td class="text-center fw-bold">{{ m.cantidad }}</td>
                    <td class="text-center text-nowrap">
                      <span class="text-muted">{{ m.stock_anterior }}</span>
                      → <strong class="text-dark">{{ m.stock_nuevo }}</strong>
                    </td>
                    <td class="text-nowrap text-secondary">{{ m.usuario_nombre || 'Sistema' }}</td>
                    <td class="pe-3">{{ m.motivo || '-' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div v-if="!producto || tabActivo === 'historial'" class="modal-footer bg-white border-top px-4 py-3">
          <button type="button" class="btn btn-outline-secondary fw-bold px-4 rounded-pill" @click="$emit('close')">
            Cerrar
          </button>
        </div>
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
  producto: Object, // null => Kardex general de la clínica
  tabInicial: { type: String, default: 'movimiento' },
});

const emit = defineEmits(['close', 'registrado']);
const clinicaId = sessionStorage.getItem('clinica_id');

const tabActivo = ref('movimiento');
const movimientos = ref([]);
const cargandoHistorial = ref(false);
const guardando = ref(false);
const form = ref({ tipo: 'entrada', cantidad: 1, motivo: '' });

const stockResultante = computed(() => {
  if (!props.producto) return 0;
  const actual = Number(props.producto.stock_actual || 0);
  const cant = Number(form.value.cantidad || 0);
  if (form.value.tipo === 'entrada') return actual + cant;
  if (form.value.tipo === 'salida') return actual - cant;
  return cant;
});

const cargarHistorial = async () => {
  cargandoHistorial.value = true;
  try {
    const url = props.producto
      ? `/api/clinica/${clinicaId}/inventario/${props.producto.id}/movimientos`
      : `/api/clinica/${clinicaId}/inventario/movimientos`;
    const res = await authFetch(url);
    if (res.ok) movimientos.value = await res.json();
  } finally {
    cargandoHistorial.value = false;
  }
};

watch(() => props.show, (isOpen) => {
  if (!isOpen) return;
  tabActivo.value = props.producto ? (props.tabInicial || 'movimiento') : 'historial';
  form.value = {
    tipo: 'entrada',
    cantidad: 1,
    motivo: '',
  };
  cargarHistorial();
});

const guardarMovimiento = async () => {
  if (!props.producto) return;
  guardando.value = true;
  try {
    const res = await authFetch(`/api/clinica/${clinicaId}/inventario/${props.producto.id}/movimiento`, {
      method: 'POST',
      body: JSON.stringify(form.value),
    });
    const data = await res.json().catch(() => ({}));

    if (res.ok) {
      Swal.fire({
        toast: true,
        position: 'top-end',
        icon: 'success',
        title: 'Stock actualizado',
        showConfirmButton: false,
        timer: 2000,
      });
      emit('registrado');
    } else {
      Swal.fire('Error', data.error || 'No se pudo registrar el movimiento', 'error');
    }
  } finally {
    guardando.value = false;
  }
};
</script>

<style scoped>
.modal-fondo-gris { background-color: #f4f6f8; }
</style>
