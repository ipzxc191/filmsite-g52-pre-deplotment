# FBV
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.db.models import F, Avg, Count, Max, Min
from django.core.paginator import Paginator, InvalidPage
from django.http import Http404

from films.mixins import FilmEditMixin, FilmFilterMixin, FilmQuerySetMixin, GenreListMixin, PaginationRangeMixin, RecentFilmsMixin
from films.models import Director, Film, FilmStats
from .forms import CustomRegistrationForm, ReviewSearchForm, ReviewForm, FilmForm, ActorForm


def index(request):
    context = {
        'title': 'Лучшие фильмы всех времён',
    }
    return render(request, 'films/index.html', context)


def film_list(request):
    films = Film.objects.select_related('director').prefetch_related('genres', 'actors')
    context = {
        'films': films,
    }
    return render(request, 'films/film_list.html', context)


def film_detail(request, slug):
    film = get_object_or_404(
        Film.objects.select_related('director').prefetch_related('genres', 'actors'),
        slug=slug
    )

    FilmStats.objects.filter(film=film).update(views_count=F('views_count') + 1)

    return render(request, 'films/film_detail.html', {'film': film})


def add_film(request):
    if request.method == 'POST':
        form = FilmForm(request.POST, request.FILES)
        if form.is_valid():
            film = form.save()
            FilmStats.objects.get_or_create(film=film)
            return redirect(film.get_absolute_url())
    else:
        form = FilmForm()

    return render(request, 'films/add_film.html', {'form': form})


def add_actor(request):
    if request.method == 'POST':
        form = ActorForm(request.POST, request.FILES)
        if form.is_valid():
            actor = form.save()
            return redirect('films:film_list')  # либо своя страница актёра, если будет в будущем
    else:
        form = ActorForm()

    return render(request, 'films/add_actor.html', {'form': form})


def search_film(request):
    query = request.GET.get('q', '').strip()
    films = Film.objects.none()

    if query:
        films = Film.objects.search(query)

    paginator = Paginator(films, 10)
    page_number = request.GET.get('page', 1)

    try:
        page_obj = paginator.page(page_number)
    except InvalidPage:
        raise Http404('Страница не найдена')

    get_params = request.GET.copy()
    get_params.pop('page', None)

    context = {
        'films': page_obj.object_list,
        'page_obj': page_obj,
        'paginator': paginator,
        'is_paginated': paginator.num_pages > 1,
        'page_range': paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1),
        'querystring': get_params.urlencode(),
        'query': query,
    }
    return render(request, 'films/search_results.html', context)


def director_detail(request, slug):
    director = get_object_or_404(Director, slug=slug)
    films = director.films.select_related('director').prefetch_related('genres')
    context = {'director': director, 'films': films}
    return render(request, 'films/director_detail.html', context)


def top_directors(request):
    directors = Director.objects.annotate(
        avg_rating=Avg('films__rating'),
        film_count=Count('films', distinct=True)
    ).filter(
        film_count__gte=2
    ).order_by(
        '-avg_rating'
    )[:5]

    context = {'directors': directors}
    return render(request, 'films/top_directors.html', context)


def catalog_stats(request):
    overall_stats = Film.objects.aggregate(
        total=Count('id'),
        avg_rating=Avg('rating'),
        max_rating=Max('rating'),
        min_rating=Min('rating'),
    )

    top_directors = Director.objects.annotate(
        film_count=Count('films')
    ).filter(film_count__gt=0).order_by('-film_count')[:5]

    films_by_year = Film.objects.values('year').annotate(
        count=Count('id')
    ).order_by('-year')

    context = {
        'overall_stats': overall_stats,
        'top_directors': top_directors,
        'films_by_year': films_by_year,
    }
    return render(request, 'films/catalog_stats.html', context)


def review_search(request):
    form = ReviewSearchForm()
    return render(request, 'films/review_search.html', {'form': form})


def add_review(request, slug):
    film = get_object_or_404(Film, slug=slug)

    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.film = film
            review.save()
            return redirect(film.get_absolute_url())
    else:
        form = ReviewForm()

    return render(request, 'films/add_review.html', {'form': form, 'film': film})


def about(request):
    context = {
        'title': 'О нашем сайте',
        'film_count': Film.objects.count(),
    }
    return render(request, 'films/about.html', context)


def page_not_found(request, exception):
    return HttpResponse('Страница не найдена.', status=404)


def server_error(request):
    return HttpResponse('Произошла ошибка сервера.', status=500)

# CBV

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.views.generic import View, TemplateView, ListView, DetailView
from django.views.generic.edit import FormView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.db.models import F
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import authenticate, login

from .forms import FilmForm, DirectorForm, UserUpdateForm, ProfileUpdateForm
from .models import Film, FilmStats, Director, UserProfile
    
    
class IndexView(FilmFilterMixin, PaginationRangeMixin, FilmQuerySetMixin, ListView):
    model = Film
    template_name = 'films/index.html'
    context_object_name = 'films'
    paginate_by = 6

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'Лучшие фильмы всех времён'
        return context


class AboutView(TemplateView):
    template_name = 'films/about.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = 'О нашем сайте'
        context['film_count'] = Film.objects.count()
        return context


