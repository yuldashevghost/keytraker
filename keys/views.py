from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import RegisterForm
from .models import ActiveKey, Key, KeyHistory, KeyLog


def _get_active_key_for_user(user):
    try:
        return user.active_key
    except ActiveKey.DoesNotExist:
        return None


@login_required(login_url="login")
def home(request):
    active_key = _get_active_key_for_user(request.user)

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "take":
            key_number_raw = (request.POST.get("key_number") or "").strip()
            try:
                key_number = int(key_number_raw)
            except (TypeError, ValueError):
                messages.error(request, "Kalit raqami noto'g'ri formatda.")
                return redirect("home")

            if not (1 <= key_number <= 550):
                messages.error(request, "Kalit raqami 1 dan 550 gacha bo'lishi kerak.")
                return redirect("home")

            with transaction.atomic():
                # Bitta user faqat 1 ta aktiv kalit olishi mumkin.
                if ActiveKey.objects.filter(user=request.user).exists():
                    messages.error(request, "Sizda kalit mavjud. Avval qaytaring.")
                    return redirect("home")

                # Kalit boshqa userda bo‘lsa.
                if ActiveKey.objects.filter(key_number=key_number).exists():
                    messages.error(request, "Bu kalit band.")
                    return redirect("home")

                try:
                    ActiveKey.objects.create(user=request.user, key_number=key_number)
                except IntegrityError:
                    # Race condition bo'lishi mumkin; constraint bo'yicha xabar.
                    if ActiveKey.objects.filter(key_number=key_number).exists():
                        messages.error(request, "Bu kalit band.")
                    else:
                        messages.error(request, "Sizda kalit mavjud.")
                    return redirect("home")

            taken_time = timezone.localtime(timezone.now())
            messages.success(request, f"Kalit #{key_number} olindi. ({taken_time:%Y-%m-%d %H:%M})")
            return redirect("home")

        if action == "return":
            if not active_key:
                messages.error(request, "Sizda kalit yo'q.")
                return redirect("home")

            comment = request.POST.get("comment", "").strip()

            with transaction.atomic():
                ak = ActiveKey.objects.select_for_update().get(user=request.user)
                KeyHistory.objects.create(
                    user=request.user,
                    key_number=ak.key_number,
                    taken_at=ak.taken_at,
                    returned_at=timezone.now(),
                    comment=comment if comment else None,
                )
                ak.delete()

            messages.success(request, "Kalit qaytarildi.")
            return redirect("home")

        messages.error(request, "Noma'lum amaliyot.")
        return redirect("home")

    return render(request, "keys/home.html", {"active_key": active_key})


@login_required(login_url="login")
def active_keys(request):
    key_number_raw = (request.GET.get("key_number") or "").strip()

    keys_qs = ActiveKey.objects.select_related("user").order_by("key_number")
    filtered_key_number = ""

    if key_number_raw:
        try:
            key_number = int(key_number_raw)
            if 1 <= key_number <= 550:
                keys_qs = keys_qs.filter(key_number=key_number)
                filtered_key_number = str(key_number)
            else:
                messages.error(request, "Kalit raqami 1 dan 550 gacha bo'lishi kerak.")
        except ValueError:
            messages.error(request, "Kalit raqamini faqat son bilan kiriting.")

    return render(
        request,
        "keys/active_keys.html",
        {
            "active_keys": keys_qs,
            "filtered_key_number": filtered_key_number,
        },
    )


@login_required(login_url="login")
def key_archive(request):
    key_number_raw = (request.GET.get("key_number") or "").strip()

    history_qs = KeyHistory.objects.select_related("user").order_by("-returned_at")
    filtered_key_number = ""

    if key_number_raw:
        try:
            key_number = int(key_number_raw)
            if 1 <= key_number <= 550:
                history_qs = history_qs.filter(key_number=key_number)
                filtered_key_number = str(key_number)
            else:
                messages.error(request, "Kalit raqami 1 dan 550 gacha bo'lishi kerak.")
        except ValueError:
            messages.error(request, "Kalit raqamini faqat son bilan kiriting.")

    return render(
        request,
        "keys/archive.html",
        {
            "history": history_qs,
            "filtered_key_number": filtered_key_number,
        },
    )


@login_required(login_url="login")
def profile(request):
    active_key = _get_active_key_for_user(request.user)
    history = (
        KeyHistory.objects.filter(user=request.user)
        .order_by("-returned_at")
    )
    return render(
        request,
        "keys/profile.html",
        {"active_key": active_key, "history": history},
    )


