from django.urls import path

from . import views

urlpatterns = [
    path("", views.application_create, name="application_create"),
    path("applications/<int:pk>/", views.application_detail, name="application_detail"),
    path("queue/", views.queue, name="queue"),
    path("queue/<int:pk>/", views.review, name="review"),
    path("queue/<int:pk>/take/", views.take, name="take"),
    path("queue/<int:pk>/release/", views.release, name="release"),
    path("queue/<int:pk>/decide/", views.decide, name="decide"),
    path("signup/", views.signup, name="signup"),
    path("my-applications/", views.my_applications, name="my_applications"),
]
