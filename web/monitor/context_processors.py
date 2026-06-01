from .models import CATEGORIES, PLATFORMS

def global_nav(request):
    return {
        'categories': CATEGORIES,
        'platforms': PLATFORMS,
    }