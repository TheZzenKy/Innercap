from datetime import date
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .diploma_pdf import generar_pdf
from .forms import AlumnoForm, CursoForm
from .models import Alumno, Curso, Diploma
from .utils import rango_fechas


# ---------- RBAC ----------
def es_emisor(user):
    return user.is_superuser or user.groups.filter(name="Emisores").exists()


def emisor_requerido(vista):
    """Login obligatorio + pertenecer al grupo Emisores (o ser administrador)."""
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not es_emisor(request.user):
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return login_required(envoltura)


def _fecha(valor, defecto):
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        return defecto


def _asistencia(valor):
    try:
        return max(0, min(100, int(valor)))
    except (TypeError, ValueError):
        return 100


# ---------- Panel ----------
@login_required
def panel(request):
    ctx = {
        "n_alumnos": Alumno.objects.count(),
        "n_cursos": Curso.objects.count(),
        "horas": Curso.objects.aggregate(t=Sum("horas_cronologicas"))["t"] or 0,
        "n_diplomas": Diploma.objects.count(),
        "validos": Diploma.objects.filter(estado=Diploma.VALIDO).count(),
        "anulados": Diploma.objects.filter(estado=Diploma.ANULADO).count(),
        "ultimos": Diploma.objects.select_related("alumno", "curso")[:3],
    }
    return render(request, "panel.html", ctx)


# ---------- Alumnos y cursos ----------
def _formulario(request, Form, Model, pk, titulo, volver, msg):
    obj = get_object_or_404(Model, pk=pk) if pk else None
    form = Form(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, msg)
        return redirect(volver)
    return render(request, "form.html", {"form": form, "titulo": titulo, "volver": volver})


def _eliminar(request, Model, pk, volver, nombre):
    """Elimina el registro. Si tiene diplomas, solo el administrador puede,
    y los diplomas se eliminan junto con él."""
    obj = get_object_or_404(Model, pk=pk)
    diplomas = obj.diploma_set.all()
    n = diplomas.count()
    if n and not request.user.is_superuser:
        messages.error(request, f"No se puede eliminar: tiene {n} diploma(s) emitido(s). "
                                "Solo el administrador puede eliminarlo junto con sus diplomas.")
        return redirect(volver)
    diplomas.delete()
    obj.delete()
    extra = f" y {n} diploma(s)" if n else ""
    messages.success(request, f"{nombre} eliminado{extra}.")
    return redirect(volver)


@emisor_requerido
def alumnos(request):
    q = request.GET.get("q", "").strip()
    qs = Alumno.objects.all()
    if q:
        qs = qs.filter(Q(nombre_completo__icontains=q) | Q(rut__icontains=q) | Q(correo__icontains=q))
    return render(request, "alumnos.html", {"alumnos": qs, "q": q})


@emisor_requerido
def alumno_form(request, pk=None):
    return _formulario(request, AlumnoForm, Alumno, pk,
                       "Editar alumno" if pk else "Nuevo alumno", "alumnos", "Alumno guardado.")


@emisor_requerido
@require_POST
def alumno_eliminar(request, pk):
    return _eliminar(request, Alumno, pk, "alumnos", "Alumno")


@emisor_requerido
def cursos(request):
    q = request.GET.get("q", "").strip()
    qs = Curso.objects.filter(nombre_curso__icontains=q) if q else Curso.objects.all()
    return render(request, "cursos.html", {"cursos": qs, "q": q})


@emisor_requerido
def curso_form(request, pk=None):
    return _formulario(request, CursoForm, Curso, pk,
                       "Editar curso" if pk else "Nuevo curso", "cursos", "Curso guardado.")


@emisor_requerido
@require_POST
def curso_eliminar(request, pk):
    return _eliminar(request, Curso, pk, "cursos", "Curso")


