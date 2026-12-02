import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (AttachmentForm, CommentForm, MilestoneForm, ProjectForm, SignUpForm, TaskForm,
                    TimeLogForm, UpdateForm)
from .models import Milestone, Notification, Project, Task, TimeLog, Update

User = get_user_model()
GANTT_PROGRESS = {'todo': 0, 'in_progress': 50, 'review': 80, 'done': 100}


# ---------- helpers
def user_projects(user):
    """Projects the user manages or is a member of."""
    return Project.objects.filter(Q(manager=user) | Q(members=user)).distinct()


def get_project(request, pk, manager_only=False):
    project = get_object_or_404(user_projects(request.user), pk=pk)
    if manager_only and project.manager != request.user:
        raise PermissionDenied
    return project


def get_task(request, pk, manager_only=False):
    task = get_object_or_404(Task.objects.select_related('project'), pk=pk)
    get_project(request, task.project_id, manager_only)  # access check
    return task


def notify(recipient, actor, text, url):
    if recipient and recipient != actor:
        Notification.objects.create(user=recipient, text=text[:255], url=url)


def log(project, user, text):
    Update.objects.create(project=project, author=user, text=text)


def name(user):
    return user.get_full_name() or user.username


def safe_url(request, url, fallback):
    if url and url_has_allowed_host_and_scheme(url, allowed_hosts={request.get_host()}):
        return url
    return fallback


def is_ajax(request):
    return request.headers.get('x-requested-with') == 'XMLHttpRequest'


def csv_cell(value):
    """Stop spreadsheet apps from running cell text as a formula."""
    text = str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@') else text


