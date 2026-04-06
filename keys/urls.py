from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("active/", views.active_keys, name="active_keys"),
    path("archive/", views.key_archive, name="key_archive"),
    path("profile/", views.profile, name="profile"),
    path("key/<int:key_number>/", views.key_by_number, name="key_by_number"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    # path("accounts/register/", views.register, name="register"),
    path("register/", views.register, name="register"),

]

