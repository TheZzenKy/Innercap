import os
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from core.models import Alumno, Curso


class Command(BaseCommand):
    help = "Crea usuarios y datos de demostración"

    def handle(self, *args, **options):
        User = get_user_model()
        emisores, _ = Group.objects.get_or_create(name="Emisores")
        pwd = os.environ.get("DEMO_PASSWORD", "Innercap2026!")
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser("admin", "admin@innercap.example", pwd,
                                          first_name="María", last_name="Riquelme")
        if not User.objects.filter(username="operador").exists():
            u = User.objects.create_user("operador", "operador@innercap.example", pwd,
                                         first_name="Pedro", last_name="Soto")
            u.groups.add(emisores)

        for nombre, horas in [("Gestión administrativa y documental", 24),
                              ("Excel aplicado a la gestión", 24),
                              ("Atención y servicio al cliente", 16),
                              ("Seguridad y prevención de riesgos", 24)]:
            Curso.objects.get_or_create(nombre_curso=nombre, defaults={"horas_cronologicas": horas})

        for rut, nombre in [("18.234.567-9", "Camila Andrea Soto Muñoz"),
                            ("19.345.678-2", "Diego Andrés Morales Rojas"),
                            ("20.456.789-1", "Valentina Paz Pérez Silva"),
                            ("17.567.890-5", "Matías Ignacio Fuentes Vera"),
                            ("18.678.901-6", "Javiera Constanza Núñez Pino"),
                            ("19.789.012-6", "Felipe Esteban Araya Cortés")]:
            Alumno.objects.get_or_create(rut=rut, defaults={
                "nombre_completo": nombre,
                "correo": nombre.split()[0].lower().replace("á", "a").replace("í", "i") + "@example.com"})
        self.stdout.write(self.style.SUCCESS("Datos de demo listos"))