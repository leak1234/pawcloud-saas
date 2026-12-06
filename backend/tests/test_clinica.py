import unittest
from werkzeug.security import generate_password_hash
from app import create_app, db
from app.saas_admin.models import Clinica, Usuario
from app.clinica.clinica_models import Dueno, Mascota, Servicio, Consulta


class ClinicaModuloTestCase(unittest.TestCase):
    """Pruebas de integración para empleados, dueños, mascotas, servicios, consultas y dashboard."""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()
        cls.ctx = cls.app.app_context()
        cls.ctx.push()

        cls.c1 = Clinica(nombre_negocio='__Test Cli 1__', nit='TEST-CLI-1')
        cls.c2 = Clinica(nombre_negocio='__Test Cli 2__', nit='TEST-CLI-2')
        db.session.add_all([cls.c1, cls.c2])
        db.session.flush()

        pw = generate_password_hash('Secret123!')
        cls.u_admin = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Admin Clinica',
            email='admin@testcli.local', password_hash=pw, rol='admin', activo=True,
        )
        cls.u_vet = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Vet Clinica',
            email='vet@testcli.local', password_hash=pw, rol='veterinario', activo=True,
        )
        cls.u_rec = Usuario(
            clinica_id=cls.c1.id, nombre_completo='Rec Clinica',
            email='rec@testcli.local', password_hash=pw, rol='recepcionista', activo=True,
        )
        cls.u_admin2 = Usuario(
            clinica_id=cls.c2.id, nombre_completo='Admin Otra',
            email='admin2@testcli.local', password_hash=pw, rol='admin', activo=True,
        )
        db.session.add_all([cls.u_admin, cls.u_vet, cls.u_rec, cls.u_admin2])
        db.session.commit()

        cls.h_admin = {'Authorization': f'Bearer {cls._login("admin@testcli.local")}'}
        cls.h_vet = {'Authorization': f'Bearer {cls._login("vet@testcli.local")}'}
        cls.h_rec = {'Authorization': f'Bearer {cls._login("rec@testcli.local")}'}
        cls.h_admin2 = {'Authorization': f'Bearer {cls._login("admin2@testcli.local")}'}

    @classmethod
    def _login(cls, email):
        res = cls.client.post('/api/admin/login', json={'email': email, 'password': 'Secret123!'})
        if res.status_code != 200:
            raise RuntimeError(f'Fallo login {email}: {res.get_json()}')
        return res.get_json()['token']

    def tearDown(self):
        db.session.rollback()
        ids = [self.c1.id, self.c2.id]
        dueno_ids = [d.id for d in Dueno.query.filter(Dueno.clinica_id.in_(ids)).all()]
        if dueno_ids:
            mascota_ids = [m.id for m in Mascota.query.filter(Mascota.dueno_id.in_(dueno_ids)).all()]
            if mascota_ids:
                Consulta.query.filter(Consulta.mascota_id.in_(mascota_ids)).delete(synchronize_session=False)
                Mascota.query.filter(Mascota.id.in_(mascota_ids)).delete(synchronize_session=False)
            Dueno.query.filter(Dueno.id.in_(dueno_ids)).delete(synchronize_session=False)
        Servicio.query.filter(Servicio.clinica_id.in_(ids)).delete(synchronize_session=False)
        Usuario.query.filter(
            Usuario.clinica_id.in_(ids),
            Usuario.email.notin_([
                'admin@testcli.local', 'vet@testcli.local',
                'rec@testcli.local', 'admin2@testcli.local',
            ])
        ).delete(synchronize_session=False)
        db.session.commit()

    @classmethod
    def tearDownClass(cls):
        db.session.rollback()
        ids = [cls.c1.id, cls.c2.id]
        Usuario.query.filter(Usuario.clinica_id.in_(ids)).delete(synchronize_session=False)
        Clinica.query.filter(Clinica.id.in_(ids)).delete(synchronize_session=False)
        db.session.commit()
        cls.ctx.pop()

    def test_requiere_jwt_y_aislamiento_clinicas(self):
        self.assertEqual(self.client.get(f'/api/clinica/{self.c1.id}/dashboard').status_code, 401)
        self.assertEqual(self.client.get(f'/api/clinica/{self.c1.id}/duenos').status_code, 401)
        self.assertEqual(
            self.client.get(f'/api/clinica/{self.c1.id}/dashboard', headers=self.h_admin2).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(f'/api/clinica/{self.c1.id}/duenos', headers=self.h_admin2).status_code,
            403,
        )

    def test_empleados_solo_admin(self):
        self.assertEqual(
            self.client.get(f'/api/clinica/{self.c1.id}/empleados', headers=self.h_vet).status_code,
            403,
        )
        res_post = self.client.post(
            f'/api/clinica/{self.c1.id}/empleados',
            json={
                'nombre_completo': 'Cajero Test',
                'email': 'cajero@testcli.local',
                'password': 'Secret123!',
                'rol': 'cajero',
            },
            headers=self.h_admin,
        )
        self.assertEqual(res_post.status_code, 201)

        lista = self.client.get(f'/api/clinica/{self.c1.id}/empleados', headers=self.h_admin).get_json()
        cajero = next(e for e in lista if e['email'] == 'cajero@testcli.local')

        self.assertEqual(
            self.client.delete(
                f'/api/clinica/{self.c1.id}/empleados/{cajero["id"]}',
                headers=self.h_rec,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(
                f'/api/clinica/{self.c1.id}/empleados/{cajero["id"]}',
                headers=self.h_admin,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(
                f'/api/clinica/{self.c1.id}/empleados/{cajero["id"]}/restaurar',
                headers=self.h_admin,
            ).status_code,
            200,
        )

    def test_duenos_mascotas_y_bajas_admin_recepcion(self):
        res_dueno = self.client.post(
            f'/api/clinica/{self.c1.id}/duenos',
            json={'nombre_completo': 'Carlos Test', 'telefono': '70011223', 'email': 'carlos@test.local'},
            headers=self.h_vet,
        )
        self.assertEqual(res_dueno.status_code, 201)

        duenos = self.client.get(f'/api/clinica/{self.c1.id}/duenos', headers=self.h_rec).get_json()
        self.assertEqual(len(duenos), 1)
        dueno_id = duenos[0]['id']

        res_masc = self.client.post(
            f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/mascotas',
            json={'nombre': 'Firulais', 'especie': 'Perro', 'genero': 'Macho'},
            headers=self.h_vet,
        )
        self.assertEqual(res_masc.status_code, 201)

        # Veterinario no puede suspender/restaurar dueños; recepcionista y admin sí
        self.assertEqual(
            self.client.delete(f'/api/clinica/{self.c1.id}/duenos/{dueno_id}', headers=self.h_vet).status_code,
            403,
        )
        self.assertEqual(
            self.client.delete(f'/api/clinica/{self.c1.id}/duenos/{dueno_id}', headers=self.h_rec).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/restaurar', headers=self.h_vet).status_code,
            403,
        )
        self.assertEqual(
            self.client.patch(f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/restaurar', headers=self.h_admin).status_code,
            200,
        )

    def test_servicios_lectura_general_y_gestion_solo_admin(self):
        self.assertEqual(
            self.client.post(
                f'/api/clinica/{self.c1.id}/servicios',
                json={'nombre': 'Consulta General', 'precio_base': 80.0},
                headers=self.h_vet,
            ).status_code,
            403,
        )
        res_srv = self.client.post(
            f'/api/clinica/{self.c1.id}/servicios',
            json={'nombre': 'Consulta General', 'precio_base': 80.0},
            headers=self.h_admin,
        )
        self.assertEqual(res_srv.status_code, 201)
        srv_id = res_srv.get_json()['id']

        # Personal puede leer
        self.assertEqual(
            len(self.client.get(f'/api/clinica/{self.c1.id}/servicios', headers=self.h_vet).get_json()),
            1,
        )
        # Solo admin edita, elimina y restaura
        self.assertEqual(
            self.client.put(
                f'/api/clinica/{self.c1.id}/servicios/{srv_id}',
                json={'precio_base': 95.0},
                headers=self.h_rec,
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.put(
                f'/api/clinica/{self.c1.id}/servicios/{srv_id}',
                json={'precio_base': 95.0},
                headers=self.h_admin,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.delete(f'/api/clinica/{self.c1.id}/servicios/{srv_id}', headers=self.h_admin).status_code,
            200,
        )
        self.assertEqual(
            self.client.patch(
                f'/api/clinica/{self.c1.id}/servicios/{srv_id}/restaurar',
                headers=self.h_admin,
            ).status_code,
            200,
        )

    def test_consultas_y_dashboard(self):
        self.client.post(
            f'/api/clinica/{self.c1.id}/duenos',
            json={'nombre_completo': 'Ana Test', 'telefono': '70099887'},
            headers=self.h_rec,
        )
        dueno_id = self.client.get(f'/api/clinica/{self.c1.id}/duenos', headers=self.h_rec).get_json()[0]['id']
        self.client.post(
            f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/mascotas',
            json={'nombre': 'Michi', 'especie': 'Gato', 'genero': 'Hembra'},
            headers=self.h_vet,
        )
        mascota_id = self.client.get(f'/api/clinica/{self.c1.id}/duenos', headers=self.h_vet).get_json()[0]['mascotas'][0]['id']

        res_cons = self.client.post(
            f'/api/clinica/{self.c1.id}/mascotas/{mascota_id}/consultas',
            json={'motivo': 'Control anual', 'peso_actual': 4.2, 'diagnostico': 'Sano'},
            headers=self.h_vet,
        )
        self.assertEqual(res_cons.status_code, 201)

        hist = self.client.get(
            f'/api/clinica/{self.c1.id}/mascotas/{mascota_id}/consultas',
            headers=self.h_vet,
        ).get_json()
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]['veterinario_id'], self.u_vet.id)

        dash = self.client.get(f'/api/clinica/{self.c1.id}/dashboard', headers=self.h_vet)
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.get_json()['kpis']['total_duenos'], 1)
        self.assertEqual(dash.get_json()['kpis']['total_mascotas'], 1)
        self.assertEqual(dash.get_json()['kpis']['consultas_mes'], 1)

    def test_limites_de_plan_usuarios_y_pacientes(self):
        from app.saas_admin.models import Plan

        plan = Plan(nombre='__Plan Limite Test__', precio=29.0, limite_usuarios=3, limite_pacientes=1, activo=True)
        db.session.add(plan)
        db.session.flush()
        self.c1.plan_id = plan.id
        db.session.commit()

        try:
            # c1 ya tiene 3 usuarios (admin, vet, rec) -> debe bloquear un 4to usuario
            res_emp = self.client.post(
                f'/api/clinica/{self.c1.id}/empleados',
                json={
                    'nombre_completo': 'Extra',
                    'email': 'extra@testcli.local',
                    'password': 'Secret123!',
                    'rol': 'cajero',
                },
                headers=self.h_admin,
            )
            self.assertEqual(res_emp.status_code, 403)

            # Crear dueño y 1 mascota (permitido), 2da mascota debe bloquear (403)
            self.client.post(
                f'/api/clinica/{self.c1.id}/duenos',
                json={'nombre_completo': 'Dueño Limite', 'telefono': '70011122'},
                headers=self.h_rec,
            )
            dueno_id = self.client.get(f'/api/clinica/{self.c1.id}/duenos', headers=self.h_rec).get_json()[0]['id']
            self.assertEqual(
                self.client.post(
                    f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/mascotas',
                    json={'nombre': 'P1', 'especie': 'Perro', 'genero': 'Macho'},
                    headers=self.h_vet,
                ).status_code,
                201,
            )
            self.assertEqual(
                self.client.post(
                    f'/api/clinica/{self.c1.id}/duenos/{dueno_id}/mascotas',
                    json={'nombre': 'P2', 'especie': 'Gato', 'genero': 'Hembra'},
                    headers=self.h_vet,
                ).status_code,
                403,
            )

            dash = self.client.get(f'/api/clinica/{self.c1.id}/dashboard', headers=self.h_admin).get_json()
            self.assertEqual(dash['plan']['nombre'], '__Plan Limite Test__')
            self.assertEqual(dash['plan']['usuarios_activos'], 3)
            self.assertEqual(dash['plan']['pacientes_activos'], 1)
        finally:
            self.c1.plan_id = None
            db.session.commit()
            Plan.query.filter_by(id=plan.id).delete(synchronize_session=False)
            db.session.commit()


if __name__ == '__main__':
    unittest.main()
