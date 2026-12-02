# Web-Based Integrated Project-Monitoring Platform (ProMonitor)

A Django web app where teams plan projects, split them into tasks, assign work,
and monitor progress, time and risk from one place.

## Features
**Planning**
- Projects with status, dates, manager and team members
- Tasks with assignee, priority, start/due dates, estimated hours and milestone
- Milestones with automatic progress from linked tasks

**Monitoring**
- Dashboard: stat cards, completion-trend line chart, tasks-by-status doughnut,
  project health table, upcoming/overdue deadlines, my tasks, activity feed
- Automatic **project health**: On track / At risk / Overdue / On hold / Completed
  (compares % work done with % time elapsed)
- Drag-and-drop **Kanban board** (status saved instantly with AJAX)
- **Gantt timeline** of all tasks (day / week / month)
- **Team workload** page: open, done, overdue tasks and hours per member
- **Time tracking**: log hours per task, compare with estimate

**Collaboration**
- Task comments and file attachments (type and 5 MB size checks)
- In-app **notifications** (assignment, comments, completion) with unread badge
- Project activity log (manual updates + automatic events)
- Global search across projects and tasks
- **CSV export** of a project report

**Other**
- Sign up / login / logout, access control (members only see their projects,
  only the manager can edit/delete), dark mode, responsive layout, admin panel

## Tech stack
Python, Django, SQLite, Bootstrap 5, Bootstrap Icons, Chart.js, SortableJS, Frappe Gantt.

## Structure
```
pmp/                         settings + root urls
monitor/
  models.py                  Project, Milestone, Task, Comment, Attachment, TimeLog, Notification, Update
  views.py                   dashboard, projects, tasks, milestones, workload, search, notifications, CSV export
  forms.py                   all forms (with validation)
  context_processors.py      unread notifications for the top bar
  templatetags/pm_tags.py    avatar + colour helpers
  management/commands/seed_demo.py   demo data loader
  static/monitor/            app.css, app.js
  templates/monitor/         pages
  tests.py                   unit tests
```

## Database design
| Model        | Key fields |
|--------------|-----------|
| Project      | name, description, manager, members (M2M), start_date, end_date, status |
| Milestone    | project, title, due_date, completed |
| Task         | project, milestone, title, assigned_to, created_by, priority, status, start_date, due_date, estimated_hours, completed_at |
| Comment      | task, user, text |
| Attachment   | task, user, file |
| TimeLog      | task, user, hours, date, note |
| Notification | user, text, url, is_read |
| Update       | project, author, text (activity log) |

## Run it
```
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo      # optional: loads 5 demo projects
python manage.py runserver
```
Open http://127.0.0.1:8000/

Demo logins (after `seed_demo`): `admin` / `admin@123` (superuser), and
`rahul`, `priya`, `amit`, `neha` with password `demo@1234`.
Change these before showing it to anyone outside class.

## Tests
```
python manage.py test
```
