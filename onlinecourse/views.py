from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.auth.decorators import login_required
from .models import Course, Lesson, Question, Choice, Submission


def course_list(request):
    courses = Course.objects.select_related("instructor").all()
    return render(request, "onlinecourse/course_list.html", {"courses": courses})


def course_details(request, course_id):
    course = get_object_or_404(Course.objects.prefetch_related("lessons"), pk=course_id)
    return render(request, "onlinecourse/course_details_bootstrap.html", {"course": course})


@login_required
def submit(request, lesson_id):
    lesson = get_object_or_404(Lesson.objects.prefetch_related("questions__choices"), pk=lesson_id)
    if request.method != "POST":
        return redirect("course_details", course_id=lesson.course_id)

    selected_ids = []
    score = 0
    total_points = 0
    for question in lesson.questions.all():
        total_points += question.points
        raw_choice = request.POST.get(f"question_{question.id}")
        if raw_choice:
            try:
                choice = question.choices.get(pk=int(raw_choice))
            except (Choice.DoesNotExist, ValueError, TypeError):
                continue
            selected_ids.append(choice.id)
            if choice.is_correct:
                score += question.points

    submission = Submission.objects.create(
        learner=request.user,
        lesson=lesson,
        score=score,
        total_points=total_points,
    )
    submission.choices.set(selected_ids)
    return redirect("show_exam_result", submission_id=submission.id)


@login_required
def show_exam_result(request, submission_id):
    submission = get_object_or_404(
        Submission.objects.select_related("lesson", "learner").prefetch_related("choices"),
        pk=submission_id,
        learner=request.user,
    )
    questions = submission.lesson.questions.prefetch_related("choices").all()
    selected = set(submission.choices.values_list("id", flat=True))
    results = []
    for question in questions:
        chosen = next((c for c in question.choices.all() if c.id in selected), None)
        correct = next((c for c in question.choices.all() if c.is_correct), None)
        results.append({"question": question, "chosen": chosen, "correct": correct,
                        "is_correct": bool(chosen and chosen.is_correct)})
    return render(request, "onlinecourse/exam_result.html", {
        "submission": submission, "results": results,
    })
