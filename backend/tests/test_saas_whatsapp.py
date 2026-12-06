import unittest
from unittest.mock import MagicMock, patch
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.saas_admin.models import Aviso, Clinica, Plan, RegistroAuditoria, Usuario


class SaasYWhatsappModuloTestCase(unittest.TestCase):
    """Pruebas de integración para SaaS Admin (superadmin) y WhatsApp."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.ctx = cls.app.app_context()
        cls.ctx.push()

        pw = generate_password_hash('Secret123!')
        cls.u_super = Usuario(
            clinica_id=None,
            nombre_completo='Super Test',
            email='super@testsaas.local',
            password_hash=pw,
            rol='superadmin',
            activo=True,
        )
        cls.clinica = Clinica(nombre_negocio='__Test SaaS Cli__', nit='TEST-SAAS-1')
        db.session.add_all([cls.u_super, cls.clinica])
        db.session.flush()

        cls.u_admin = Usuario(
            clinica_id=cls.clinica.id,
            nombre_completo='Admin Local',
            email='admin@testsaas.local',
            password_hash=pw,
            rol='admin',
            activo=True,
        )
        cls.u_vet = Usuario(
            clinica_id=cls.clinica.id,
            nombre_completo='Vet Local',
            email='vet@testsaas.local',
            password_hash=pw,
            rol='veterinario',
            activo=True,
        )
        db.session.add_all([cls.u_admin, cls.u_vet])
        db.session.commit()

        cls.h_super = {'Authorization': f'Bearer {cls._login("super@testsaas.local")}'}
        cls.h_admin = {'Authorization': f'Bearer {cls._login("admin@testsaas.local")}'}
        cls.h_vet = {'Authorization': f'Bearer {cls._login("vet@testsaas.local")}'}

        cls.planes_creados = []
        cls.clinicas_extra = []
        cls.avisos_creados = []
        cls.max_auditoria_id_inicial = db.session.query(db.func.max(RegistroAuditoria.id)).scalar() or 0

    @classmethod
    def _login(cls, email):
        res = cls.client.post('/api/admin/login', json={'email': email, 'password': 'Secret123!'})
        if res.status_code != 200:
            raise RuntimeError(f'Fallo login {email}: {res.get_json()}')
        return res.get_json()['token']

    @classmethod
    def tearDownClass(cls):
        db.session.rollback()
        clinica_ids = [cls.clinica.id] + cls.clinicas_extra
        Usuario.query.filter(Usuario.clinica_id.in_(clinica_ids)).delete(synchronize_session=False)
        Usuario.query.filter_by(id=cls.u_super.id).delete(synchronize_session=False)
        Clinica.query.filter(Clinica.id.in_(clinica_ids)).delete(synchronize_session=False)

        if cls.planes_creados:
            Plan.query.filter(Plan.id.in_(cls.planes_creados)).delete(synchronize_session=False)
        if cls.avisos_creados:
            Aviso.query.filter(Aviso.id.in_(cls.avisos_creados)).delete(synchronize_session=False)

        RegistroAuditoria.query.filter(RegistroAuditoria.id > cls.max_auditoria_id_inicial).delete(synchronize_session=False)
        db.session.commit()
        cls.ctx.pop()

    def test_saas_bloquea_sin_token_y_no_superadmin(self):
        for ruta in ('/api/admin/clinicas', '/api/admin/planes', '/api/admin/estadisticas', '/api/admin/avisos'):
            self.assertEqual(self.client.get(ruta).status_code, 401, ruta)
            self.assertEqual(self.client.get(ruta, headers=self.h_admin).status_code, 403, ruta)

        self.assertEqual(self.client.get('/api/admin/reportes/pdf/auditoria').status_code, 401)
        self.assertEqual(self.client.get('/api/admin/reportes/pdf/auditoria', headers=self.h_admin).status_code, 403)

    def test_saas_planes_clinicas_stats_avisos_y_pdf(self):
        # 1. Crear plan
        res_plan = self.client.post(
            '/api/admin/planes',
            json={'nombre': '__Plan Test__', 'precio': 99.5, 'limite_usuarios': 5, 'limite_pacientes': 200},
            headers=self.h_super,
        )
        self.assertEqual(res_plan.status_code, 201)
        plan_id = res_plan.get_json()['plan']['id']
        self.planes_creados.append(plan_id)

        # 2. Registrar clínica como superadmin (bloqueado a admin de clínica)
        reg_payload = {
            'nombre_negocio': '__Vet Nueva Test__',
            'nit': 'TEST-NIT-NUEVA',
            'direccion': 'Av. Test 123',
            'plan_id': plan_id,
            'nombre_usuario': 'Admin Nueva',
            'email': 'nueva@testsaas.local',
            'password': 'Secret123!',
        }
        self.assertEqual(self.client.post('/api/admin/registrar', json=reg_payload, headers=self.h_admin).status_code, 403)
        res_reg = self.client.post('/api/admin/registrar', json=reg_payload, headers=self.h_super)
        self.assertEqual(res_reg.status_code, 201)
        clinica_nueva = Clinica.query.filter_by(nit='TEST-NIT-NUEVA').first()
        self.assertIsNotNone(clinica_nueva)
        self.clinicas_extra.append(clinica_nueva.id)

        # 3. Estadísticas y PDFs (auditoría y facturación MRR)
        self.assertEqual(self.client.get('/api/admin/estadisticas', headers=self.h_super).status_code, 200)
        res_pdf = self.client.get('/api/admin/reportes/pdf/auditoria', headers=self.h_super)
        self.assertEqual(res_pdf.status_code, 200)
        self.assertEqual(res_pdf.mimetype, 'application/pdf')

        res_pdf_fac = self.client.get('/api/admin/reportes/pdf/facturacion', headers=self.h_super)
        self.assertEqual(res_pdf_fac.status_code, 200)
        self.assertEqual(res_pdf_fac.mimetype, 'application/pdf')

        # 4. Aviso global + lectura desde clínica con JWT de veterinario
        res_aviso = self.client.post(
            '/api/admin/avisos',
            json={'titulo': '__Aviso Test__', 'mensaje': 'Mantenimiento', 'tipo': 'info'},
            headers=self.h_super,
        )
        self.assertEqual(res_aviso.status_code, 201)
        aviso_db = Aviso.query.filter_by(titulo='__Aviso Test__').first()
        self.avisos_creados.append(aviso_db.id)

        self.assertEqual(self.client.get('/api/clinicas/avisos-activos').status_code, 401)
        res_activos = self.client.get('/api/clinicas/avisos-activos', headers=self.h_vet)
        self.assertEqual(res_activos.status_code, 200)
        self.assertTrue(any(a['titulo'] == '__Aviso Test__' for a in res_activos.get_json()))

    @patch('app.whatsapp.bot_routes.requests.get')
    @patch('app.whatsapp.bot_routes.requests.post')
    def test_whatsapp_permisos_y_webhook_publico(self, mock_post, mock_get):
        # Estado / conectar / logout solo admin
        self.assertEqual(
            self.client.get(f'/api/whatsapp/instancia/{self.clinica.id}/estado').status_code,
            401,
        )
        self.assertEqual(
            self.client.get(f'/api/whatsapp/instancia/{self.clinica.id}/estado', headers=self.h_vet).status_code,
            403,
        )

        mock_get.return_value = MagicMock(status_code=200, json=lambda: {'instance': {'state': 'close'}})
        res_estado = self.client.get(
            f'/api/whatsapp/instancia/{self.clinica.id}/estado',
            headers=self.h_admin,
        )
        self.assertEqual(res_estado.status_code, 200)

        # Enviar manual bloqueado si no conectado (pero vet autenticado pasa el JWT)
        res_manual = self.client.post(
            f'/api/whatsapp/instancia/{self.clinica.id}/enviar-manual',
            json={'telefono': '70000000', 'mensaje': 'Hola'},
            headers=self.h_vet,
        )
        self.assertEqual(res_manual.status_code, 400)

        # Webhook sigue público para Evolution API (sin JWT)
        res_wh = self.client.post(
            '/api/whatsapp/webhook',
            json={'event': 'connection.update', 'instance': f'clinica_{self.clinica.id}'},
        )
        self.assertEqual(res_wh.status_code, 200)


if __name__ == '__main__':
    unittest.main()
