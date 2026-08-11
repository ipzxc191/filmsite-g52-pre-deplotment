# films/models.py
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.core.validators import MinValueValidator, MaxValueValidator, FileExtensionValidator
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError

from slugify import slugify

from films.validators import validate_file_size, validate_film_year, validate_video_size


class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь'
    )
    avatar = models.ImageField(
        upload_to='avatars/',
        blank=True,
        verbose_name='Аватар'
    )
    bio = models.TextField(blank=True, verbose_name='О себе')

    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'

    def __str__(self):
        return f'Профиль: {self.user.username}'


class Director(models.Model):
    name = models.CharField(max_length=200, verbose_name='Имя')
    bio = models.TextField(blank=True, verbose_name='Биография')
    photo = models.ImageField(upload_to='directors/', blank=True, verbose_name='Фото')
    slug = models.SlugField(max_length=200, unique=True, blank=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Режиссёр'
        verbose_name_plural = 'Режиссёры'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while Director.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('films:director_detail', kwargs={'slug': self.slug})
    
class Actor(models.Model):
    name = models.CharField(max_length=200, verbose_name='Имя')
    photo = models.ImageField(
        upload_to='actors/',
        blank=True,
        verbose_name='Фото'
    )

    class Meta:
        ordering = ['name']
        verbose_name = 'Актёр'
        verbose_name_plural = 'Актёры'

    def __str__(self):
        return self.name


class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='Название')
    slug = models.SlugField(max_length=100, unique=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Жанр'
        verbose_name_plural = 'Жанры'

    def __str__(self):
        return self.name


class FilmManager(models.Manager):

    def high_rated(self):
        return self.filter(rating__gte=8.0)

    def by_year(self, year):
        return self.filter(year=year)

    def recent(self, count=5):
        return self.order_by('-created_at')[:count]

    def search(self, query):
        return self.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(director__name__icontains=query)
        ).distinct()


class Film(models.Model):
    title = models.CharField(max_length=200, verbose_name='Название')
    year = models.PositiveIntegerField(validators=[validate_film_year], verbose_name='Год выпуска')
    description = models.TextField(blank=True, verbose_name='Описание')
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0.0, verbose_name='Рейтинг')
    slug = models.SlugField(max_length=200, unique=True, blank=True)
    poster = models.ImageField(
        upload_to='posters/', 
        blank=True, 
        validators=[
                validate_file_size,
                FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp'])
            ], 
        verbose_name='Постер'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Дата добавления')

    director = models.ForeignKey(
        'Director', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='films', verbose_name='Режиссёр'
    )
    genres = models.ManyToManyField('Genre', blank=True, related_name='films', verbose_name='Жанры')
    actors = models.ManyToManyField('Actor', blank=True, related_name='films', verbose_name='Актёры')
    
    video_file = models.FileField(
        upload_to='videos/',
        blank=True,
        validators=[validate_video_size, FileExtensionValidator(allowed_extensions=['mp4', 'webm', 'ogg'])],
        verbose_name='Видеофайл',
        help_text='MP4/WebM/OGG, до 50 МБ. Используется вместо ссылки, если загружен.',
    )
    video_url = models.URLField(
        blank=True,
        verbose_name='Ссылка на видео',
        help_text='Например, ссылка на YouTube — используется, если файл не загружен.',
    )

    objects = FilmManager()

    class Meta:
        ordering = ['-year']
        verbose_name = 'Фильм'
        verbose_name_plural = 'Фильмы'
        permissions = [
            ('can_feature_film', 'Может выделять фильм в подборку'),
        ]

    def __str__(self):
        return f'{self.title} ({self.year})'

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Film.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('films:film_detail', kwargs={'slug': self.slug})
    
    def clean(self):
            super().clean()
            if self.video_file and self.video_url:
                raise ValidationError('Укажите либо файл, либо ссылку на видео — не оба варианта сразу.')
    
    def get_video_embed_url(self):
        """Преобразует обычную ссылку YouTube в embed-формат для <iframe>."""
        if not self.video_url:
            return ''
        url = self.video_url
        if 'youtu.be/' in url:
            video_id = url.split('youtu.be/')[-1].split('?')[0]
            return f'https://www.youtube.com/embed/{video_id}'
        if 'watch?v=' in url:
            video_id = url.split('watch?v=')[-1].split('&')[0]
            return f'https://www.youtube.com/embed/{video_id}'
        return url  # уже embed-ссылка или хостинг, не требующий преобразования

    
class FilmStats(models.Model):
    film = models.OneToOneField(
        Film,
        on_delete=models.CASCADE,
        related_name='stats',
        verbose_name='Фильм'
    )
    views_count = models.PositiveIntegerField(default=0, verbose_name='Просмотры')
    likes_count = models.PositiveIntegerField(default=0, verbose_name='Лайки')

    class Meta:
        verbose_name = 'Статистика фильма'
        verbose_name_plural = 'Статистика фильмов'

    def __str__(self):
        return f'Статистика: {self.film.title}'
    
    
class Review(models.Model):
    film = models.ForeignKey(
        Film, on_delete=models.CASCADE, related_name='reviews', verbose_name='Фильм'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviews',
        verbose_name='Автор',
    )
    author_name = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='Имя автора (снимок на момент публикации)',
    )
    text = models.TextField(verbose_name='Текст рецензии')
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(10)],
        help_text='Оценка от 1 до 10',
    )
    is_published = models.BooleanField(default=False, verbose_name='Опубликована')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Рецензия'
        verbose_name_plural = 'Рецензии'
        permissions = [
            ('publish_review', 'Может публиковать рецензии без модерации'),
            ('moderate_review', 'Может модерировать чужие рецензии'),
        ]

    def __str__(self):
        return f'Рецензия на «{self.film.title}» от {self.author_name}'

    def get_display_author(self):
        """Актуальное имя автора, если аккаунт ещё существует, иначе — сохранённый снимок."""
        if self.author:
            return self.author.get_full_name() or self.author.username
        return self.author_name or 'Пользователь удалён'