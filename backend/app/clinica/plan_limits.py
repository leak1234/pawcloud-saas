from app import db
from app.saas_admin.models import Clinica, Usuario
from .clinica_models import Dueno, Mascota


def _contar_usuarios_activos(clinica_id):
    return Usuario.query.filter_by(clinica_id=clinica_id, activo=True).count()


def _contar_pacientes_activos(clinica_id):
    return (
        Mascota.query.join(Dueno)
        .filter(Dueno.clinica_id == clinica_id, Mascota.activo.is_(True))
        .count()
    )


def verificar_limite_usuarios(clinica_id):
    """Valida si la clínica aún puede crear o reactivar usuarios según su plan."""
    clinica = db.session.get(Clinica, clinica_id)
    plan = clinica.plan_suscripcion if clinica else None
    if not plan:
        return True, None
    activos = _contar_usuarios_activos(clinica_id)
    if activos >= plan.limite_usuarios:
        return False, (
            f'Límite de usuarios alcanzado ({activos}/{plan.limite_usuarios}) '
            f'para tu plan {plan.nombre}. Contacta a soporte para ampliar tu plan.'
        )
    return True, None


def verificar_limite_pacientes(clinica_id):
    """Valida si la clínica aún puede registrar más pacientes según su plan."""
    clinica = db.session.get(Clinica, clinica_id)
    plan = clinica.plan_suscripcion if clinica else None
    if not plan:
        return True, None
    activos = _contar_pacientes_activos(clinica_id)
    if activos >= plan.limite_pacientes:
        return False, (
            f'Límite de pacientes alcanzado ({activos}/{plan.limite_pacientes}) '
            f'para tu plan {plan.nombre}. Contacta a soporte para ampliar tu plan.'
        )
    return True, None


def obtener_resumen_plan(clinica_id):
    """Devuelve el estado de uso frente a los límites del plan asignado a la clínica."""
    clinica = db.session.get(Clinica, clinica_id)
    plan = clinica.plan_suscripcion if clinica else None
    if not plan:
        return None
    return {
        'nombre': plan.nombre,
        'usuarios_activos': _contar_usuarios_activos(clinica_id),
        'limite_usuarios': plan.limite_usuarios,
        'pacientes_activos': _contar_pacientes_activos(clinica_id),
        'limite_pacientes': plan.limite_pacientes,
    }
