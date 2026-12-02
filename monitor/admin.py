from django.contrib import admin

from .models import Attachment, Comment, Milestone, Notification, Project, Task, TimeLog, Update


class TaskInline(admin.TabularInline):
    model = Task
    extra = 0
    fields = ['title', 'assigned_to', 'priority', 'status', 'due_date']


class MilestoneInline(admin.TabularInline):
    model = Milestone
    extra = 0


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ['name', 'manager', 'status', 'start_date', 'end_date']
    list_filter = ['status']
    search_fields = ['name']
    inlines = [MilestoneInline, TaskInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ['title', 'project', 'assigned_to', 'priority', 'status', 'due_date']
    list_filter = ['status', 'priority', 'project']
    search_fields = ['title']


admin.site.register([Milestone, Comment, Attachment, TimeLog, Notification, Update])
