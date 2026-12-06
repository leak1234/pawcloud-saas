<template>
  <div v-if="show" class="modal fade show d-block" tabindex="-1" style="background: rgba(0,0,0,0.6);">
    <div class="modal-dialog modal-dialog-centered modal-lg">
      <div class="modal-content shadow-lg border-0 rounded-4 overflow-hidden">
        <div class="modal-header bg-white border-bottom-0 pt-4 px-4 pb-2">
          <h4 class="modal-title fw-bold text-dark">
            {{ modoEdicion ? '✏️ Editar Producto' : '➕ Registrar Nuevo Producto' }}
          </h4>
          <button type="button" class="btn-close" @click="$emit('close')"></button>
        </div>

        <form @submit.prevent="guardar">
          <div class="modal-body modal-fondo-gris px-4 py-4">
            <div class="bg-white p-4 rounded-3 border mb-3">
              <h6 class="fw-bold text-primary mb-3">📦 Información General</h6>
              <div class="row g-3">
                <div class="col-md-8">
                  <label class="form-label fw-bold text-secondary small mb-1">Nombre del Producto *</label>
                  <input type="text" class="form-control" v-model="form.nombre" required maxlength="150"
                    placeholder="Ej: Amoxicilina 250mg / Vacuna Séxtuple" />
                </div>
                <div class="col-md-4">
                  <label class="form-label fw-bold text-secondary small mb-1">Código SKU</label>
                  <input type="text" class="form-control" v-model="form.codigo_sku" maxlength="50"
                    placeholder="Ej: MED-001 (Opcional)" />
                </div>
                <div class="col-md-4">
                  <label class="form-label fw-bold text-secondary small mb-1">Categoría *</label>
                  <select class="form-select" v-model="form.categoria" required>
                    <option v-for="cat in categorias" :key="cat" :value="cat">{{ cat }}</option>
                  </select>
                </div>
                <div class="col-md-4">
                  <label class="form-label fw-bold text-secondary small mb-1">Unidad de Medida *</label>
                  <select class="form-select" v-model="form.unidad_medida" required>
                    <option v-for="u in unidades" :key="u" :value="u">{{ u }}</option>
                  </select>
                </div>
                <div class="col-md-4">
                  <label class="form-label fw-bold text-secondary small mb-1">Proveedor</label>
                  <input type="text" class="form-control" v-model="form.proveedor" maxlength="120"
                    placeholder="Opcional" />
                </div>
              </div>
            </div>

            <div class="bg-white p-4 rounded-3 border">
              <h6 class="fw-bold text-success mb-3">💊 Stock, Precios y Vencimiento</h6>
              <div class="row g-3">
                <div class="col-md-3">
                  <label class="form-label fw-bold text-secondary small mb-1">
                    {{ modoEdicion ? 'Stock Actual' : 'Stock Inicial *' }}
                  </label>
                  <input type="number" min="0" class="form-control" v-model.number="form.stock_actual"
                    :disabled="modoEdicion" :required="!modoEdicion" />
                  <small v-if="modoEdicion" class="text-muted" style="font-size: 0.72rem;">
                    Usa "± Stock" para modificar existencias.
                  </small>
                </div>
                <div class="col-md-3">
                  <label class="form-label fw-bold text-secondary small mb-1">Stock Mínimo *</label>
                  <input type="number" min="0" class="form-control" v-model.number="form.stock_minimo" required />
                </div>
                <div class="col-md-3">
                  <label class="form-label fw-bold text-secondary small mb-1">Precio Costo (Bs.) *</label>
                  <input type="number" step="0.01" min="0" class="form-control" v-model="form.precio_costo" required />
                </div>
                <div class="col-md-3">
                  <label class="form-label fw-bold text-success small mb-1">Precio Venta (Bs.) *</label>
                  <input type="number" step="0.01" min="0" class="form-control border-success" v-model="form.precio_venta" required />
                </div>
                <div class="col-md-6">
                  <label class="form-label fw-bold text-secondary small mb-1">Número de Lote</label>
                  <input type="text" class="form-control" v-model="form.lote" maxlength="50" placeholder="Opcional" />
                </div>
                <div class="col-md-6">
                  <label class="form-label fw-bold text-secondary small mb-1">Fecha de Vencimiento</label>
                  <input type="date" class="form-control" v-model="form.fecha_vencimiento" />
                </div>
                <div class="col-12 pt-2">
                  <div class="form-check form-switch">
                    <input class="form-check-input" type="checkbox" role="switch" id="switchVendible" v-model="form.vendible">
                    <label class="form-check-label fw-bold text-dark small ms-1" for="switchVendible" style="cursor: pointer;">
                      {{ form.vendible ? '🛒 Disponible para venta directa en Caja (Facturación)' : '🩺 Solo uso interno / consumible clínico (no sale en Caja)' }}
                    </label>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="modal-footer bg-white border-top-0 px-4 py-3">
            <button type="button" class="btn btn-outline-secondary fw-bold px-4 rounded-pill" @click="$emit('close')">
              Cancelar
            </button>
            <button type="submit" class="btn btn-success fw-bold px-4 shadow-sm rounded-pill" :disabled="guardando">
              {{ guardando ? 'Guardando...' : 'Guardar Producto' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue';
import Swal from 'sweetalert2';
import { authFetch } from '../../../core/services/api.js';

const props = defineProps({
  show: Boolean,
  modoEdicion: Boolean,
  productoData: Object,
});

const emit = defineEmits(['close', 'guardado']);
const clinicaId = sessionStorage.getItem('clinica_id');
const guardando = ref(false);

const categorias = ['Medicamento', 'Vacuna', 'Insumo Clínico', 'Alimento', 'Accesorio', 'Otro'];
const unidades = ['unidad', 'frasco', 'caja', 'ampolla', 'tableta', 'ml', 'kg', 'sobre'];

const estadoInicial = () => ({
  nombre: '',
  codigo_sku: '',
  categoria: 'Medicamento',
  unidad_medida: 'unidad',
  stock_actual: 0,
  stock_minimo: 5,
  precio_costo: 0,
  precio_venta: 0,
  lote: '',
  fecha_vencimiento: '',
  proveedor: '',
  vendible: true,
});

const form = ref(estadoInicial());

watch(() => form.value.categoria, (nuevaCat) => {
  if (!props.modoEdicion) {
    form.value.vendible = !['Insumo Clínico', 'Vacuna'].includes(nuevaCat);
  }
});

watch(() => props.show, (isOpen) => {
  if (!isOpen) return;
  if (props.modoEdicion && props.productoData) {
    form.value = {
      nombre: props.productoData.nombre || '',
      codigo_sku: props.productoData.codigo_sku || '',
      categoria: props.productoData.categoria || 'Medicamento',
      unidad_medida: props.productoData.unidad_medida || 'unidad',
      stock_actual: props.productoData.stock_actual ?? 0,
      stock_minimo: props.productoData.stock_minimo ?? 5,
      precio_costo: props.productoData.precio_costo ?? 0,
      precio_venta: props.productoData.precio_venta ?? 0,
      lote: props.productoData.lote || '',
      fecha_vencimiento: props.productoData.fecha_vencimiento || '',
      proveedor: props.productoData.proveedor || '',
      vendible: props.productoData.vendible ?? true,
    };
  } else {
    form.value = estadoInicial();
  }
});

const guardar = async () => {
  guardando.value = true;
  try {
    const url = props.modoEdicion
      ? `/api/clinica/${clinicaId}/inventario/${props.productoData.id}`
      : `/api/clinica/${clinicaId}/inventario`;
    const method = props.modoEdicion ? 'PUT' : 'POST';

    const payload = { ...form.value };
    if (props.modoEdicion) delete payload.stock_actual;

    const res = await authFetch(url, {
      method,
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));

    if (res.ok) {
      Swal.fire({
        toast: true,
        position: 'top-end',
        icon: 'success',
        title: props.modoEdicion ? 'Producto actualizado' : 'Producto registrado',
        showConfirmButton: false,
        timer: 2000,
      });
      emit('guardado');
    } else {
      Swal.fire('Error', data.error || 'No se pudo guardar el producto', 'error');
    }
  } finally {
    guardando.value = false;
  }
};
</script>

<style scoped>
.modal-fondo-gris { background-color: #f4f6f8; }
</style>
