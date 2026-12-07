import io
from functools import wraps

import qrcode
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .forms import AlumnoForm, CursoForm
from .models import Alumno, Curso, Diploma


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
def cursos(request):
    q = request.GET.get("q", "").strip()
    qs = Curso.objects.filter(nombre_curso__icontains=q) if q else Curso.objects.all()
    return render(request, "cursos.html", {"cursos": qs, "q": q})


@emisor_requerido
def curso_form(request, pk=None):
    return _formulario(request, CursoForm, Curso, pk,
                       "Editar curso" if pk else "Nuevo curso", "cursos", "Curso guardado.")


# ---------- Emisión ----------
@emisor_requerido
def emitir(request):
    if request.method == "POST":
        alumno = get_object_or_404(Alumno, pk=request.POST.get("alumno"))
        curso = get_object_or_404(Curso, pk=request.POST.get("curso"))
        d = Diploma.objects.create(alumno=alumno, curso=curso, admin=request.user)
        messages.success(request, f"Diploma {d.folio_unico} emitido. Ya puedes descargar el PDF.")
        return redirect("historial")
    ctx = {
        "alumnos": Alumno.objects.all(),
        "cursos": Curso.objects.all(),
        "alumno": Alumno.objects.filter(pk=request.GET.get("alumno") or None).first(),
        "curso": Curso.objects.filter(pk=request.GET.get("curso") or None).first(),
        "folio": Diploma.siguiente_folio(),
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
    img = io.BytesIO()
    qrcode.make(url).save(img)
    img.seek(0)

    buf = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(w, h))
    teal, ink = HexColor("#0e7584"), HexColor("#1f2d33")
    c.setFillColor(teal)
    c.rect(0, h - 14, w, 14, fill=1, stroke=0)
    c.rect(0, 0, w, 14, fill=1, stroke=0)
    c.setFillColor(ink)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(60, h - 70, "INNERCAP")
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 120, "Otorga el presente")
    c.setFont("Times-Roman", 40)
    c.drawCentredString(w / 2, h - 170, "Diploma de capacitación")
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 215, "INNERCAP SpA certifica que")
    c.setFont("Times-Roman", 32)
    c.drawCentredString(w / 2, h - 260, d.alumno.nombre_completo)
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 295, "ha completado satisfactoriamente el programa de capacitación")
    c.setFillColor(teal)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(w / 2, h - 335, d.curso.nombre_curso)
    c.setFillColor(ink)
    c.setFont("Helvetica", 12)
    c.drawCentredString(w / 2, h - 365, f"con una duración de {d.curso.horas_cronologicas} horas cronológicas.")
    fecha = timezone.localtime(d.fecha_emision).strftime("%d/%m/%Y")
    c.drawString(60, 165, f"Santiago de Chile, {fecha}")
    c.setFont("Helvetica-Bold", 12)
    c.drawString(60, 145, f"Folio interno: {d.folio_unico}")
    c.drawImage(ImageReader(img), 60, 35, 90, 90)
    c.setFont("Helvetica", 9)
    c.drawString(165, 95, f"Folio de verificación: {d.hash_seguridad}")
    c.drawString(165, 82, "Solo muestra emisor y estado. No expone datos personales.")
    c.showPage()
    c.save()
    return HttpResponse(buf.getvalue(), content_type="application/pdf",
                        headers={"Content-Disposition": f'inline; filename="{d.folio_unico}.pdf"'})


# ---------- Verificación pública (sin login, sin datos personales) ----------
def verificar(request, hash=None):
    codigo = (hash or request.GET.get("folio") or "").strip()
    resultado = None
    if codigo:
        d = Diploma.objects.filter(hash_seguridad=codigo).first()
        resultado = ("valido" if d.es_valido else "anulado") if d else "no_valido"
    return render(request, "verificar.html", {"codigo": codigo, "resultado": resultado})