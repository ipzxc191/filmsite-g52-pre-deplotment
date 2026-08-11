from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import User

from .models import Actor, Film, Review, Director, UserProfile, Genre


class UserUpdateForm(forms.ModelForm):
    """Редактирование базовых полей пользователя."""
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']


class ProfileUpdateForm(forms.ModelForm):
    """Редактирование профиля."""
    class Meta:
        model = UserProfile
        fields = ['avatar', 'bio']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
        }


class FilmForm(forms.ModelForm):
    class Meta:
        model = Film
        fields = ['title', 'year', 'description', 'director', 'genres', 'poster', 'video_file', 'video_url']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 5}),
        }
    
    # def clean_title(self):
    #     title = self.cleaned_data['title']
    #     if title.strip().isdigit():
    #         raise forms.ValidationError('Название фильма не может состоять только из цифр.')
    #     return title

    def clean(self):
        cleaned_data = super().clean()
        genres = cleaned_data.get('genres')

        if genres:
            genre_names = [genre.name for genre in genres]
            if 'Комедия' in genre_names and 'Трагедия' in genre_names:
                self.add_error('genres', 'Жанры «Комедия» и «Трагедия» не могут быть выбраны одновременно.')

        return cleaned_data


class FilmFilterForm(forms.Form):
    genre = forms.ModelChoiceField(
        queryset=Genre.objects.all(),
        required=False,
        empty_label='Все жанры',
        label='Жанр',
    )
    year = forms.IntegerField(
        required=False,
        label='Год выпуска',
        widget=forms.NumberInput(attrs={'placeholder': 'Например, 2010'}),
    )
    min_rating = forms.DecimalField(
        required=False,
        label='Рейтинг от',
        max_digits=3,
        decimal_places=1,
        widget=forms.NumberInput(attrs={'step': '0.1', 'placeholder': '0.0'}),
    )
    

class DirectorForm(forms.ModelForm):
    class Meta:
        model = Director
        fields = ['name', 'bio', 'photo']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['text', 'rating']
        widgets = {
            'text': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Поделитесь впечатлениями...'}),
            'rating': forms.NumberInput(attrs={'min': 1, 'max': 10}),
        }
        labels = {
            'text': 'Рецензия',
            'rating': 'Оценка (1–10)',
        }

    def clean_text(self):
        text = self.cleaned_data['text']
        if len(text.split()) < 5:
            raise forms.ValidationError('Рецензия слишком короткая — напишите хотя бы 5 слов.')
        return text

    def clean(self):
        cleaned_data = super().clean()
        rating = cleaned_data.get('rating')
        text = cleaned_data.get('text')
        if rating and rating <= 3 and text and len(text) < 50:
            raise forms.ValidationError('Для низкой оценки распишите причину подробнее — минимум 50 символов.')
        return cleaned_data


class ReviewSearchForm(forms.Form):
    query = forms.CharField(
        max_length=200,
        required=False,
        label='Поиск рецензий',
        widget=forms.TextInput(attrs={'placeholder': 'Введите текст для поиска'})
    )
    min_rating = forms.IntegerField(
        required=False,
        min_value=1,
        max_value=10,
        label='Минимальный рейтинг'
    )
    
class ActorForm(forms.ModelForm):
    class Meta:
        model = Actor
        fields = ['name', 'photo']


class CustomAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label='Имя пользователя или Email',
        widget=forms.TextInput(attrs={'autofocus': True}),
    )


class CustomRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        label='Email',
        help_text='Обязательное поле. Введите действующий адрес.'
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        label='Имя'
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        label='Фамилия'
    )

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Убираем подсказки
        self.fields['username'].help_text = None
        self.fields['password1'].help_text = None
        self.fields['password2'].help_text = None

        # Красивые placeholder'ы
        self.fields['first_name'].widget.attrs.update({
            'placeholder': 'Введите Имя'
        })
        
        self.fields['last_name'].widget.attrs.update({
            'placeholder': 'Введите Фамилию'
        })
        
        self.fields['username'].widget.attrs.update({
            'placeholder': 'Введите имя пользователя'
        })

        self.fields['email'].widget.attrs.update({
            'placeholder': 'Введите email'
        })

        self.fields['password1'].widget.attrs.update({
            'placeholder': 'Введите пароль'
        })

        self.fields['password2'].widget.attrs.update({
            'placeholder': 'Повторите пароль'
        })
        
    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('Пользователь с таким email уже зарегистрирован.')
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        if commit:
            user.save()
        return user