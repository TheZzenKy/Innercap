from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Administrador, Alumno, Curso, Diploma

admin.site.register(Administrador, UserAdmin)
admin.site.register([Alumno, Curso, Diploma])