# ---------- Emisión ----------
@emisor_requerido
def emitir(request):
    hoy = timezone.localdate()
    if request.method == "POST":
        alumno = get_object_or_404(Alumno, pk=request.POST.get("alumno"))
        curso = get_object_or_404(Curso, pk=request.POST.get("curso"))
        ini = _fecha(request.POST.get("fecha_inicio"), hoy)
        fin = _fecha(request.POST.get("fecha_termino"), ini)
        if fin < ini:
            messages.error(request, "La fecha de término no puede ser anterior a la de inicio.")
            return redirect(f"{reverse('emitir')}?alumno={alumno.pk}&curso={curso.pk}")
        d = Diploma.objects.create(alumno=alumno, curso=curso, admin=request.user,
                                   fecha_inicio=ini, fecha_termino=fin,
                                   asistencia=_asistencia(request.POST.get("asistencia")))
        messages.success(request, f"Diploma {d.folio_unico} emitido. Ya puedes descargar el PDF.")
        return redirect("historial")

    ini = _fecha(request.GET.get("fecha_inicio"), hoy)
    fin = _fecha(request.GET.get("fecha_termino"), ini)
    if fin < ini:
        fin = ini
    ctx = {
        "alumnos": Alumno.objects.all(),
        "cursos": Curso.objects.all(),
        "alumno": Alumno.objects.filter(pk=request.GET.get("alumno") or None).first(),
        "curso": Curso.objects.filter(pk=request.GET.get("curso") or None).first(),
        "folio": Diploma.siguiente_folio(),
        "ini": ini,
        "fin": fin,
        "asistencia": _asistencia(request.GET.get("asistencia")),
        "texto_fechas": rango_fechas(ini, fin),
        "hoy": hoy,
    }
    return render(request, "emitir.html", ctx)


@emisor_requerido
def historial(request):
    q = request.GET.get("q", "").strip()
    curso_id = request.GET.get("curso", "")
    qs = Diploma.objects.select_related("alumno", "curso")
    if q:
        qs = qs.filter(Q(folio_unico__icontains=q) | Q(alumno__nombre_completo__icontains=q))
    if curso_id:
        qs = qs.filter(curso_id=curso_id)
    return render(request, "historial.html",
                  {"diplomas": qs, "cursos": Curso.objects.all(), "q": q, "curso_id": curso_id})


@login_required
@require_POST
def anular(request, pk):
    if not request.user.is_superuser:      # solo el administrador anula
        raise PermissionDenied
    d = get_object_or_404(Diploma, pk=pk)
    d.estado = Diploma.ANULADO
    d.save(update_fields=["estado"])
    messages.success(request, f"Diploma {d.folio_unico} anulado.")
    return redirect("historial")


@emisor_requerido
def diploma_pdf(request, pk):
    d = get_object_or_404(Diploma.objects.select_related("alumno", "curso"), pk=pk)
    url = request.build_absolute_uri(reverse("verificar_hash", args=[d.hash_seguridad]))
    pdf = generar_pdf(
        nombre=d.alumno.nombre_completo, rut=d.alumno.rut,
        curso=d.curso.nombre_curso, horas=d.curso.horas_cronologicas,
        fecha_inicio=d.fecha_inicio, fecha_termino=d.fecha_termino,
        asistencia=d.asistencia, fecha_emision=timezone.localtime(d.fecha_emision).date(),
        folio=d.folio_unico, hash_seguridad=d.hash_seguridad, url_verificacion=url,
    )
    return HttpResponse(pdf, content_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{d.folio_unico}.pdf"'})


# ---------- Verificación pública (sin login, sin datos personales) ----------
def verificar(request, hash=None):
    codigo = (hash or request.GET.get("folio") or "").strip()
    resultado = None
    if codigo:
        d = Diploma.objects.filter(hash_seguridad=codigo).first()
        resultado = ("valido" if d.es_valido else "anulado") if d else "no_valido"
    return render(request, "verificar.html", {"codigo": codigo, "resultado": resultado})