import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Milestone, Notification, Project, Task

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class MonitorTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        today = timezone.localdate()
        self.boss = User.objects.create_user('boss', password='pass12345!')
        self.dev = User.objects.create_user('dev', password='pass12345!')
        self.outsider = User.objects.create_user('out', password='pass12345!')
        self.project = Project.objects.create(name='P1', manager=self.boss, start_date=today - timedelta(days=10),
                                              end_date=today + timedelta(days=10))
        self.project.members.add(self.dev)

    def test_progress_and_completed_at(self):
        a = Task.objects.create(project=self.project, title='a', status='done')
        Task.objects.create(project=self.project, title='b')
        self.assertEqual(Project.objects.get(pk=self.project.pk).progress, 50)
        self.assertIsNotNone(a.completed_at)
        a.status = 'todo'
        a.save()
        self.assertIsNone(a.completed_at)

    def test_overdue(self):
        t = Task.objects.create(project=self.project, title='late', start_date=timezone.localdate() - timedelta(days=5),
                                due_date=timezone.localdate() - timedelta(days=1))
        self.assertTrue(t.is_overdue)
        t.status = 'done'
        self.assertFalse(t.is_overdue)

    def test_health(self):
        today = timezone.localdate()
        late = Project.objects.create(name='Late', manager=self.boss, start_date=today - timedelta(days=30),
                                      end_date=today - timedelta(days=1))
        self.assertEqual(late.health[0], 'Overdue')
        risky = Project.objects.create(name='Risky', manager=self.boss, start_date=today - timedelta(days=9),
                                       end_date=today + timedelta(days=1))
        Task.objects.create(project=risky, title='x')
        self.assertEqual(risky.health[0], 'At risk')
        fresh = Project.objects.create(name='Fresh', manager=self.boss, start_date=today,
                                       end_date=today + timedelta(days=30))
        self.assertEqual(fresh.health[0], 'On track')

    def test_login_required(self):
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 302)

    def test_public_pages(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('signup')).status_code, 200)

    def test_outsider_cannot_view(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(self.project.get_absolute_url()).status_code, 404)

    def test_only_manager_can_edit(self):
        url = reverse('project_edit', args=[self.project.pk])
        self.client.force_login(self.dev)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.client.force_login(self.boss)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_kanban_ajax_status(self):
        task = Task.objects.create(project=self.project, title='t', assigned_to=self.dev)
        self.client.force_login(self.dev)
        url = reverse('task_status', args=[task.pk])
        r = self.client.post(url, {'status': 'done'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(r.json()['progress'], 100)
        self.assertTrue(self.project.updates.exists())
        self.assertTrue(Notification.objects.filter(user=self.boss).exists())
        bad = self.client.post(url, {'status': 'nope'}, HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(bad.status_code, 400)

    def test_create_project_task_and_pages(self):
        self.client.force_login(self.dev)
        self.client.post(reverse('project_create'),
                         {'name': 'New', 'status': 'active', 'start_date': '2026-01-01'})
        p = Project.objects.get(name='New')
        self.assertEqual(p.manager, self.dev)
        self.client.post(reverse('task_create', args=[p.pk]), {
            'title': 'T1', 'priority': 'high', 'status': 'todo', 'start_date': '2026-01-02',
            'assigned_to': self.dev.pk})
        task = p.tasks.get()
        pages = [reverse('dashboard'), reverse('project_list'), p.get_absolute_url(), task.get_absolute_url(),
                 reverse('my_tasks'), reverse('workload'), reverse('notifications'), reverse('search') + '?q=T1',
                 reverse('task_edit', args=[task.pk])]
        for url in pages:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_assigning_task_notifies_assignee(self):
        self.client.force_login(self.boss)
        self.client.post(reverse('task_create', args=[self.project.pk]), {
            'title': 'For dev', 'priority': 'low', 'status': 'todo', 'start_date': '2026-01-02',
            'assigned_to': self.dev.pk})
        self.assertTrue(Notification.objects.filter(user=self.dev, text__contains='For dev').exists())

    def test_comment_notifies_assignee(self):
        task = Task.objects.create(project=self.project, title='t', assigned_to=self.dev)
        self.client.force_login(self.boss)
        self.client.post(task.get_absolute_url(), {'action': 'comment', 'text': 'Nice work'})
        self.assertEqual(task.comments.count(), 1)
        self.assertTrue(Notification.objects.filter(user=self.dev).exists())

    def test_attachment_validation(self):
        task = Task.objects.create(project=self.project, title='t')
        self.client.force_login(self.dev)
        self.client.post(task.get_absolute_url(), {
            'action': 'attachment', 'file': SimpleUploadedFile('evil.html', b'<script>alert(1)</script>')})
        self.assertEqual(task.attachments.count(), 0)
        self.client.post(task.get_absolute_url(), {
            'action': 'attachment', 'file': SimpleUploadedFile('notes.txt', b'hello')})
        self.assertEqual(task.attachments.count(), 1)

    def test_time_log(self):
        task = Task.objects.create(project=self.project, title='t', estimated_hours=Decimal('4'))
        self.client.force_login(self.dev)
        self.client.post(task.get_absolute_url(), {
            'action': 'time', 'hours': '2.5', 'date': str(timezone.localdate()), 'note': 'coding'})
        self.assertEqual(task.logged_hours, Decimal('2.5'))

    def test_milestone_manager_only(self):
        url = reverse('milestone_create', args=[self.project.pk])
        data = {'title': 'Beta', 'due_date': '2026-12-31'}
        self.client.force_login(self.dev)
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.client.force_login(self.boss)
        self.client.post(url, data)
        m = Milestone.objects.get(title='Beta')
        self.client.post(reverse('milestone_toggle', args=[m.pk]))
        m.refresh_from_db()
        self.assertTrue(m.completed)

    def test_csv_export(self):
        Task.objects.create(project=self.project, title='Write report')
        Task.objects.create(project=self.project, title='=HYPERLINK("x")')
        self.client.force_login(self.dev)
        r = self.client.get(reverse('project_export', args=[self.project.pk]))
        self.assertEqual(r['Content-Type'], 'text/csv')
        body = r.content.decode()
        self.assertIn('Write report', body)
        self.assertIn("'=HYPERLINK", body)

    def test_notification_open_blocks_external_redirect(self):
        n = Notification.objects.create(user=self.dev, text='x', url='https://evil.example.com/')
        self.client.force_login(self.dev)
        r = self.client.get(reverse('notification_open', args=[n.pk]))
        self.assertRedirects(r, reverse('dashboard'))
        n.refresh_from_db()
        self.assertTrue(n.is_read)

    def test_search_scoped_to_user(self):
        task = Task.objects.create(project=self.project, title='Secret task')
        url = reverse('search') + '?q=Secret'
        self.client.force_login(self.outsider)
        self.assertNotContains(self.client.get(url), task.get_absolute_url())
        self.client.force_login(self.dev)
        self.assertContains(self.client.get(url), task.get_absolute_url())

    def test_end_before_start_rejected(self):
        self.client.force_login(self.dev)
        self.client.post(reverse('project_create'), {
            'name': 'Bad', 'status': 'active', 'start_date': '2026-05-01', 'end_date': '2026-01-01'})
        self.assertFalse(Project.objects.filter(name='Bad').exists())

    def test_seed_demo(self):
        call_command('seed_demo', stdout=StringIO())
        self.assertEqual(Project.objects.count(), 5)
        self.client.force_login(User.objects.get(username='admin'))
        for p in Project.objects.all():
            self.assertEqual(self.client.get(p.get_absolute_url()).status_code, 200)
