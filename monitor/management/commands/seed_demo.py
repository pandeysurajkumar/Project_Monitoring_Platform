import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from monitor.models import Comment, Milestone, Notification, Project, Task, TimeLog, Update

USERS = [
    ('admin', 'Aarav', 'Sharma', True),
    ('rahul', 'Rahul', 'Verma', False),
    ('priya', 'Priya', 'Singh', False),
    ('amit', 'Amit', 'Patel', False),
    ('neha', 'Neha', 'Gupta', False),
]

PROJECTS = [
    dict(name='College ERP Portal', manager='admin', members=['rahul', 'priya', 'amit'], start=-40, end=25,
         status='active', desc='Centralised portal for student records, attendance, fees and results.',
         milestones=[('Requirements & design', -28, True), ('Core modules', 6, False), ('Testing & deployment', 25, False)],
         tasks=[('Design database schema', 'done'), ('Build login & role module', 'done'),
                ('Student profile pages', 'review'), ('Attendance module', 'in_progress'),
                ('Fee payment integration', 'in_progress'), ('Result publishing', 'todo'),
                ('Admin reports dashboard', 'todo'), ('Write unit tests', 'todo')]),
    dict(name='Smart Attendance (Face Recognition)', manager='priya', members=['admin', 'neha'], start=-20, end=40,
         status='active', desc='Mark classroom attendance automatically using a camera and face recognition.',
         milestones=[('Dataset collection', -5, True), ('Model training', 15, False), ('Classroom pilot', 40, False)],
         tasks=[('Collect student face dataset', 'done'), ('Pre-process images', 'done'),
                ('Train recognition model', 'in_progress'), ('Build camera capture app', 'todo'),
                ('Accuracy evaluation report', 'todo')]),
    dict(name='Library Management System', manager='rahul', members=['admin', 'amit'], start=-60, end=-5,
         status='active', desc='Issue, return and fine tracking for the central library.',
         milestones=[('Catalogue module', -35, True), ('Go live', -5, False)],
         tasks=[('Book catalogue CRUD', 'done'), ('Member registration', 'done'), ('Issue & return flow', 'done'),
                ('Fine calculation', 'review'), ('Barcode scanner support', 'in_progress')]),
    dict(name='E-Commerce Mobile App', manager='admin', members=['neha', 'priya'], start=-5, end=60,
         status='planning', desc='Flutter shopping app with cart, payments and order tracking.',
         milestones=[('UI prototype', 10, False), ('MVP release', 60, False)],
         tasks=[('Competitor research', 'done'), ('Wireframes in Figma', 'in_progress'),
                ('Set up Flutter project', 'todo'), ('Product listing API', 'todo')]),
    dict(name='Alumni Network Website', manager='amit', members=['admin', 'rahul'], start=-90, end=-10,
         status='completed', desc='Website connecting graduates with current students for mentoring and jobs.',
         milestones=[('Launch', -10, True)],
         tasks=[('Alumni registration', 'done'), ('Job board', 'done'), ('Event calendar', 'done'),
                ('Mentorship requests', 'done')]),
]

COMMENTS = ['Pushed the first version, please review.', 'Looks good! A few UI fixes needed on mobile.',
            'Blocked on the API spec, can we discuss tomorrow?', 'Done, merged into main.']


class Command(BaseCommand):
    help = 'Replace all projects with realistic demo data (users are created if missing).'

    def handle(self, *args, **options):
        random.seed(7)
        today = timezone.localdate()
        now = timezone.now()
        users = {}
        for username, first, last, is_admin in USERS:
            u, created = User.objects.get_or_create(username=username)
            u.first_name, u.last_name, u.email = first, last, f'{username}@example.com'
            u.is_staff = u.is_superuser = is_admin
            if created:
                u.set_password('admin@123' if is_admin else 'demo@1234')
            u.save()
            users[username] = u

        Project.objects.all().delete()
        Notification.objects.all().delete()

        for spec in PROJECTS:
            manager = users[spec['manager']]
            team = [manager] + [users[m] for m in spec['members']]
            start = today + timedelta(days=spec['start'])
            end = today + timedelta(days=spec['end'])
            p = Project.objects.create(name=spec['name'], description=spec['desc'], manager=manager,
                                       start_date=start, end_date=end, status=spec['status'])
            p.members.set(team[1:])
            milestones = [Milestone.objects.create(project=p, title=t, due_date=today + timedelta(days=d), completed=c)
                          for t, d, c in spec['milestones']]
            n = len(spec['tasks'])
            span = (end - start).days
            for i, (title, status) in enumerate(spec['tasks']):
                t_start = start + timedelta(days=span * i // n)
                task = Task.objects.create(
                    project=p, title=title, status=status, created_by=manager,
                    assigned_to=team[i % len(team)], priority=random.choice(['low', 'medium', 'medium', 'high']),
                    milestone=milestones[min(i * len(milestones) // n, len(milestones) - 1)],
                    start_date=t_start, due_date=t_start + timedelta(days=random.randint(5, 14)),
                    estimated_hours=Decimal(random.choice([4, 6, 8, 12, 16, 20])))
                if status == 'done':
                    Task.objects.filter(pk=task.pk).update(
                        completed_at=now - timedelta(days=random.randint(0, 13), hours=random.randint(0, 8)))
                if status != 'todo':
                    for _ in range(random.randint(1, 3)):
                        TimeLog.objects.create(task=task, user=task.assigned_to,
                                               hours=Decimal(random.choice(['1.5', '2', '3', '4'])),
                                               date=today - timedelta(days=random.randint(0, 10)),
                                               note='Development work')
                if i % 3 == 0:
                    Comment.objects.create(task=task, user=task.assigned_to, text=random.choice(COMMENTS))
                    Comment.objects.create(task=task, user=manager, text=random.choice(COMMENTS))
                if status in ('done', 'in_progress'):
                    up = Update.objects.create(project=p, author=task.assigned_to,
                                               text=f'moved "{title}" to {task.get_status_display()}')
                    Update.objects.filter(pk=up.pk).update(created_at=now - timedelta(hours=random.randint(1, 240)))

        admin = users['admin']
        for text in ['Rahul Verma completed "Issue & return flow"', 'Priya Singh assigned you "Pre-process images"',
                     'Neha Gupta commented on "Wireframes in Figma"']:
            Notification.objects.create(user=admin, text=text, url='/projects/')
        self.stdout.write(self.style.SUCCESS(f'Seeded {len(PROJECTS)} projects. Login: admin / admin@123'))