# ---------- auth
def signup(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = SignUpForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        messages.success(request, 'Welcome to ProMonitor!')
        return redirect('dashboard')
    return render(request, 'monitor/auth.html', {
        'form': form, 'title': 'Create your account', 'button': 'Create account',
        'subtitle': 'Start monitoring your projects in minutes.'})


# ---------- dashboard & overviews
@login_required
def dashboard(request):
    projects = list(user_projects(request.user).select_related('manager').prefetch_related('members'))
    tasks = Task.objects.filter(project__in=[p.pk for p in projects])
    today = timezone.localdate()
    total = tasks.count()
    done = tasks.filter(status='done').count()

    start = today - timedelta(days=13)
    per_day = {row['day']: row['n'] for row in tasks.filter(completed_at__date__gte=start)
               .annotate(day=TruncDate('completed_at')).values('day').annotate(n=Count('id'))}
    days = [start + timedelta(days=i) for i in range(14)]
    chart = {
        'trend': {'labels': [d.strftime('%d %b') for d in days], 'data': [per_day.get(d, 0) for d in days]},
        'status': {'labels': [label for _, label in Task.STATUS],
                   'data': [tasks.filter(status=key).count() for key, _ in Task.STATUS]},
    }
    open_tasks = tasks.exclude(status='done').select_related('project', 'assigned_to')
    mine = open_tasks.filter(assigned_to=request.user)
    return render(request, 'monitor/dashboard.html', {
        'projects': projects,
        'active_count': sum(p.status == 'active' for p in projects),
        'total_tasks': total,
        'completion_rate': round(done * 100 / total) if total else 0,
        'my_tasks': mine[:6],
        'my_open_count': mine.count(),
        'overdue': open_tasks.filter(due_date__lt=today),
        'upcoming': open_tasks.filter(due_date__gte=today, due_date__lte=today + timedelta(days=7)),
        'recent': Update.objects.filter(project__in=[p.pk for p in projects]).select_related('project', 'author')[:8],
        'chart': chart,
    })


@login_required
def my_tasks(request):
    status = request.GET.get('status', 'open')
    tasks = Task.objects.filter(assigned_to=request.user, project__in=user_projects(request.user)) \
        .select_related('project', 'assigned_to')
    if status == 'open':
        tasks = tasks.exclude(status='done')
    elif status in dict(Task.STATUS):
        tasks = tasks.filter(status=status)
    return render(request, 'monitor/my_tasks.html', {
        'tasks': tasks, 'status': status, 'filters': [('open', 'Open'), ('all', 'All')] + Task.STATUS})


@login_required
def workload(request):
    projects = user_projects(request.user)
    today = timezone.localdate()
    members = User.objects.filter(Q(managed_projects__in=projects) | Q(projects__in=projects)) \
        .distinct().order_by('first_name', 'username')
    tasks = Task.objects.filter(project__in=projects)
    rows = []
    for m in members:
        assigned = tasks.filter(assigned_to=m)
        rows.append({
            'user': m,
            'open': assigned.exclude(status='done').count(),
            'done': assigned.filter(status='done').count(),
            'overdue': assigned.filter(due_date__lt=today).exclude(status='done').count(),
            'hours': TimeLog.objects.filter(task__project__in=projects, user=m).aggregate(s=Sum('hours'))['s'] or 0,
        })
    chart = {'labels': [name(r['user']) for r in rows],
             'open': [r['open'] for r in rows], 'done': [r['done'] for r in rows]}
    return render(request, 'monitor/workload.html', {
        'rows': rows, 'max_open': max([r['open'] for r in rows], default=0) or 1, 'chart': chart})


@login_required
def search(request):
    q = request.GET.get('q', '').strip()
    projects, tasks = [], []
    if q:
        mine = user_projects(request.user)
        projects = mine.filter(Q(name__icontains=q) | Q(description__icontains=q))
        tasks = Task.objects.filter(project__in=mine).filter(Q(title__icontains=q) | Q(description__icontains=q)) \
            .select_related('project', 'assigned_to')
    return render(request, 'monitor/search.html', {'q': q, 'projects': projects, 'tasks': tasks})


@login_required
def notifications_view(request):
    if request.method == 'POST':
        request.user.notifications.filter(is_read=False).update(is_read=True)
        return redirect('notifications')
    return render(request, 'monitor/notifications.html', {'items': request.user.notifications.all()[:50]})


@login_required
def notification_open(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    n.is_read = True
    n.save(update_fields=['is_read'])
    return redirect(safe_url(request, n.url, reverse('dashboard')))


# ---------- projects
@login_required
def project_list(request):
    projects = user_projects(request.user).select_related('manager').prefetch_related('members') \
        .annotate(task_count=Count('tasks', distinct=True))
    q = request.GET.get('q', '')
    status = request.GET.get('status', '')
    if q:
        projects = projects.filter(name__icontains=q)
    if status:
        projects = projects.filter(status=status)
    return render(request, 'monitor/project_list.html', {
        'projects': projects, 'q': q, 'status': status, 'statuses': Project.STATUS})


@login_required
def project_create(request):
    form = ProjectForm(request.POST or None)
    if form.is_valid():
        project = form.save(commit=False)
        project.manager = request.user
        project.save()
        form.save_m2m()
        log(project, request.user, 'created the project')
        for m in project.members.all():
            notify(m, request.user, f'{name(request.user)} added you to "{project}"', project.get_absolute_url())
        messages.success(request, 'Project created.')
        return redirect(project)
    return render(request, 'monitor/form.html', {
        'form': form, 'title': 'New project', 'cancel_url': reverse('project_list')})


@login_required
def project_detail(request, pk):
    project = get_project(request, pk)
    form = UpdateForm(request.POST or None)
    if form.is_valid():
        log(project, request.user, form.cleaned_data['text'])
        return redirect(project.get_absolute_url() + '#activity')
    tasks = list(project.tasks.select_related('assigned_to', 'milestone').annotate(comment_count=Count('comments')))
    gantt = [{
        'id': f't{t.pk}',
        'name': escape(t.title),  # the Gantt library renders names as HTML
        'start': t.start_date.isoformat(),
        'end': max(t.due_date or t.start_date, t.start_date).isoformat(),
        'progress': GANTT_PROGRESS[t.status],
        'custom_class': f'bar-{t.status}',
    } for t in tasks]
    return render(request, 'monitor/project_detail.html', {
        'project': project,
        'tasks': tasks,
        'columns': [(key, label, [t for t in tasks if t.status == key]) for key, label in Task.STATUS],
        'milestones': project.milestones.annotate(
            total=Count('tasks'), done=Count('tasks', filter=Q(tasks__status='done'))),
        'updates': project.updates.select_related('author')[:30],
        'form': form,
        'milestone_form': MilestoneForm(),
        'done_count': sum(t.status == 'done' for t in tasks),
        'overdue_count': sum(t.is_overdue for t in tasks),
        'est_hours': project.tasks.aggregate(s=Sum('estimated_hours'))['s'] or 0,
        'logged_hours': TimeLog.objects.filter(task__project=project).aggregate(s=Sum('hours'))['s'] or 0,
        'gantt': gantt,
        'is_manager': project.manager_id == request.user.id,
    })


@login_required
def project_edit(request, pk):
    project = get_project(request, pk, manager_only=True)
    form = ProjectForm(request.POST or None, instance=project)
    if form.is_valid():
        form.save()
        messages.success(request, 'Project updated.')
        return redirect(project)
    return render(request, 'monitor/form.html', {
        'form': form, 'title': 'Edit project', 'cancel_url': project.get_absolute_url()})


@login_required
def project_delete(request, pk):
    project = get_project(request, pk, manager_only=True)
    if request.method == 'POST':
        project.delete()
        messages.success(request, 'Project deleted.')
        return redirect('project_list')
    return render(request, 'monitor/confirm_delete.html', {
        'object': project, 'cancel_url': project.get_absolute_url()})


@login_required
def project_export(request, pk):
    project = get_project(request, pk)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="project-{project.pk}-report.csv"'
    w = csv.writer(response)
    w.writerow(['Project', csv_cell(project.name)])
    w.writerow(['Status', project.get_status_display()])
    w.writerow(['Health', project.health[0]])
    w.writerow(['Progress', f'{project.progress}%'])
    w.writerow(['Deadline', project.end_date or ''])
    w.writerow([])
    w.writerow(['Task', 'Assignee', 'Milestone', 'Priority', 'Status', 'Start', 'Due', 'Estimated h', 'Logged h', 'Overdue'])
    for t in project.tasks.select_related('assigned_to', 'milestone').annotate(logged=Sum('time_logs__hours')):
        w.writerow([csv_cell(t.title), csv_cell(t.assigned_to or ''), csv_cell(t.milestone or ''),
                    t.get_priority_display(), t.get_status_display(), t.start_date, t.due_date or '',
                    t.estimated_hours or '', t.logged or 0, 'Yes' if t.is_overdue else 'No'])
    return response


# ---------- milestones
@login_required
@require_POST
def milestone_create(request, pk):
    project = get_project(request, pk, manager_only=True)
    form = MilestoneForm(request.POST)
    if form.is_valid():
        m = form.save(commit=False)
        m.project = project
        m.save()
        log(project, request.user, f'added milestone "{m.title}"')
    else:
        messages.error(request, 'Milestone needs a title and a due date.')
    return redirect(project.get_absolute_url() + '#milestones')


@login_required
@require_POST
def milestone_toggle(request, pk):
    m = get_object_or_404(Milestone, pk=pk)
    get_project(request, m.project_id, manager_only=True)
    m.completed = not m.completed
    m.save(update_fields=['completed'])
    if m.completed:
        log(m.project, request.user, f'completed milestone "{m.title}"')
    return redirect(m.project.get_absolute_url() + '#milestones')


@login_required
@require_POST
def milestone_delete(request, pk):
    m = get_object_or_404(Milestone, pk=pk)
    get_project(request, m.project_id, manager_only=True)
    m.delete()
    return redirect(m.project.get_absolute_url() + '#milestones')


# ---------- tasks
@login_required
def task_create(request, pk):
    project = get_project(request, pk)
    initial = {'status': request.GET.get('status', 'todo')}
    form = TaskForm(request.POST or None, project=project, initial=initial)
    if form.is_valid():
        task = form.save(commit=False)
        task.project = project
        task.created_by = request.user
        task.save()
        log(project, request.user, f'added task "{task.title}"')
        notify(task.assigned_to, request.user, f'{name(request.user)} assigned you "{task.title}"',
               task.get_absolute_url())
        messages.success(request, 'Task created.')
        return redirect(project)
    return render(request, 'monitor/form.html', {
        'form': form, 'title': f'New task in {project}', 'cancel_url': project.get_absolute_url()})


@login_required
def task_detail(request, pk):
    task = get_task(request, pk)
    form_classes = {'comment': CommentForm, 'attachment': AttachmentForm, 'time': TimeLogForm}
    bound = {}
    if request.method == 'POST':
        action = request.POST.get('action')
        if action in form_classes:
            form = form_classes[action](request.POST, request.FILES)
            if form.is_valid():
                obj = form.save(commit=False)
                obj.task = task
                obj.user = request.user
                obj.save()
                verb = {'comment': 'commented on', 'attachment': 'attached a file to',
                        'time': f'logged {getattr(obj, "hours", "")}h on'}[action]
                log(task.project, request.user, f'{verb} "{task.title}"')
                for r in {task.assigned_to, task.project.manager}:
                    notify(r, request.user, f'{name(request.user)} {verb} "{task.title}"', task.get_absolute_url())
                return redirect(task)
            bound[action] = form
    logged = task.logged_hours
    est = task.estimated_hours or 0
    ctx = {f'{key}_form': bound.get(key) or cls() for key, cls in form_classes.items()}
    ctx.update({
        'task': task,
        'comments': task.comments.select_related('user'),
        'attachments': task.attachments.select_related('user'),
        'time_logs': task.time_logs.select_related('user')[:10],
        'logged': logged,
        'time_pct': min(100, round(logged * 100 / est)) if est else 0,
        'over_estimate': bool(est) and logged > est,
        'statuses': Task.STATUS,
        'is_manager': task.project.manager_id == request.user.id,
    })
    return render(request, 'monitor/task_detail.html', ctx)


@login_required
def task_edit(request, pk):
    task = get_task(request, pk)
    old_assignee = task.assigned_to
    form = TaskForm(request.POST or None, instance=task, project=task.project)
    if form.is_valid():
        task = form.save()
        if task.assigned_to != old_assignee:
            notify(task.assigned_to, request.user, f'{name(request.user)} assigned you "{task.title}"',
                   task.get_absolute_url())
        messages.success(request, 'Task updated.')
        return redirect(task)
    return render(request, 'monitor/form.html', {
        'form': form, 'title': 'Edit task', 'cancel_url': task.get_absolute_url()})


@login_required
def task_delete(request, pk):
    task = get_task(request, pk, manager_only=True)
    if request.method == 'POST':
        task.delete()
        messages.success(request, 'Task deleted.')
        return redirect(task.project)
    return render(request, 'monitor/confirm_delete.html', {
        'object': task, 'cancel_url': task.get_absolute_url()})


@login_required
@require_POST
def task_status(request, pk):
    task = get_task(request, pk)
    status = request.POST.get('status')
    if status not in dict(Task.STATUS):
        if is_ajax(request):
            return JsonResponse({'ok': False, 'error': 'Invalid status'}, status=400)
        return redirect(task.project)
    if status != task.status:
        task.status = status
        task.save()
        log(task.project, request.user, f'moved "{task.title}" to {task.get_status_display()}')
        if status == 'done':
            notify(task.project.manager, request.user, f'{name(request.user)} completed "{task.title}"',
                   task.get_absolute_url())
    if is_ajax(request):
        return JsonResponse({
            'ok': True,
            'progress': task.project.progress,
            'done': task.project.tasks.filter(status='done').count(),
            'status_display': task.get_status_display(),
        })
    return redirect(safe_url(request, request.POST.get('next'), task.project.get_absolute_url()))
