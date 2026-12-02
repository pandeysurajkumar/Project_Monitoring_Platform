from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db.models import Q

from .models import Attachment, Comment, Milestone, Project, Task, TimeLog, Update

User = get_user_model()
MAX_UPLOAD = 5 * 1024 * 1024


class StyledMixin:
    """Adds Bootstrap classes to every widget."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxSelectMultiple):
                css = 'form-check-input m-0'
            elif isinstance(w, forms.Select):
                css = 'form-select'
            else:
                css = 'form-control'
            w.attrs.setdefault('class', css)


class LoginForm(StyledMixin, AuthenticationForm):
    pass


class SignUpForm(StyledMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']


class ProjectForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Project
        fields = ['name', 'description', 'status', 'start_date', 'end_date', 'members']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'end_date': forms.DateInput(attrs={'type': 'date'}),
            'members': forms.CheckboxSelectMultiple,
        }

    def clean(self):
        data = super().clean()
        start, end = data.get('start_date'), data.get('end_date')
        if start and end and end < start:
            self.add_error('end_date', 'End date cannot be before start date.')
        return data


class TaskForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Task
        fields = ['title', 'description', 'assigned_to', 'milestone', 'priority', 'status',
                  'start_date', 'due_date', 'estimated_hours']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'estimated_hours': forms.NumberInput(attrs={'step': '0.5', 'min': '0'}),
        }

    def __init__(self, *args, project, **kwargs):
        super().__init__(*args, **kwargs)
        # only people on the project can be assigned
        self.fields['assigned_to'].queryset = User.objects.filter(
            Q(pk=project.manager_id) | Q(projects=project)).distinct()
        self.fields['milestone'].queryset = project.milestones.all()

    def clean(self):
        data = super().clean()
        start, due = data.get('start_date'), data.get('due_date')
        if start and due and due < start:
            self.add_error('due_date', 'Due date cannot be before start date.')
        return data


class MilestoneForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Milestone
        fields = ['title', 'due_date']
        widgets = {'due_date': forms.DateInput(attrs={'type': 'date'})}


class UpdateForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Update
        fields = ['text']
        labels = {'text': ''}
        widgets = {'text': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Share a progress update with the team...'})}


class CommentForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['text']
        labels = {'text': ''}
        widgets = {'text': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Write a comment...'})}


class AttachmentForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Attachment
        fields = ['file']

    def clean_file(self):
        f = self.cleaned_data['file']
        if f.size > MAX_UPLOAD:
            raise forms.ValidationError('File is larger than 5 MB.')
        return f


class TimeLogForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = TimeLog
        fields = ['hours', 'date', 'note']
        widgets = {
            'hours': forms.NumberInput(attrs={'step': '0.25', 'min': '0.25'}),
            'date': forms.DateInput(attrs={'type': 'date'}),
            'note': forms.TextInput(attrs={'placeholder': 'What did you work on?'}),
        }
