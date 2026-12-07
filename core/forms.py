from itertools import cycle
from django import forms
from .models import Alumno, Curso


def validar_rut(valor):
    rut = valor.replace(".", "").replace("-", "").upper().strip()
    if len(rut) < 2 or not rut[:-1].isdigit():
        raise forms.ValidationError("Ingresa un RUT válido, por ejemplo 12.345.678-5.")
    suma = sum(int(d) * f for d, f in zip(reversed(rut[:-1]), cycle(range(2, 8))))
    resto = 11 - suma % 11
    esperado = "0" if resto == 11 else "K" if resto == 10 else str(resto)
    if rut[-1] != esperado:
        raise forms.ValidationError("El dígito verificador del RUT no coincide.")
    return f"{int(rut[:-1]):,}".replace(",", ".") + "-" + rut[-1]


class AlumnoForm(forms.ModelForm):
    class Meta:
        model = Alumno
        fields = ["rut", "nombre_completo", "correo"]

    def clean_rut(self):
        return validar_rut(self.cleaned_data["rut"])


class CursoForm(forms.ModelForm):
    class Meta:
        model = Curso
        fields = ["nombre_curso", "horas_cronologicas"]