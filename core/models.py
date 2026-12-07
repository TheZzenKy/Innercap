import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


def generar_hash():
    return uuid.uuid4().hex


class Administrador(AbstractUser):
    rut = models.CharField(max_length=12, unique=True, null=True, blank=True)

    class Meta:
        db_table = "administrador"


class Alumno(models.Model):
    rut = models.CharField(max_length=12, unique=True)
    nombre_completo = models.CharField(max_length=150)
    correo = models.EmailField(max_length=100)

    class Meta:
        db_table = "alumno"
        ordering = ["nombre_completo"]

    def __str__(self):
        return self.nombre_completo


class Curso(models.Model):
    nombre_curso = models.CharField(max_length=150)
    horas_cronologicas = models.PositiveIntegerField()

    class Meta:
        db_table = "curso"
        ordering = ["nombre_curso"]

    def __str__(self):
        return self.nombre_curso


class Diploma(models.Model):
    VALIDO, ANULADO = "Válido", "Anulado"
    ESTADOS = [(VALIDO, "Válido"), (ANULADO, "Anulado")]

    folio_unico = models.CharField(max_length=50, unique=True, editable=False)
    alumno = models.ForeignKey(Alumno, on_delete=models.PROTECT)
    curso = models.ForeignKey(Curso, on_delete=models.PROTECT)
    admin = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    fecha_emision = models.DateTimeField(default=timezone.now)
    fecha_inicio = models.DateField(default=timezone.localdate)
    fecha_termino = models.DateField(default=timezone.localdate)
    asistencia = models.PositiveSmallIntegerField(default=100)
    hash_seguridad = models.CharField(max_length=255, unique=True, default=generar_hash, editable=False)
    estado = models.CharField(max_length=20, choices=ESTADOS, default=VALIDO)

    class Meta:
        db_table = "diploma"
        ordering = ["-fecha_emision", "-id"]

    @property
    def es_valido(self):
        return self.estado == self.VALIDO

    @classmethod
    def siguiente_folio(cls):
        anio = timezone.now().year
        n = cls.objects.filter(folio_unico__startswith=f"IC-{anio}-").count() + 1
        return f"IC-{anio}-{n:04d}"

    def save(self, *args, **kwargs):
        if not self.folio_unico:
            self.folio_unico = self.siguiente_folio()
        super().save(*args, **kwargs)