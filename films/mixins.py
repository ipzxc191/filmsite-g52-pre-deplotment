from .models import Film, Genre
from .forms import FilmFilterForm


class FilmQuerySetMixin:
    def get_queryset(self):
        return Film.objects.select_related('director').prefetch_related('genres', 'actors')


class RecentFilmsMixin:
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['recent_films'] = Film.objects.recent(3)
        return context
    
    
class FilmEditMixin:
    """Общие настройки для создания и редактирования фильмов."""
    from .models import Film
    from .forms import FilmForm
    model = Film
    form_class = FilmForm
    template_name = 'films/add_film.html'


class FilmFilterMixin:
    """Применяет фильтрацию по жанру/году/рейтингу через GET-параметры."""

    def get_filter_form(self):
        return FilmFilterForm(self.request.GET or None)

    def get_queryset(self):
        queryset = super().get_queryset()
        form = self.get_filter_form()

        if form.is_valid():
            genre = form.cleaned_data.get('genre')
            year = form.cleaned_data.get('year')
            min_rating = form.cleaned_data.get('min_rating')

            if genre:
                queryset = queryset.filter(genres=genre)
            if year:
                queryset = queryset.filter(year=year)
            if min_rating:
                queryset = queryset.filter(rating__gte=min_rating)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filter_form'] = self.get_filter_form()

        genres = list(Genre.objects.all())
        context['genres'] = genres

        selected_genre_id = self.request.GET.get('genre', '')
        context['selected_genre_id'] = selected_genre_id

        # если выбранный жанр находится за пределами первых пяти — сразу разворачиваем список,
        # иначе активная вкладка окажется скрыта без каких-либо объяснений
        visible_ids = {str(g.pk) for g in genres[:5]}
        context['genre_extra_expanded'] = bool(selected_genre_id) and selected_genre_id not in visible_ids

        # для пагинации — сохраняем ВСЕ активные фильтры
        get_params = self.request.GET.copy()
        get_params.pop('page', None)
        context['querystring'] = get_params.urlencode()

        # для вкладок жанра — сохраняем year/min_rating, но не сам genre
        # (иначе при клике на другой жанр в ссылке остался бы старый genre вторым параметром)
        genre_link_params = self.request.GET.copy()
        genre_link_params.pop('page', None)
        genre_link_params.pop('genre', None)
        context['genre_link_querystring'] = genre_link_params.urlencode()

        return context


class GenreListMixin:
    """Добавляет список всех жанров в контекст."""
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['genres'] = Genre.objects.all()
        return context
    

class PaginationRangeMixin:
    """Готовит компактный список номеров страниц с многоточиями для пагинации."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page_obj = context.get('page_obj')
        if page_obj:
            context['page_range'] = page_obj.paginator.get_elided_page_range(
                page_obj.number, on_each_side=1, on_ends=1
            )
        return context