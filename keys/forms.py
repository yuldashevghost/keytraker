from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import CustomUser, phone_number_validator


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))

    surname = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))
    position = forms.CharField(max_length=150, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))
    phone_number = forms.CharField(max_length=20, required=True, widget=forms.TextInput(attrs={"class": "form-control"}))

    class Meta:
        model = CustomUser
        fields = (
            "username",
            "first_name",
            "last_name",
            "surname",
            "position",
            "phone_number",
            "password1",
            "password2",
        )
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-control"}),
            "password1": forms.PasswordInput(attrs={"class": "form-control"}),
            "password2": forms.PasswordInput(attrs={"class": "form-control"}),
        }

    def clean_phone_number(self) -> str:
        value = (self.cleaned_data.get("phone_number") or "").strip()
        phone_number_validator(value)
        return value

