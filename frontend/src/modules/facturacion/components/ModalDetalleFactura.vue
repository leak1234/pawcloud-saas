<template>
  <div v-if="show" class="modal fade show d-block" tabindex="-1" style="background: rgba(0,0,0,0.6);">
    <div class="modal-dialog modal-dialog-centered modal-lg">
      <div class="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
        <div class="modal-header bg-white border-bottom pt-4 px-4 pb-3">
          <div>
            <h4 class="modal-title fw-bold text-dark mb-0">
              🧾 Comprobante {{ factura?.numero_factura || '' }}
            </h4>
            <small v-if="factura" class="text-muted">
              Emitida el {{ factura.fecha_emision }} por {{ factura.usuario_nombre }}
            </small>
          </div>
          <button type="button" class="btn-close" @click="$emit('close')"></button>
        </div>

        <div class="modal-body modal-fondo-gris px-4 py-4">
          <div v-if="cargando" class="text-center py-5 text-muted">Cargando detalle...</div>
          <template v-else-if="factura">
            <div class="bg-white p-3 rounded-3 border mb-3 d-flex flex-wrap justify-content-between gap-2">
              <div>
                <div class="small text-muted">Cliente</div>
                <div class="fw-bold text-dark">{{ factura.dueno_nombre }}</div>
              </div>
              <div>
                <div class="small text-muted">Método de Pago</div>
                <div class="fw-bold text-dark">{{ factura.metodo_pago }}</div>
              </div>
              <div>
                <div class="small text-muted">Estado</div>
                <span class="badge" :class="factura.estado === 'pagada' ? 'bg-success' : 'bg-danger'">
                  {{ factura.estado.toUpperCase() }}
                </span>
              </div>
            </div>

            <div class="bg-white rounded-3 border overflow-hidden">
              <table class="table table-hover align-middle mb-0 small">
                <thead class="table-light">
                  <tr>
                    <th class="ps-3 py-2">Descripción</th>
                    <th class="py-2 text-center">Tipo</th>
                    <th class="py-2 text-center">Cant.</th>
                    <th class="py-2 text-end">P. Unit.</th>
                    <th class="py-2 pe-3 text-end">Subtotal</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="d in factura.detalles || []" :key="d.id">
                    <td class="ps-3 fw-bold text-dark">{{ d.descripcion }}</td>
                    <td class="text-center text-capitalize">{{ d.tipo_item }}</td>
                    <td class="text-center">{{ d.cantidad }}</td>
                    <td class="text-end">Bs. {{ Number(d.precio_unitario || 0).toFixed(2) }}</td>
                    <td class="pe-3 text-end fw-bold">Bs. {{ Number(d.subtotal || 0).toFixed(2) }}</td>
                  </tr>
                </tbody>
              </table>
              <div class="p-3 bg-light border-top text-end">
                <div class="small text-muted">Subtotal: Bs. {{ Number(factura.subtotal || 0).toFixed(2) }}</div>
                <div class="small text-muted">Descuento: Bs. {{ Number(factura.descuento || 0).toFixed(2) }}</div>
                <div class="fs-5 fw-bold text-success mt-1">Total: Bs. {{ Number(factura.total || 0).toFixed(2) }}</div>
              </div>
            </div>
          </template>
        </div>

        <div class="modal-footer bg-white border-top px-4 py-3">
          <button v-if="factura" type="button" class="btn btn-danger fw-bold px-4 rounded-pill"
            @click="$emit('ver-pdf', factura.id)">
            📄 Ver PDF
          </button>
          <button type="button" class="btn btn-outline-secondary fw-bold px-4 rounded-pill" @click="$emit('close')">
            Cerrar
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import { authFetch } from '../../../core/services/api.js';

const props = defineProps({
  show: Boolean,
  facturaId: Number,
});

defineEmits(['close', 'ver-pdf']);
const clinicaId = sessionStorage.getItem('clinica_id');
const factura = ref(null);
const cargando = ref(false);

const cargarDetalle = async () => {
  if (!props.facturaId || !clinicaId) return;
  cargando.value = true;
  try {
    const res = await authFetch(`/api/clinica/${clinicaId}/facturacion/${props.facturaId}`);
    if (res.ok) factura.value = await res.json();
  } finally {
    cargando.value = false;
  }
};

watch(() => props.show, (isOpen) => {
  if (isOpen) cargarDetalle();
});
</script>

<style scoped>
.modal-fondo-gris { background-color: #f4f6f8; }
</style>