class AddFilmView(View):
    def get(self, request):
        form = FilmForm()
        return render(request, 'films/add_film.html', {'form': form})

    def post(self, request):
        form = FilmForm(request.POST, request.FILES)
        if form.is_valid():
            film = form.save()
            return redirect(film.get_absolute_url())
        return render(request, 'films/add_film.html', {'form': form})
    
class CatalogStatsView(TemplateView):
    template_name = 'films/catalog_stats.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context['overall_stats'] = Film.objects.aggregate(
            total=Count('id'),
            avg_rating=Avg('rating'),
            max_rating=Max('rating'),
            min_rating=Min('rating'),
        )
        context['top_directors'] = Director.objects.annotate(
            film_count=Count('films')
        ).filter(film_count__gt=0).order_by('-film_count')[:5]
        context['films_by_year'] = Film.objects.values('year').annotate(
            count=Count('id')
        ).order_by('-year')

        return context


# class FilmListView(FilmQuerySetMixin, GenreListMixin, ListView):
#     model = Film
#     template_name = 'films/film_list.html'
#     context_object_name = 'films'
#     paginate_by = 10
    

class FilmListView(FilmQuerySetMixin, PaginationRangeMixin, ListView):
    model = Film
    template_name = 'films/film_list.html'
    context_object_name = 'films'
    paginate_by = 6
    

class FilmDetailView(FilmQuerySetMixin, RecentFilmsMixin, DetailView):
    model = Film
    template_name = 'films/film_detail.html'
    context_object_name = 'film'

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        FilmStats.objects.filter(film=self.object).update(views_count=F('views_count') + 1)
        return response

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['published_reviews'] = self.object.reviews.filter(is_published=True)
        return context


class FilmCreateView(LoginRequiredMixin, PermissionRequiredMixin, FilmEditMixin, CreateView):
    permission_required = 'films.add_film'
    raise_exception = True
    
    
class FilmUpdateView(LoginRequiredMixin, PermissionRequiredMixin, FilmEditMixin, UpdateView):
    permission_required = 'films.change_film'
    context_object_name = 'film'
    raise_exception = True

    def get_success_url(self):
        return self.object.get_absolute_url()
    

class FilmDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Film
    permission_required = 'films.delete_film'
    template_name = 'films/film_confirm_delete.html'
    context_object_name = 'film'
    success_url = reverse_lazy('films:film_list')
    raise_exception = True


class DirectorDetailView(DetailView):
    model = Director
    template_name = 'films/director_detail.html'
    context_object_name = 'director'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['films'] = self.object.films.select_related('director').prefetch_related('genres')
        return context


class DirectorCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Director
    form_class = DirectorForm
    template_name = 'films/director_form.html'
    permission_required = 'films.add_director'
    raise_exception = True


class DirectorUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = Director
    form_class = DirectorForm
    template_name = 'films/director_form.html'
    permission_required = 'films.change_director'
    context_object_name = 'director'
    raise_exception = True

    def get_success_url(self):
        return self.object.get_absolute_url()


class DirectorDeleteView(LoginRequiredMixin, PermissionRequiredMixin, DeleteView):
    model = Director
    template_name = 'films/director_confirm_delete.html'
    permission_required = 'films.delete_director'
    context_object_name = 'director'
    success_url = reverse_lazy('films:film_list')
    raise_exception = True
    
    
class AddReviewView(LoginRequiredMixin, FormView):
    form_class = ReviewForm
    template_name = 'films/add_review.html'

    def get_film(self):
        return get_object_or_404(Film, slug=self.kwargs['slug'])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['film'] = self.get_film()
        return context

    def form_valid(self, form):
        film = self.get_film()
        review = form.save(commit=False)
        review.film = film
        review.author = self.request.user
        review.author_name = self.request.user.get_full_name() or self.request.user.username
        if self.request.user.has_perm('films.publish_review'):
            review.is_published = True
        review.save()
        return redirect(film.get_absolute_url())


class RegisterView(CreateView):
    form_class = CustomRegistrationForm
    template_name = 'registration/register.html'
    success_url = reverse_lazy('films:index')

    def form_valid(self, form):
        response = super().form_valid(form)
        
        UserProfile.objects.create(user=self.object)  # создаем профиль пользователя
        
        user = authenticate(
            self.request,
            username=form.cleaned_data['email'],
            password=form.cleaned_data['password1'],
        )

        if user is not None:
            login(self.request, user)
        return response


class ProfileView(LoginRequiredMixin, View):
    template_name = 'films/profile.html'

    def get(self, request):
        user_form = UserUpdateForm(instance=request.user)
        profile_form = ProfileUpdateForm(instance=request.user.profile)
        return render(request, self.template_name, {
            'user_form': user_form,
            'profile_form': profile_form,
        })

    def post(self, request):
        user_form = UserUpdateForm(request.POST, instance=request.user)
        profile_form = ProfileUpdateForm(
            request.POST,
            request.FILES,
            instance=request.user.profile
        )
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            return redirect('films:profile')

        return render(request, self.template_name, {
            'user_form': user_form,
            'profile_form': profile_form,
        })