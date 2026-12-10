from django.urls import path
from . import views

urlpatterns = [
    path('', views.listar_eventos, name='listar_eventos'),

    path(
        'comprar/',
        views.comprar_ingresso,
        name='comprar_ingresso'
    ),

    path(
        'compra/<int:compra_id>/',
        views.acompanhar_compra,
        name='acompanhar_compra'
    ),

    path(
        'dashboard/',
        views.dashboard,
        name='dashboard'
    ),
]