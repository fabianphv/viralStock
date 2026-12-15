from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("ahorro/", views.savings, name="ahorro"),
    path("ahorro/cotizaciones-privadas/", views.private_comparison, name="private-comparison"),
    path("ahorro/precio/<int:pk>/", views.detail, name="price"),
    path("ahorro/precio/<int:pk>/favorito/", views.favorite, name="favorite"),
    path("ahorro/precio/<int:pk>/agregar/", views.add_item, name="add-item"),
    path("ahorro/mis-listas/", views.shopping, name="shopping"),
    path("ahorro/mis-listas/articulo/<int:pk>/", views.update_item, name="update-item"),
    path("negocios/", views.businesses, name="business"),
    path("cuenta/registro/", views.signup, name="signup"),
    path("cuenta/ingresar/", auth.LoginView.as_view(), name="login"),
    path("cuenta/salir/", auth.LogoutView.as_view(), name="logout"),
    path("cuenta/perfil/", views.profile, name="profile"),
    path("cuenta/cambiar-clave/", auth.PasswordChangeView.as_view(
        success_url=reverse_lazy("password_change_done"),
    ), name="password_change"),
    path("cuenta/clave-actualizada/", auth.PasswordChangeDoneView.as_view(), name="password_change_done"),
    path("cuenta/recuperar/", auth.PasswordResetView.as_view(), name="password_reset"),
    path("cuenta/recuperar/enviado/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("cuenta/recuperar/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("cuenta/recuperar/listo/", auth.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
]

