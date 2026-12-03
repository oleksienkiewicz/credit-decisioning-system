from django.shortcuts import get_object_or_404, redirect, render

from .forms import LoanApplicationForm
from .models import LoanApplication
from .services import submit_application

def application_create(request):
    """Show the application form (GET), or submit an application and show its decision (POST)."""
    if request.method == "POST":
        form = LoanApplicationForm(request.POST)
        if form.is_valid():
            application = submit_application(form.cleaned_data)
            return redirect("application_detail", pk=application.pk)
    else:
        form = LoanApplicationForm()

    return render(request, "applications/application_form.html", {"form": form})


def application_detail(request, pk):
    """Show an application with its scoring result and decision."""
    application = get_object_or_404(LoanApplication, pk=pk)
    return render(request, "applications/application_detail.html", {"application": application})