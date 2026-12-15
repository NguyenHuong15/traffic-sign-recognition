from typing import Annotated
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class LoginForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=200)
    password: Annotated[str, Field(min_length=1, max_length=128)]


class RegisterForm(LoginForm):
    name: Name
    password: Password


class ProfileForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: Name


class PasswordForm(BaseModel):
    current_password: Annotated[str, Field(min_length=1, max_length=128)]
    new_password: Password
