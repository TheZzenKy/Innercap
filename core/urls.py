from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from . import views

urlpatterns = [
    path("", views.panel, name="panel"),
    path("login/", LoginView.as_view(template_name="login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("alumnos/", views.alumnos, name="alumnos"),
    path("alumnos/nuevo/", views.alumno_form, name="alumno_nuevo"),
    path("alumnos/<int:pk>/editar/", views.alumno_form, name="alumno_editar"),
    path("alumnos/<int:pk>/eliminar/", views.alumno_eliminar, name="alumno_eliminar"),
    path("cursos/", views.cursos, name="cursos"),
    path("cursos/nuevo/", views.curso_form, name="curso_nuevo"),
    path("cursos/<int:pk>/editar/", views.curso_form, name="curso_editar"),
    path("cursos/<int:pk>/eliminar/", views.curso_eliminar, name="curso_eliminar"),
    path("emitir/", views.emitir, name="emitir"),
    path("historial/", views.historial, name="historial"),
    path("diplomas/<int:pk>/pdf/", views.diploma_pdf, name="diploma_pdf"),
    path("diplomas/<int:pk>/anular/", views.anular, name="anular"),
    path("verificar/", views.verificar, name="verificar"),
    path("v/<str:hash>/", views.verificar, name="verificar_hash"),
]