def notifications(request):
    """Unread count + latest items for the bell menu in the top bar."""
    if not request.user.is_authenticated:
        return {}
    qs = request.user.notifications.all()
    return {'unread_count': qs.filter(is_read=False).count(), 'latest_notifications': qs[:6]}