# def register(request):
#     if request.user.is_authenticated:
#         return redirect("home")

#     if request.method == "POST":
#         form = RegisterForm(request.POST)
#         if form.is_valid():
#             user = form.save()
#             login(request, user)
#             messages.success(request, "Profil yaratildi. Tizimga xush kelibsiz!")
#             return redirect("home")
#     else:
#         form = RegisterForm()

#     return render(request, "keys/register.html", {"form": form})

def register(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Profil yaratildi. Tizimga xush kelibsiz!")
            return redirect("home")
    else:
        form = RegisterForm()

    return render(request, "keys/register.html", {"form": form})

def login_view(request):
    """
    Custom login: built-in LoginView ishlamayotgan holatlar uchun.
    """
    from django.contrib.auth.forms import AuthenticationForm
    from django.contrib.auth import authenticate

    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            auth_user = authenticate(
                request,
                username=form.cleaned_data.get("username"),
                password=form.cleaned_data.get("password"),
            )
            if auth_user is not None:
                login(request, auth_user)
                messages.success(request, "Xush kelibsiz!")
                return redirect("home")
        else:
            # form.errors template’da ko'rinadi
            pass
    else:
        form = AuthenticationForm(request)

    return render(request, "keys/login.html", {"form": form})

def logout_view(request):
    """
    Custom logout: CSRF bilan to'g'ri ishlashi uchun navbar POST orqali chaqiradi.
    GET bo'lsa ham logout qilib, login sahifasiga qaytaramiz.
    """
    if request.method == "POST":
        if request.user.is_authenticated:
            logout(request)
            messages.info(request, "Siz tizimdan chiqdingiz.")
        return redirect("login")

    # GET: foydalanuvchini chiqarib yuborish va qaytarish (fallback).
    if request.user.is_authenticated:
        logout(request)
    return redirect("login")


@login_required(login_url="login")
def key_by_number(request, key_number: int):
    """
    `/key/<key_number>/` URL uchun view.
    - Agar kalit bo'sh bo'lsa -> olish tugmasi.
    - Agar kalit band bo'lsa va hozirgi userda bo'lsa -> qaytarish tugmasi.
    - Agar kalit band va boshqa userda bo'lsa -> faqat band ekrani.
    Barcha logika ActiveKey/KeyHistory ga yoziladi.
    """

    if not (1 <= int(key_number) <= 550):
        messages.error(request, "Kalit raqami 1 dan 550 gacha bo'lishi kerak.")
        return redirect("home")

    active_for_user = _get_active_key_for_user(request.user)
    active_for_key = ActiveKey.objects.filter(key_number=key_number).select_related("user").first()

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "take":
            with transaction.atomic():
                if ActiveKey.objects.filter(user=request.user).exists():
                    messages.error(request, "Sizda boshqa kalit mavjud. Avval uni qaytaring.")
                    return redirect("key_by_number", key_number=key_number)

                if ActiveKey.objects.filter(key_number=key_number).exists():
                    messages.error(request, "Bu kalit band.")
                    return redirect("key_by_number", key_number=key_number)

                ActiveKey.objects.create(user=request.user, key_number=key_number)

            messages.success(request, f"Kalit #{key_number} olindi.")
            return redirect("key_by_number", key_number=key_number)

        if action == "return":
            with transaction.atomic():
                try:
                    ak = ActiveKey.objects.select_for_update().get(
                        key_number=key_number,
                        user=request.user,
                    )
                except ActiveKey.DoesNotExist:
                    messages.error(request, "Siz bu kalitni ushlab turgan emassiz.")
                    return redirect("key_by_number", key_number=key_number)

                KeyHistory.objects.create(
                    user=request.user,
                    key_number=ak.key_number,
                    taken_at=ak.taken_at,
                    returned_at=timezone.now(),
                    comment=None,
                )
                ak.delete()

            messages.success(request, f"Kalit #{key_number} qaytarildi.")
            return redirect("key_by_number", key_number=key_number)

        messages.error(request, "Noma'lum amaliyot.")
        return redirect("key_by_number", key_number=key_number)

    # GET
    context = {
        "key_number": key_number,
        "active_for_user": active_for_user,
        "active_for_key": active_for_key,
    }
    return render(request, "keys/key_by_number.html", context)
