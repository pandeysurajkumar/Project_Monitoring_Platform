from django.contrib.auth import views as auth_views
from django.urls import path

from . import views
from .forms import LoginForm

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('signup/', views.signup, name='signup'),
    path('login/', auth_views.LoginView.as_view(
        template_name='monitor/auth.html', authentication_form=LoginForm, redirect_authenticated_user=True,
        extra_context={'title': 'Welcome back', 'subtitle': 'Sign in to continue to your workspace.',
                       'button': 'Sign in', 'show_signup': True}), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('my-tasks/', views.my_tasks, name='my_tasks'),
    path('workload/', views.workload, name='workload'),
    path('search/', views.search, name='search'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/<int:pk>/', views.notification_open, name='notification_open'),
    path('projects/', views.project_list, name='project_list'),
    path('projects/new/', views.project_create, name='project_create'),
    path('projects/<int:pk>/', views.project_detail, name='project_detail'),
    path('projects/<int:pk>/edit/', views.project_edit, name='project_edit'),
    path('projects/<int:pk>/delete/', views.project_delete, name='project_delete'),
    path('projects/<int:pk>/export/', views.project_export, name='project_export'),
    path('projects/<int:pk>/milestones/new/', views.milestone_create, name='milestone_create'),
    path('milestones/<int:pk>/toggle/', views.milestone_toggle, name='milestone_toggle'),
    path('milestones/<int:pk>/delete/', views.milestone_delete, name='milestone_delete'),
    path('projects/<int:pk>/tasks/new/', views.task_create, name='task_create'),
    path('tasks/<int:pk>/', views.task_detail, name='task_detail'),
    path('tasks/<int:pk>/edit/', views.task_edit, name='task_edit'),
    path('tasks/<int:pk>/delete/', views.task_delete, name='task_delete'),
    path('tasks/<int:pk>/status/', views.task_status, name='task_status'),
]
