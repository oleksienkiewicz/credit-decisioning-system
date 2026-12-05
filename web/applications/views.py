from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import LoanApplicationForm, ManualDecisionForm
from .models import InvalidTransition, LoanApplication
from .services import (
    ReviewNotAllowed,
    decide_manually,
    release_application,
    submit_application,
    take_application,
)

REVIEW_PERMISSION = "applications.review_application"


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


@login_required
@permission_required(REVIEW_PERMISSION, raise_exception=True)
def queue(request):
    """Analyst queue: applications waiting for review (oldest first) and the analyst's current one."""
    waiting = LoanApplication.objects.filter(
        status=LoanApplication.Status.MANUAL_REVIEW,
    ).order_by("created_at")
    current = LoanApplication.objects.filter(
        status=LoanApplication.Status.IN_REVIEW,
        assigned_to=request.user,
    ).first()
    return render(request, "applications/queue.html", {"waiting": waiting, "current": current})


@login_required
@permission_required(REVIEW_PERMISSION, raise_exception=True)
def review(request, pk):
    """Analyst view of one application with take, release and decision actions."""
    application = get_object_or_404(LoanApplication, pk=pk)
    form = ManualDecisionForm()
    return render(request, "applications/review.html", {"application": application, "form": form})


@require_POST
@login_required
@permission_required(REVIEW_PERMISSION, raise_exception=True)
def release(request, pk):
    """Return the analyst's application to the queue."""
    get_object_or_404(LoanApplication, pk=pk)
    try:
        release_application(pk, request.user)
    except (InvalidTransition, ReviewNotAllowed) as error:
        messages.error(request, str(error))
        return redirect("review", pk=pk)
    messages.success(request, f"Application #{pk} is back in the queue.")
    return redirect("queue")


@require_POST
@login_required
@permission_required(REVIEW_PERMISSION, raise_exception=True)
def take(request, pk):
    """Assign an application from the queue to the analyst."""
    get_object_or_404(LoanApplication, pk=pk)
    try:
        take_application(pk, request.user)
    except InvalidTransition:
        messages.error(request, "Someone else has already taken this application.")
        return redirect("queue")
    except ReviewNotAllowed as error:
        messages.error(request, str(error))
        return redirect("queue")

    messages.success(request, f"Application #{pk} is assigned to you.")
    return redirect("review", pk=pk)


@require_POST
@login_required
@permission_required(REVIEW_PERMISSION, raise_exception=True)
def decide(request, pk):
    """Record the analyst's decision on an application in review."""
    application = get_object_or_404(LoanApplication, pk=pk)
    form = ManualDecisionForm(request.POST)
    if not form.is_valid():
        return render(request, "applications/review.html", {"application": application, "form": form})

    approve = form.cleaned_data["decision"] == "approve"
    try:
        decide_manually(pk, request.user, approve, form.cleaned_data["comment"])
    except (InvalidTransition, ReviewNotAllowed) as error:
        messages.error(request, str(error))
        return redirect("review", pk=pk)
    outcome = "approved" if approve else "rejected"
    messages.success(request, f"Application #{pk} {outcome}.")
    return redirect("queue")