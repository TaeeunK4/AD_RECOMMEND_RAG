from django.urls import path

from api import views

urlpatterns = [
    path("meta", views.meta),
    path("recommend", views.recommend),
    path("plan", views.plan),
    path("classify", views.classify),
    path("ask", views.ask),
    path("insights", views.insights),
]
