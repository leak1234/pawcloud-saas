<template>
  <div class="container-fluid mt-4">
    <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center mb-4 gap-3">
      <div>
        <h1 class="text-dark fw-bold fs-3 mb-1">💰 Facturación y Caja</h1>
        <p class="text-muted small mb-0">Emisión de comprobantes por servicios y productos con descuento automático de inventario.</p>
      </div>
      <button class="btn btn-primary fw-bold shadow-sm px-4" @click="mostrarNueva = true">
        + Nueva Factura
      </button>
    </div>

    <!-- Tarjetas KPI -->
    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-success">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Ingresos Hoy</span>
              <h2 class="fw-bold text-success mb-0 mt-1 fs-3">Bs. {{ Number(resumen.total_hoy || 0).toFixed(2) }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-success bg-opacity-10 fs-3">💵</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-primary">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Ingresos del Mes</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-3">Bs. {{ Number(resumen.total_mes || 0).toFixed(2) }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-primary bg-opacity-10 fs-3">📈</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-info">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Facturas Pagadas</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-2">{{ resumen.cantidad_pagadas }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-info bg-opacity-10 fs-3">🧾</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-danger">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Anuladas</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-2">{{ resumen.cantidad_anuladas }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-danger bg-opacity-10 fs-3">🚫</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Filtros -->
    <div class="card shadow-sm border-0 mb-3 bg-white rounded-3">
      <div class="card-body py-3 px-4">
        <div class="row g-3 align-items-center">
          <div class="col-md-6">
            <input type="text" class="form-control" v-model="filtros.buscar" @input="cargarFacturas"
              placeholder="🔍 Buscar por número (FAC-00001) o nombre del cliente..." />
          </div>
          <div class="col-md-3">
            <select class="form-select" v-model="filtros.estado" @change="cargarFacturas">
              <option value="">Todos los estados</option>
              <option value="pagada">✅ Pagadas</option>
              <option value="anulada">🚫 Anuladas</option>
            </select>
          </div>
        </div>
      </div>
    </div>

    <!-- Tabla -->
    <div class="card shadow-sm border-0 rounded-3 bg-white">
      <div class="card-body p-0 table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead class="table-dark">
            <tr>
              <th class="ps-4 py-3">N° Comprobante</th>
              <th class="py-3">Fecha</th>
              <th class="py-3">Cliente</th>
              <th class="py-3">Método</th>
              <th class="py-3 text-end">Total (Bs.)</th>
              <th class="py-3 text-center">Estado</th>
              <th class="text-center py-3">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="cargando">
              <td colspan="7" class="text-center py-5 text-muted">Cargando comprobantes...</td>
            </tr>
            <tr v-else-if="facturas.length === 0">
              <td colspan="7" class="text-center py-5 text-muted">No hay facturas registradas.</td>
            </tr>
            <tr v-for="f in facturas" :key="f.id" :class="{ 'bg-light opacity-75': f.estado === 'anulada' }">
              <td class="ps-4 fw-bold text-dark">{{ f.numero_factura }}</td>
              <td class="text-muted small">{{ f.fecha_emision }}</td>
              <td class="fw-semibold">{{ f.dueno_nombre }}</td>
              <td><span class="badge bg-light text-dark border">{{ f.metodo_pago }}</span></td>
              <td class="text-end fw-bold" :class="f.estado === 'pagada' ? 'text-success' : 'text-secondary text-decoration-line-through'">
                Bs. {{ Number(f.total || 0).toFixed(2) }}
              </td>
              <td class="text-center">
                <span class="badge" :class="f.estado === 'pagada' ? 'bg-success' : 'bg-danger'">
                  {{ f.estado.toUpperCase() }}
                </span>
              </td>
              <td class="text-center text-nowrap">
                <button class="btn btn-outline-primary btn-sm fw-bold mx-1" title="Ver detalle" @click="verDetalle(f.id)">
                  👁️ Detalle
                </button>
                <button class="btn btn-outline-danger btn-sm fw-bold mx-1" title="Ver PDF" @click="abrirPdf(f.id)">
                  📄 PDF
                </button>
                <button v-if="esAdmin && f.estado === 'pagada'" class="btn btn-danger btn-sm fw-bold mx-1"
                  @click="anularFactura(f)">
                  🚫 Anular
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <ModalNuevaFactura
      :show="mostrarNueva"
      @close="mostrarNueva = false"
      @emitida="alEmitir"
    />

    <ModalDetalleFactura
      :show="mostrarDetalle"
      :facturaId="facturaSeleccionadaId"
      @close="mostrarDetalle = false"
      @ver-pdf="abrirPdf"
    />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import Swal from 'sweetalert2';
import { authFetch } from '../../../core/services/api.js';
import ModalNuevaFactura from '../components/ModalNuevaFactura.vue';
import ModalDetalleFactura from '../components/ModalDetalleFactura.vue';

const clinicaId = sessionStorage.getItem('clinica_id');
const esAdmin = sessionStorage.getItem('rol') === 'admin';

const facturas = ref([]);
const cargando = ref(false);
const filtros = ref({ buscar: '', estado: '' });
const resumen = ref({ total_hoy: 0, total_mes: 0, cantidad_pagadas: 0, cantidad_anuladas: 0 });

const mostrarNueva = ref(false);
const mostrarDetalle = ref(false);
const facturaSeleccionadaId = ref(null);

const cargarFacturas = async () => {
  if (!clinicaId) return;
  cargando.value = true;
  try {
    const params = new URLSearchParams();
    if (filtros.value.buscar) params.append('buscar', filtros.value.buscar);
    if (filtros.value.estado) params.append('estado', filtros.value.estado);

    const res = await authFetch(`/api/clinica/${clinicaId}/facturacion?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      facturas.value = data.facturas || [];
      resumen.value = data.resumen || resumen.value;
    }
  } finally {
    cargando.value = false;
  }
};

const alEmitir = () => {
  mostrarNueva.value = false;
  cargarFacturas();
};

const verDetalle = (id) => {
  facturaSeleccionadaId.value = id;
  mostrarDetalle.value = true;
};

const abrirPdf = async (id) => {
  const res = await authFetch(`/api/clinica/${clinicaId}/facturacion/${id}/pdf`);
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    Swal.fire('Error', data.error || 'No se pudo generar el PDF', 'error');
    return;
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  window.open(url, '_blank');
};

const anularFactura = async (f) => {
  const result = await Swal.fire({
    title: `¿Anular ${f.numero_factura}?`,
    text: 'Si la factura incluye productos de inventario, el stock será devuelto automáticamente.',
    icon: 'warning',
    showCancelButton: true,
    confirmButtonColor: '#dc3545',
    confirmButtonText: 'Sí, anular',
    reverseButtons: true,
  });
  if (!result.isConfirmed) return;

  const res = await authFetch(`/api/clinica/${clinicaId}/facturacion/${f.id}/anular`, {
    method: 'PATCH',
  });
  const data = await res.json().catch(() => ({}));
  if (res.ok) {
    Swal.fire({ toast: true, position: 'top-end', icon: 'success', title: data.mensaje || 'Anulada', showConfirmButton: false, timer: 2000 });
    cargarFacturas();
  } else {
    Swal.fire('Error', data.error || 'No se pudo anular la factura', 'error');
  }
};

onMounted(() => {
  if (clinicaId) cargarFacturas();
});
</script>
