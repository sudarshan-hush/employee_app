from django.contrib.auth.decorators import login_required

# render() fills a template with data and returns an HTML response.
from django.shortcuts import render


@login_required
def home(request):
    return render(request, "people/home.html", {})