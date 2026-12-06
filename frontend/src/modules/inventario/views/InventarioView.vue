<template>
  <div class="container-fluid mt-4">
    <div class="d-flex flex-column flex-md-row justify-content-between align-items-md-center mb-4 gap-3">
      <div>
        <h1 class="text-dark fw-bold fs-3 mb-1">📦 Inventario y Farmacia</h1>
        <p class="text-muted small mb-0">Control de medicamentos, vacunas, insumos clínicos y trazabilidad de stock.</p>
      </div>
      <div class="d-flex gap-2 flex-wrap">
        <button class="btn btn-outline-dark fw-bold shadow-sm px-3" @click="abrirKardexGeneral">
          📜 Kardex General
        </button>
        <button v-if="esAdmin" class="btn btn-primary fw-bold shadow-sm px-4" @click="abrirModalCrear">
          + Nuevo Producto
        </button>
      </div>
    </div>

    <!-- Tarjetas KPI -->
    <div class="row g-3 mb-4">
      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-primary">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Productos Activos</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-2">{{ resumen.total_productos }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-primary bg-opacity-10 fs-3">📦</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-warning"
          style="cursor: pointer;" @click="toggleFiltroAlerta('stock_bajo')">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Stock Bajo / Agotado</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-2">{{ resumen.stock_bajo }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-warning bg-opacity-10 fs-3">⚠️</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-danger"
          style="cursor: pointer;" @click="toggleFiltroAlerta('por_vencer')">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Por Vencer / Vencidos</span>
              <h2 class="fw-bold text-dark mb-0 mt-1 fs-2">{{ resumen.por_vencer }}</h2>
            </div>
            <div class="p-3 rounded-4 bg-danger bg-opacity-10 fs-3">⏳</div>
          </div>
        </div>
      </div>

      <div class="col-sm-6 col-xl-3">
        <div class="card border-0 rounded-4 shadow-sm h-100 p-3 bg-white border-start border-4 border-success">
          <div class="d-flex justify-content-between align-items-center">
            <div>
              <span class="text-muted small fw-bold text-uppercase">Valor Inventario (Venta)</span>
              <h2 class="fw-bold text-success mb-0 mt-1 fs-3">Bs. {{ Number(resumen.valor_venta || 0).toFixed(2) }}</h2>
              <small v-if="esAdmin" class="text-muted">Costo: Bs. {{ Number(resumen.valor_costo || 0).toFixed(2) }}</small>
            </div>
            <div class="p-3 rounded-4 bg-success bg-opacity-10 fs-3">💰</div>
          </div>
        </div>
      </div>
    </div>

    <!-- Filtros -->
    <div class="card shadow-sm border-0 mb-3 bg-white rounded-3">
      <div class="card-body py-3 px-4">
        <div class="row g-3 align-items-center">
          <div class="col-md-4">
            <input type="text" class="form-control" v-model="filtros.buscar" @input="cargarInventario"
              placeholder="🔍 Buscar por nombre, SKU, lote o proveedor..." />
          </div>
          <div class="col-md-3">
            <select class="form-select" v-model="filtros.categoria" @change="cargarInventario">
              <option value="">Todas las categorías</option>
              <option v-for="cat in categorias" :key="cat" :value="cat">{{ cat }}</option>
            </select>
          </div>
          <div class="col-md-2">
            <select class="form-select" v-model="filtros.alerta" @change="cargarInventario">
              <option value="">Todas las alertas</option>
              <option value="stock_bajo">Stock bajo / Agotado</option>
              <option value="por_vencer">Por vencer / Vencido</option>
            </select>
          </div>
          <div class="col-md-3 d-flex justify-content-md-end">
            <div v-if="esAdmin" class="form-check form-switch mb-0">
              <input class="form-check-input" type="checkbox" role="switch" id="switchInvInactivos"
                v-model="viendoInactivos" @change="cargarInventario">
              <label class="form-check-label fw-bold text-secondary ms-2" for="switchInvInactivos" style="cursor: pointer;">
                {{ viendoInactivos ? '🔴 Papelera' : '🟢 Activos' }}
              </label>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Tabla de Productos -->
    <div class="card shadow-sm border-0 rounded-3 bg-white">
      <div class="card-body p-0 table-responsive">
        <table class="table table-hover align-middle mb-0">
          <thead class="table-dark">
            <tr>
              <th class="ps-4 py-3">Producto / SKU</th>
              <th class="py-3">Categoría</th>
              <th class="py-3 text-center">Stock</th>
              <th class="py-3">Vencimiento / Lote</th>
              <th class="py-3">Precio (Bs.)</th>
              <th class="text-center py-3">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="cargando">
              <td colspan="6" class="text-center py-5 text-muted">Cargando inventario...</td>
            </tr>
            <tr v-else-if="productos.length === 0">
              <td colspan="6" class="text-center py-5 text-muted">
                {{ viendoInactivos ? 'No hay productos en la papelera.' : 'No hay productos que coincidan con el filtro.' }}
              </td>
            </tr>
            <tr v-for="prod in productos" :key="prod.id" :class="{ 'bg-light opacity-75': viendoInactivos }">
              <td class="ps-4">
                <div class="fw-bold" :class="viendoInactivos ? 'text-secondary text-decoration-line-through' : 'text-dark'">
                  {{ prod.nombre }}
                </div>
                <small class="text-muted">
                  <span v-if="prod.codigo_sku">SKU: {{ prod.codigo_sku }}</span>
                  <span v-if="prod.codigo_sku && prod.proveedor"> · </span>
                  <span v-if="prod.proveedor">Prov: {{ prod.proveedor }}</span>
                </small>
              </td>
              <td>
                <span class="badge bg-secondary bg-opacity-10 text-dark border">{{ prod.categoria }}</span>
                <div class="mt-1">
                  <span v-if="prod.vendible" class="badge bg-info bg-opacity-10 text-primary border border-info-subtle">🛒 Vendible</span>
                  <span v-else class="badge bg-light text-secondary border">🩺 Uso interno</span>
                </div>
              </td>
              <td class="text-center">
                <div class="fw-bold fs-6">{{ prod.stock_actual }} <small class="text-muted">{{ prod.unidad_medida }}</small></div>
                <span v-if="prod.estado_stock === 'agotado'" class="badge bg-danger">Agotado</span>
                <span v-else-if="prod.estado_stock === 'bajo'" class="badge bg-warning text-dark">
                  Stock bajo (mín. {{ prod.stock_minimo }})
                </span>
                <span v-else class="badge bg-success bg-opacity-10 text-success">Óptimo</span>
              </td>
              <td>
                <div v-if="prod.fecha_vencimiento">
                  <span class="fw-semibold">{{ prod.fecha_vencimiento }}</span>
                  <div>
                    <span v-if="prod.estado_vencimiento === 'vencido'" class="badge bg-danger">Vencido</span>
                    <span v-else-if="prod.estado_vencimiento === 'por_vencer'" class="badge bg-warning text-dark">Por vencer</span>
                  </div>
                </div>
                <span v-else class="text-muted small">Sin fecha</span>
                <div v-if="prod.lote" class="text-muted small">Lote: {{ prod.lote }}</div>
              </td>
              <td>
                <div class="text-success fw-bold">Venta: Bs. {{ Number(prod.precio_venta || 0).toFixed(2) }}</div>
                <small v-if="esAdmin" class="text-muted">Costo: Bs. {{ Number(prod.precio_costo || 0).toFixed(2) }}</small>
              </td>
              <td class="text-center text-nowrap">
                <template v-if="!viendoInactivos">
                  <button class="btn btn-primary btn-sm fw-bold shadow-sm mx-1" @click="abrirMovimiento(prod, 'movimiento')">
                    ± Stock
                  </button>
                  <button class="btn btn-outline-dark btn-sm fw-bold shadow-sm mx-1" title="Ver Kardex"
                    @click="abrirMovimiento(prod, 'historial')">
                    📜
                  </button>
                  <button v-if="esAdmin" class="btn btn-warning btn-sm fw-bold shadow-sm mx-1 text-dark" title="Editar"
                    @click="prepararEdicion(prod)">
                    ✏️
                  </button>
                  <button v-if="esAdmin" class="btn btn-danger btn-sm text-white fw-bold shadow-sm mx-1" title="Eliminar"
                    @click="eliminarProducto(prod)">
                    🗑️
                  </button>
                </template>
                <template v-else>
                  <button v-if="esAdmin" class="btn btn-success btn-sm fw-bold shadow-sm" @click="restaurarProducto(prod)">
                    ♻️ Restaurar
                  </button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <ModalProducto
      :show="mostrarModalProducto"
      :modoEdicion="modoEdicion"
      :productoData="productoSeleccionado"
      @close="mostrarModalProducto = false"
      @guardado="alGuardarProducto"
    />

    <ModalMovimiento
      :show="mostrarModalMovimiento"
      :producto="productoMovimiento"
      :tabInicial="tabMovimiento"
      @close="mostrarModalMovimiento = false"
      @registrado="alRegistrarMovimiento"
    />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue';
import Swal from 'sweetalert2';
import { authFetch } from '../../../core/services/api.js';
import ModalProducto from '../components/ModalProducto.vue';
import ModalMovimiento from '../components/ModalMovimiento.vue';

const clinicaId = sessionStorage.getItem('clinica_id');
const esAdmin = sessionStorage.getItem('rol') === 'admin';
const productos = ref([]);
const cargando = ref(false);
const viendoInactivos = ref(false);

const categorias = ['Medicamento', 'Vacuna', 'Insumo Clínico', 'Alimento', 'Accesorio', 'Otro'];
const filtros = ref({ buscar: '', categoria: '', alerta: '' });
const resumen = ref({
  total_productos: 0,
  stock_bajo: 0,
  agotados: 0,
  por_vencer: 0,
  valor_costo: 0,
  valor_venta: 0,
});

const mostrarModalProducto = ref(false);
const modoEdicion = ref(false);
const productoSeleccionado = ref(null);

const mostrarModalMovimiento = ref(false);
const productoMovimiento = ref(null);
const tabMovimiento = ref('movimiento');

const cargarInventario = async () => {
  if (!clinicaId) return;
  cargando.value = true;
  try {
    const params = new URLSearchParams({
      estado: viendoInactivos.value ? 'inactivos' : 'activos',
    });
    if (filtros.value.buscar) params.append('buscar', filtros.value.buscar);
    if (filtros.value.categoria) params.append('categoria', filtros.value.categoria);
    if (filtros.value.alerta) params.append('alerta', filtros.value.alerta);

    const res = await authFetch(`/api/clinica/${clinicaId}/inventario?${params.toString()}`);
    if (res.ok) {
      const data = await res.json();
      productos.value = data.productos || [];
      resumen.value = data.resumen || resumen.value;
    }
  } finally {
    cargando.value = false;
  }
};

const toggleFiltroAlerta = (tipo) => {
  filtros.value.alerta = filtros.value.alerta === tipo ? '' : tipo;
  cargarInventario();
};

const abrirModalCrear = () => {
  modoEdicion.value = false;
  productoSeleccionado.value = null;
  mostrarModalProducto.value = true;
};

const prepararEdicion = (prod) => {
  modoEdicion.value = true;
  productoSeleccionado.value = prod;
  mostrarModalProducto.value = true;
};

const alGuardarProducto = () => {
  mostrarModalProducto.value = false;
  cargarInventario();
};

const abrirMovimiento = (prod, tab = 'movimiento') => {
  productoMovimiento.value = prod;
  tabMovimiento.value = tab;
  mostrarModalMovimiento.value = true;
};

const abrirKardexGeneral = () => {
  productoMovimiento.value = null;
  tabMovimiento.value = 'historial';
  mostrarModalMovimiento.value = true;
};

const alRegistrarMovimiento = () => {
  mostrarModalMovimiento.value = false;
  cargarInventario();
};

const eliminarProducto = async (prod) => {
  const result = await Swal.fire({
    title: '¿Eliminar Producto?',
    html: `¿Enviar <b>${prod.nombre}</b> a la papelera?`,
    icon: 'warning',
    showCancelButton: true,
    confirmButtonColor: '#dc3545',
    confirmButtonText: 'Eliminar',
    reverseButtons: true,
  });
  if (result.isConfirmed) {
    const res = await authFetch(`/api/clinica/${clinicaId}/inventario/${prod.id}`, { method: 'DELETE' });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      Swal.fire('Error', data.error || 'No se pudo eliminar el producto', 'error');
    }
    cargarInventario();
  }
};

const restaurarProducto = async (prod) => {
  const result = await Swal.fire({
    title: '¿Restaurar Producto?',
    html: `¿Reactivar <b>${prod.nombre}</b> en el inventario?`,
    icon: 'question',
    showCancelButton: true,
    confirmButtonColor: '#198754',
    confirmButtonText: 'Restaurar',
    reverseButtons: true,
  });
  if (result.isConfirmed) {
    const res = await authFetch(`/api/clinica/${clinicaId}/inventario/${prod.id}/restaurar`, { method: 'PATCH' });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      Swal.fire('Error', data.error || 'No se pudo restaurar el producto', 'error');
    }
    cargarInventario();
  }
};

onMounted(() => {
  if (clinicaId) cargarInventario();
});
</script>
