<template>
  <div class="container-fluid">
    <h2 class="mb-4 text-dark fw-bold">Centro de Reportes y Auditoría</h2>
    <p class="text-muted mb-4">Genera y previsualiza reportes operativos en formato PDF. Podrás imprimirlos o descargarlos desde el visor.</p>

    <div class="row g-4">
      <div class="col-md-4">
        <div class="card shadow-sm border-0 border-top border-danger border-4 h-100">
          <div class="card-body text-center py-5">
            <div class="mb-3">
              <span class="fs-1">📝</span>
            </div>
            <h5 class="fw-bold text-dark">Historial de Auditoría</h5>
            <p class="text-muted small px-2">Registro completo de creación, suspensión y edición de clínicas por parte de los administradores.</p>
            <button class="btn btn-danger fw-bold shadow-sm w-100 mt-3" @click="abrirPDF('auditoria')">
              👁️ Ver PDF
            </button>
          </div>
        </div>
      </div>

      <div class="col-md-4">
        <div class="card shadow-sm border-0 border-top border-success border-4 h-100">
          <div class="card-body text-center py-5">
            <div class="mb-3">
              <span class="fs-1">💰</span>
            </div>
            <h5 class="fw-bold text-dark">Reporte de Facturación</h5>
            <p class="text-muted small px-2">Historial de suscripciones por clínica, estado de planes y cálculo de ingresos mensuales (MRR).</p>
            <button class="btn btn-success fw-bold shadow-sm w-100 mt-3" @click="abrirPDF('facturacion')">
              👁️ Ver PDF
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import Swal from 'sweetalert2';
import { authFetch } from '../../../core/services/api.js';

const abrirPDF = async (tipoReporte) => {
  try {
    const res = await authFetch(`/api/admin/reportes/pdf/${tipoReporte}`);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      Swal.fire('Error', err.error || 'No se pudo generar el reporte PDF.', 'error');
      return;
    }
    const blob = await res.blob();
    const urlBlob = URL.createObjectURL(blob);
    window.open(urlBlob, '_blank');
  } catch (error) {
    Swal.fire('Error', 'No se pudo conectar con el servidor.', 'error');
  }
};
</script>