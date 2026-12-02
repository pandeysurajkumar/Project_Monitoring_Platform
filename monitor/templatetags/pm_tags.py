from django import template

register = template.Library()

PALETTE = ['#6366f1', '#ec4899', '#f59e0b', '#10b981', '#3b82f6', '#8b5cf6', '#ef4444', '#14b8a6']
COLORS = {
    'todo': 'secondary', 'in_progress': 'primary', 'review': 'warning', 'done': 'success',
    'low': 'secondary', 'medium': 'warning', 'high': 'danger',
    'planning': 'info', 'active': 'primary', 'on_hold': 'secondary', 'completed': 'success',
}


@register.filter
def color(key):
    """Bootstrap colour name for a status / priority key."""
    return COLORS.get(key, 'secondary')


@register.filter
def initials(user):
    if not user:
        return '?'
    full = user.get_full_name() or user.username
    return ''.join(word[0] for word in full.split()[:2]).upper()


@register.filter
def avatar_color(user):
    if not user:
        return '#94a3b8'
    return PALETTE[sum(map(ord, user.username)) % len(PALETTE)]
